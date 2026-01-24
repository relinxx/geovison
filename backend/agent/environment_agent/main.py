import argparse
import json
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
import xgboost as xgb

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

# ---------- RISK WEIGHTS (must sum ≈ 1.0) ----------
RISK_WEIGHTS = {
    "has_flood":        0.25,
    "has_fault":        0.20,
    "has_liquefaction": 0.15,
    "is_steep":         0.15,
    "is_fire_zone":     0.15,
    "in_esa":           0.05,
    "in_mscp":          0.05,
}


# ---------- UTILS ----------

def resolve_path(base_dir: Path, candidate) -> Path:
    path = Path(candidate)
    return path if path.is_absolute() else base_dir / path


def load_layer(path: Path, name: str, target_crs) -> gpd.GeoDataFrame:
    """Load a spatial dataset and reproject to target_crs if needed."""
    if not path.exists():
        logging.warning("%s not found at %s; returning empty layer", name, path)
        return gpd.GeoDataFrame(geometry=[], crs=target_crs)

    logging.info("Loading %s from %s", name, path)
    gdf = gpd.read_file(path)

    if gdf.crs is None:
        logging.warning("%s has no CRS; assuming %s", name, target_crs)
        gdf.set_crs(target_crs, inplace=True)
    elif gdf.crs != target_crs:
        gdf = gdf.to_crs(target_crs)

    return gdf


def clip_to_parcels_bbox(hazard: gpd.GeoDataFrame,
                         parcels: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Cheap bbox clip so we don't sjoin against full-county hazards."""
    if hazard.empty:
        return hazard
    minx, miny, maxx, maxy = parcels.total_bounds  # AOI bbox[web:517]
    # fast bbox filter + drop attributes (we only need geometry)[web:518]
    hazard = hazard.cx[minx:maxx, miny:maxy]
    return hazard[["geometry"]].copy()


def add_flag_by_intersection(parcels: gpd.GeoDataFrame,
                             hazard: gpd.GeoDataFrame,
                             col_name: str) -> gpd.GeoDataFrame:
    """Add binary column = 1 if parcel intersects any hazard polygon."""
    if hazard.empty:
        parcels[col_name] = 0
        return parcels

    logging.info("Flagging parcels for %s ...", col_name)
    joined = gpd.sjoin(parcels, hazard, how="left", predicate="intersects")
    has_hazard = joined["index_right"].notna().astype(int)
    flag_series = has_hazard.groupby(level=0).max()
    parcels[col_name] = flag_series.reindex(parcels.index).fillna(0).astype(int)
    return parcels


# ---------- BUILD FEATURE FRAME ----------

def build_feature_frame(parcels_path: Path,
                        flood_path: Path,
                        faults_path: Path,
                        liquefaction_path: Path,
                        fire_path: Path,
                        slopes_path: Path,
                        esa_path: Path,
                        mscp_path: Path) -> gpd.GeoDataFrame:
    logging.info("Loading parcels from %s", parcels_path)
    parcels = gpd.read_file(parcels_path)
    if parcels.crs is None:
        raise ValueError("Parcels file has no CRS defined.")

    # Use metric CRS for area/length and spatial joins
    metric_crs = "EPSG:3857"
    parcels = parcels.to_crs(metric_crs)

    # Load hazards in same metric CRS
    flood        = load_layer(flood_path,        "Floodplain",          metric_crs)
    faults       = load_layer(faults_path,       "Active Faults",       metric_crs)
    liquefaction = load_layer(liquefaction_path, "Potential Liquefaction", metric_crs)
    fire         = load_layer(fire_path,         "Fire Hazard",         metric_crs)
    slopes       = load_layer(slopes_path,       "Steep Slopes",        metric_crs)
    esa          = load_layer(esa_path,          "Environmentally Sensitive Areas", metric_crs)
    mscp         = load_layer(mscp_path,         "MSCP Habitrak",       metric_crs)

    # Speed-up: restrict hazards to parcels' bbox before spatial join[web:517][web:518]
    flood        = clip_to_parcels_bbox(flood,        parcels)
    faults       = clip_to_parcels_bbox(faults,       parcels)
    liquefaction = clip_to_parcels_bbox(liquefaction, parcels)
    fire         = clip_to_parcels_bbox(fire,         parcels)
    slopes       = clip_to_parcels_bbox(slopes,       parcels)
    esa          = clip_to_parcels_bbox(esa,          parcels)
    mscp         = clip_to_parcels_bbox(mscp,         parcels)

    logging.info("Starting spatial joins...")
    parcels = add_flag_by_intersection(parcels, flood,        "has_flood")
    parcels = add_flag_by_intersection(parcels, faults,       "has_fault")
    parcels = add_flag_by_intersection(parcels, liquefaction, "has_liquefaction")
    parcels = add_flag_by_intersection(parcels, fire,         "is_fire_zone")
    parcels = add_flag_by_intersection(parcels, slopes,       "is_steep")
    parcels = add_flag_by_intersection(parcels, esa,          "in_esa")
    parcels = add_flag_by_intersection(parcels, mscp,         "in_mscp")
    logging.info("All spatial joins complete.")

    parcels["area_m2"] = parcels.geometry.area
    parcels["perimeter_m"] = parcels.geometry.length
    cent = parcels.geometry.centroid
    parcels["centroid_x"] = cent.x
    parcels["centroid_y"] = cent.y

    return parcels


# ---------- RISK + MODEL ----------

def compute_rule_risk(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    logging.info("Computing rule-based risk score...")
    score = 0
    for col, w in RISK_WEIGHTS.items():
        if col not in gdf.columns:
            gdf[col] = 0
        score += gdf[col] * w
    gdf["rule_risk_score"] = (score * 100).clip(0, 100)
    return gdf


def train_xgboost(gdf: gpd.GeoDataFrame, random_state: int):
    target = "rule_risk_score"
    feature_cols = [
        "has_flood",
        "has_fault",
        "has_liquefaction",
        "is_steep",
        "is_fire_zone",
        "in_esa",
        "in_mscp",
        "area_m2",
        "perimeter_m",
        "centroid_x",
        "centroid_y",
    ]

    X = gdf[feature_cols].copy()
    y = gdf[target].values

    imputer = SimpleImputer(strategy="median")
    X_imp = imputer.fit_transform(X)

    X_train, X_test, y_train, y_test = train_test_split(
        X_imp, y, test_size=0.2, random_state=random_state
    )

    # GPU-enabled XGBoost (uses RTX 4050 via CUDA)[web:490]
    model = xgb.XGBRegressor(
        n_estimators=400,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.9,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        objective="reg:squarederror",
        random_state=random_state,
        n_jobs=-1,
        device="cuda",      # run on GPU
        tree_method="hist", # recommended with device="cuda"
    )
    logging.info("Training XGBoost model on GPU...")
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    r2 = float(r2_score(y_test, y_pred))
    logging.info("XGBoost: RMSE=%.2f, R2=%.3f", rmse, r2)

    gdf["xgb_risk_score"] = model.predict(imputer.transform(X)).clip(0, 100)
    metrics = {"rmse": rmse, "r2": r2, "test_size": int(len(y_test))}
    return gdf, metrics


def export_geojson(gdf: gpd.GeoDataFrame, out_path: Path):
    logging.info("Exporting GeoJSON to %s", out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    keep = [
        "rule_risk_score",
        "xgb_risk_score",
        "has_flood",
        "has_fault",
        "has_liquefaction",
        "is_steep",
        "is_fire_zone",
        "in_esa",
        "in_mscp",
        "area_m2",
        "perimeter_m",
    ]

    for cand in ["APN", "PARCELID", "PARNO", "apn", "parcel_id"]:
        if cand in gdf.columns:
            keep.insert(0, cand)
            break

    out_gdf = gdf[keep + ["geometry"]].to_crs("EPSG:4326")
    out_gdf.to_file(out_path, driver="GeoJSON")


def run_pipeline(args: argparse.Namespace):
    base = Path(__file__).resolve().parent

    gdf = build_feature_frame(
        resolve_path(base, args.parcels_file),
        resolve_path(base, args.flood_file),
        resolve_path(base, args.faults_file),
        resolve_path(base, args.liquefaction_file),
        resolve_path(base, args.fire_file),
        resolve_path(base, args.slopes_file),
        resolve_path(base, args.esa_file),
        resolve_path(base, args.mscp_file),
    )

    gdf = compute_rule_risk(gdf)
    gdf, metrics = train_xgboost(gdf, random_state=args.random_state)

    export_geojson(gdf, resolve_path(base, args.output_geojson))

    metrics_path = resolve_path(base, args.metrics_json)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    logging.info("Done. RMSE=%.2f, R2=%.3f", metrics["rmse"], metrics["r2"])


def build_arg_parser():
    p = argparse.ArgumentParser(description="GeoVision Environmental Agent (SanGIS hazards)")
    p.add_argument("--parcels-file",      default="data/parcels_clipped.shp")
    p.add_argument("--flood-file",        default="data/Floodplain_100_Year_CN_clean.shp")
    p.add_argument("--faults-file",       default="data/Active_Faults_CN.shp")
    p.add_argument("--liquefaction-file", default="data/Potential_Liquefaction_CN.shp")
    p.add_argument("--fire-file",         default="data/Fire_Hazard_Severity_Zones_SD.shp")
    p.add_argument("--slopes-file",       default="data/Steep_Slopes_25_CN.shp")
    p.add_argument("--esa-file",          default="data/Environmentally_Sensitive_Areas.shp")
    p.add_argument("--mscp-file",         default="data/MSCP_Habitrak.shp")
    p.add_argument("--output-geojson",    default="data/outputs/parcels_env_risk.geojson")
    p.add_argument("--metrics-json",      default="data/outputs/env_xgb_metrics.json")
    p.add_argument("--random-state", type=int, default=42)
    return p


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    run_pipeline(args)


if __name__ == "__main__":
    main()
