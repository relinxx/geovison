from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from pyproj import CRS, Transformer
from shapely.geometry import shape
from shapely.ops import transform


_EPSG_RE = re.compile(r"^EPSG:(\d+)$", re.IGNORECASE)


def get_global_seed() -> int:
    raw = os.getenv("GEOVISION_LAYOUT_GLOBAL_SEED", "0")
    try:
        return int(raw)
    except Exception:
        return 0


def parse_crs(crs_value: Optional[str]) -> Optional[CRS]:
    if not crs_value:
        return None
    try:
        return CRS.from_user_input(crs_value)
    except Exception:
        m = _EPSG_RE.match(str(crs_value).strip())
        if m:
            try:
                return CRS.from_epsg(int(m.group(1)))
            except Exception:
                return None
        return None


def detect_source_crs(plan_geojson: Dict[str, Any], override: Optional[str] = None) -> CRS:
    """Detect CRS for a GeoJSON FeatureCollection.

    Priority:
    1) override (e.g. job params `source_crs`)
    2) GeoJSON `crs` object if present
    3) default EPSG:4326
    """

    if override:
        crs = parse_crs(override)
        if crs is not None:
            return crs

    crs_obj = plan_geojson.get("crs")
    if isinstance(crs_obj, dict):
        props = crs_obj.get("properties") if isinstance(crs_obj.get("properties"), dict) else {}
        name = props.get("name") if isinstance(props, dict) else None
        crs = parse_crs(name)
        if crs is not None:
            return crs

    return CRS.from_epsg(4326)


def choose_utm_crs_from_lonlat(lon: float, lat: float) -> CRS:
    zone = int((lon + 180.0) // 6.0) + 1
    if lat >= 0:
        epsg = 32600 + zone
    else:
        epsg = 32700 + zone
    return CRS.from_epsg(epsg)


def choose_metric_crs(plan_geojson: Dict[str, Any], source_crs: CRS) -> CRS:
    """Choose a metric CRS for computations.

    If source is geographic (lon/lat), pick UTM based on centroid.
    Otherwise reuse source CRS.
    """

    if source_crs.is_geographic:
        # Compute centroid in lon/lat
        try:
            feats = plan_geojson.get("features") or []
            geoms = []
            for f in feats:
                g = f.get("geometry")
                if not g:
                    continue
                geoms.append(shape(g))
            if not geoms:
                return CRS.from_epsg(3857)
            union = geoms[0]
            for gg in geoms[1:]:
                union = union.union(gg)
            c = union.centroid
            return choose_utm_crs_from_lonlat(float(c.x), float(c.y))
        except Exception:
            return CRS.from_epsg(3857)

    return source_crs


def reproject_geojson_fc(fc: Dict[str, Any], src: CRS, dst: CRS) -> Dict[str, Any]:
    if src == dst:
        return fc

    transformer = Transformer.from_crs(src, dst, always_xy=True)

    def _tx(x, y, z=None):
        return transformer.transform(x, y)

    out = {**fc}
    feats = []
    for f in fc.get("features") or []:
        g = f.get("geometry")
        if not g:
            feats.append(f)
            continue
        try:
            geom = shape(g)
            geom2 = transform(_tx, geom)
            feats.append({**f, "geometry": geom2.__geo_interface__})
        except Exception:
            feats.append(f)

    out["features"] = feats
    return out


def make_valid_geom(geom):
    try:
        if hasattr(geom, "is_valid") and geom.is_valid:
            return geom
    except Exception:
        pass
    try:
        # Shapely 2.x
        from shapely.validation import make_valid  # type: ignore

        return make_valid(geom)
    except Exception:
        try:
            return geom.buffer(0)
        except Exception:
            return geom
