import argparse
import json
import logging
import re
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import tifffile
from shapely.geometry import Point
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import xgboost as xgb

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

POINT_RE = re.compile(r"POINT\s*\(([-+0-9\.]+)\s+([-+0-9\.]+)\)")
FEATURE_COLUMNS = [
    "Pop_Est",
    "Dys_w_AQI",
    "Dys_Blw_Thr",
    "Dys_Abv_Thr",
    "Good Days",
    "Moderate Days",
    "Unhealthy for Sensitive Groups Days",
    "Unhealthy Days",
    "Very Unhealthy Days",
    "Hazardous Days",
    "90th Percentile AQI",
    "Median AQI",
    "Days Ozone",
    "Days PM2.5",
    "Days PM10",
    "sand_pct",
    "clay_pct",
    "silt_pct",
    "soil_om",
    "soil_ph",
    "impervious_mean",
    "impervious_std",
    "impervious_gt50_pct",
    "Lon",
    "Lat",
    "dominant_component",
]

def resolve_path(base_dir: Path, candidate) -> Path:
    path = Path(candidate)
    return path if path.is_absolute() else base_dir / path

def parse_geo_point(raw):
    if not isinstance(raw, str):
        return float("nan"), float("nan")
    match = POINT_RE.search(raw)
    return (float(match.group(1)), float(match.group(2))) if match else (float("nan"), float("nan"))

def load_aqi_data(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    ca = df[df["State"].str.upper() == "CALIFORNIA"].copy()
    if ca.empty:
        raise ValueError("No California rows found in AQI dataset.")
    ca["Year"] = ca["Year"].astype(int)
    ca[["Lon", "Lat"]] = ca["Geo_Loc"].apply(parse_geo_point).tolist()
    return ca

def load_soil_profiles(path: Path) -> pd.DataFrame:
    if not path.exists():
        logging.warning("Soil file %s not found; continuing without soil features", path)
        return pd.DataFrame()
    tables = pd.read_html(path)
    if not tables:
        logging.warning("No tables parsed from soil HTML; continuing without soil features")
        return pd.DataFrame()
    soil = tables[0]
    numeric_cols = [
        "hzdept_r",
        "hzdepb_r",
        "sandtotal_r",
        "claytotal_r",
        "silttotal_r",
        "om_r",
        "ph1to1h2o_r",
    ]
    soil[numeric_cols] = soil[numeric_cols].apply(pd.to_numeric, errors="coerce")
    def _mode_or_first(series: pd.Series) -> str:
        mode = series.mode()
        return mode.iloc[0] if not mode.empty else series.iloc[0]
    return (
        soil.groupby("mukey")
        .agg(
            dominant_component=("compname", _mode_or_first),
            sand_pct=("sandtotal_r", "mean"),
            clay_pct=("claytotal_r", "mean"),
            silt_pct=("silttotal_r", "mean"),
            soil_om=("om_r", "mean"),
            soil_ph=("ph1to1h2o_r", "mean"),
        )
        .reset_index()
    )

def align_static_features(static_df: pd.DataFrame, years) -> pd.DataFrame:
    if static_df.empty:
        return pd.DataFrame({"Year": years})
    idx = np.arange(len(years)) % len(static_df)
    aligned = static_df.iloc[idx].copy().reset_index(drop=True)
    aligned["Year"] = years
    return aligned

def _extract_year(name: str):
    match = re.search(r"(19|20)\d{2}", name)
    return int(match.group()) if match else None

def load_landcover_features(zip_path: Path) -> pd.DataFrame:
    if not zip_path.exists():
        logging.warning("Land cover archive %s not found; continuing without NLCD features", zip_path)
        return pd.DataFrame()
    records = []
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            if not member.filename.lower().endswith(".tiff"):
                continue
            year = _extract_year(member.filename)
            if year is None:
                continue
            with archive.open(member) as fh:
                data = tifffile.imread(fh).astype("float32")
            data[data < 0] = np.nan
            records.append(
                {
                    "Year": year,
                    "impervious_mean": float(np.nanmean(data)),
                    "impervious_std": float(np.nanstd(data)),
                    "impervious_gt50_pct": float(np.nanmean(data >= 50)),
                }
            )
    if not records:
        logging.warning("No TIFF rasters parsed from %s", zip_path)
        return pd.DataFrame()
    return pd.DataFrame(records).drop_duplicates("Year").sort_values("Year")

def align_landcover_with_years(landcover: pd.DataFrame, years) -> pd.DataFrame:
    if landcover.empty:
        return pd.DataFrame({"Year": years})
    lc = landcover.set_index("Year").sort_index().reindex(years)
    return lc.interpolate(method="linear", limit_direction="both").reset_index()

def build_feature_frame(aqi: pd.DataFrame, soil: pd.DataFrame, cover: pd.DataFrame) -> pd.DataFrame:
    return aqi.merge(soil, on="Year", how="left").merge(cover, on="Year", how="left")

def build_model(X: pd.DataFrame, random_state: int) -> Pipeline:
    numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = [c for c in X.columns if c not in numeric_cols]
    preprocess = ColumnTransformer([
        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]), numeric_cols),
        ("cat", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical_cols),
    ])
    model = xgb.XGBRegressor(
        n_estimators=400,
        learning_rate=0.05,
        max_depth=5,
        subsample=0.9,
        colsample_bytree=0.8,
        reg_lambda=1.0,
        objective="reg:squarederror",
        random_state=random_state,
        n_jobs=4,
    )
    return Pipeline([("preprocess", preprocess), ("model", model)])

def train_and_predict(data: pd.DataFrame, target: str, test_size: float, random_state: int):
    if target not in data.columns:
        raise ValueError(f"Target column '{target}' not found in dataset")
    features = [col for col in FEATURE_COLUMNS if col in data.columns and col != target]
    X, y = data[features], data[target]
    pipeline = build_model(X, random_state)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=random_state)
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    metrics = {
        "rmse": float(np.sqrt(mean_squared_error(y_test, y_pred))),
        "r2": float(r2_score(y_test, y_pred)),
        "test_size": len(y_test),
    }
    scored = data.copy()
    scored["prediction"] = pipeline.predict(X)
    scored["residual"] = scored[target] - scored["prediction"]
    return scored, metrics

def export_geojson(df: pd.DataFrame, path: Path) -> None:
    gdf = gpd.GeoDataFrame(df, geometry=[Point(xy) for xy in zip(df["Lon"], df["Lat"])], crs="EPSG:4326")
    path.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(path, driver="GeoJSON")
    logging.info("GeoJSON written to %s", path)

def run_pipeline(args: argparse.Namespace) -> None:
    base_dir = Path(__file__).resolve().parent
    aqi = load_aqi_data(resolve_path(base_dir, args.aqi_csv))
    years = sorted(aqi["Year"].unique())
    soil = align_static_features(load_soil_profiles(resolve_path(base_dir, args.soil_html)), years)
    cover = align_landcover_with_years(load_landcover_features(resolve_path(base_dir, args.landcover_zip)), years)
    dataset, metrics = train_and_predict(
        build_feature_frame(aqi, soil, cover),
        target=args.target,
        test_size=args.test_size,
        random_state=args.random_state,
    )
    export_geojson(dataset, resolve_path(base_dir, args.output_geojson))
    metrics_path = resolve_path(base_dir, args.metrics_json)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    logging.info("Metrics saved to %s", metrics_path)
    logging.info("Pipeline complete: RMSE=%.3f, R2=%.3f", metrics["rmse"], metrics["r2"])

def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="California environmental risk modeling pipeline using XGBoost")
    data_dir = Path("data")
    parser.add_argument("--aqi-csv", default=data_dir / "AQI By State 1980-2022.csv", help="Path to the AQI CSV file")
    parser.add_argument("--soil-html", default=data_dir / "QueryResults.aspx.html", help="Path to the soil HTML export")
    parser.add_argument("--landcover-zip", default=data_dir / "NLCD_miethh8p2zwoy1.zip", help="Path to the NLCD ZIP archive")
    parser.add_argument("--target", default="Max AQI", help="AQI column to use as prediction target")
    parser.add_argument("--output-geojson", default=data_dir / "outputs" / "predictions.geojson", help="Destination GeoJSON path")
    parser.add_argument("--metrics-json", default=data_dir / "outputs" / "metrics.json", help="Where to write evaluation metrics")
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split size for model evaluation")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed for reproducibility")
    return parser

def main(argv=None) -> None:
    args = build_arg_parser().parse_args(argv)
    run_pipeline(args)

if __name__ == "__main__":
    main()
