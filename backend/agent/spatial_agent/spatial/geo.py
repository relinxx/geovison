"""GeoJSON helpers for converting parcel features into optimization records."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
import time
from typing import Any

from shapely.geometry import Point, shape
from shapely.geometry.base import BaseGeometry

from .config import DEFAULT_LAND_USE_LABELS
from .types import AdjacencyMap, OptimizationContext, ParcelRecord


def _clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return min(max(value, lower), upper)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _extract_geometry(feature: Mapping[str, Any]) -> BaseGeometry:
    raw_geometry = feature.get("geometry")
    if not raw_geometry:
        return Point(0.0, 0.0)
    try:
        return shape(raw_geometry)
    except Exception:
        return Point(0.0, 0.0)


def _geometry_area_m2(geometry: BaseGeometry) -> float:
    if geometry.is_empty:
        return 0.0

    # GeoJSON is often WGS84, so use geodesic area when pyproj is available.
    try:
        from pyproj import Geod

        geod = Geod(ellps="WGS84")
        area, _ = geod.geometry_area_perimeter(geometry)
        return float(abs(area))
    except Exception:
        return float(abs(geometry.area))


def normalize_risk_score(properties: Mapping[str, Any]) -> float:
    """Return a 0..1 environmental risk score from known parcel fields."""
    if "risk_score_norm" in properties:
        return _clamp(_safe_float(properties.get("risk_score_norm"), 0.0))
    if "environmental_risk" in properties:
        return _clamp(_safe_float(properties.get("environmental_risk"), 0.0))
    if "xgb_risk_score" in properties:
        return _clamp(_safe_float(properties.get("xgb_risk_score"), 0.0) / 100.0)
    if "rule_risk_score" in properties:
        return _clamp(_safe_float(properties.get("rule_risk_score"), 0.0) / 100.0)
    return 0.0


def extract_suitability_scores(
    properties: Mapping[str, Any],
    land_use_labels: Sequence[str] = DEFAULT_LAND_USE_LABELS,
) -> dict[str, float]:
    """Extract suitability scores keyed by land-use label."""
    normalized_labels = tuple(label.strip().lower() for label in land_use_labels)
    suitability: dict[str, float] = {}
    for label in normalized_labels:
        raw_value = properties.get(f"suitability_{label}", properties.get(label, 0.0))
        suitability[label] = _clamp(_safe_float(raw_value, 0.0))
    return suitability


def infer_allowed_use_labels(
    properties: Mapping[str, Any],
    land_use_labels: Sequence[str] = DEFAULT_LAND_USE_LABELS,
) -> tuple[str, ...]:
    """Infer allowed uses from explicit fields, zoning code, and GP land use."""
    normalized_labels = tuple(label.strip().lower() for label in land_use_labels)

    explicit = properties.get("allowed_uses")
    if explicit:
        if isinstance(explicit, str):
            tokens = [token.strip().lower() for token in explicit.split(",") if token]
        elif isinstance(explicit, Iterable):
            tokens = [str(token).strip().lower() for token in explicit if token]
        else:
            tokens = []
        from_explicit = tuple(label for label in normalized_labels if label in tokens)
        if from_explicit:
            return from_explicit

    text_blob = " ".join(
        str(properties.get(field, ""))
        for field in ("ZONING_CODE", "GP_LAND_USE", "zoning_code", "gp_land_use")
    ).lower()

    allowed: set[str] = set()
    keyword_map: dict[str, tuple[str, ...]] = {
        "residential": ("residential", "rs", "rm", "r-"),
        "commercial": ("commercial", "cn", "cc", "cg", "c-"),
        "industrial": ("industrial", "ig", "il", "ih", "i-"),
        "green": ("green", "open space", "park", "agri", "conservation"),
    }

    if "mixed" in text_blob:
        allowed.update({"residential", "commercial"})

    for label in normalized_labels:
        for token in keyword_map.get(label, ()):
            if token in text_blob:
                allowed.add(label)
                break

    if not allowed:
        return normalized_labels
    return tuple(label for label in normalized_labels if label in allowed)


def build_parcels_from_geojson(
    features: Iterable[Mapping[str, Any]],
    land_use_labels: Sequence[str] = DEFAULT_LAND_USE_LABELS,
) -> tuple[ParcelRecord, ...]:
    """Convert GeoJSON features into typed `ParcelRecord` values."""
    normalized_labels = tuple(label.strip().lower() for label in land_use_labels)
    use_code_lookup = {label: index for index, label in enumerate(normalized_labels)}
    default_allowed_codes = tuple(range(len(normalized_labels)))

    parcels: list[ParcelRecord] = []
    for index, feature in enumerate(features):
        properties = feature.get("properties", {})
        if not isinstance(properties, Mapping):
            properties = {}

        geometry = _extract_geometry(feature)
        centroid = geometry.centroid if not geometry.is_empty else Point(0.0, 0.0)

        centroid_data = properties.get("centroid")
        if isinstance(centroid_data, Mapping):
            centroid_x = _safe_float(centroid_data.get("x"), float(centroid.x))
            centroid_y = _safe_float(centroid_data.get("y"), float(centroid.y))
        else:
            centroid_x = _safe_float(properties.get("centroid_x"), float(centroid.x))
            centroid_y = _safe_float(properties.get("centroid_y"), float(centroid.y))

        parcel_id = (
            feature.get("id")
            or properties.get("parcel_id")
            or properties.get("APN")
            or properties.get("join_key")
            or f"parcel-{index}"
        )
        parcel_id = str(parcel_id)

        allowed_labels = infer_allowed_use_labels(properties, normalized_labels)
        allowed_codes = tuple(
            use_code_lookup[label]
            for label in allowed_labels
            if label in use_code_lookup
        )
        if not allowed_codes:
            allowed_codes = default_allowed_codes

        parcels.append(
            ParcelRecord(
                parcel_id=parcel_id,
                area_m2=_geometry_area_m2(geometry),
                centroid_x=centroid_x,
                centroid_y=centroid_y,
                risk_score_norm=normalize_risk_score(properties),
                suitability=extract_suitability_scores(properties, normalized_labels),
                allowed_use_codes=allowed_codes,
                properties=dict(properties),
            )
        )

    return tuple(parcels)


def build_adjacency_from_geojson(
    features: Sequence[Mapping[str, Any]],
    adjacency_predicate: str = "touches",
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
    progress_interval: int = 50,
) -> AdjacencyMap:
    """Build an undirected parcel adjacency map from feature geometries."""
    started_at = time.perf_counter()
    geometries = [_extract_geometry(feature) for feature in features]
    neighbors: dict[int, set[int]] = {idx: set() for idx in range(len(geometries))}
    comparisons = 0

    safe_progress_interval = max(1, int(progress_interval))
    total = len(geometries)

    def emit(event: dict[str, Any]) -> None:
        if progress_callback is None:
            return
        try:
            progress_callback(event)
        except Exception:
            return

    emit(
        {
            "stage": "adjacency_started",
            "total_items": total,
            "elapsed_seconds": 0.0,
            "predicate": adjacency_predicate,
        }
    )

    for left_idx in range(len(geometries)):
        left_geom = geometries[left_idx]
        if left_geom.is_empty:
            continue

        if (
            left_idx == 0
            or (left_idx + 1) % safe_progress_interval == 0
            or left_idx == total - 1
        ):
            elapsed = time.perf_counter() - started_at
            emit(
                {
                    "stage": "adjacency_progress",
                    "completed_items": left_idx + 1,
                    "total_items": total,
                    "progress_ratio": (left_idx + 1) / float(max(1, total)),
                    "elapsed_seconds": elapsed,
                    "comparisons": comparisons,
                }
            )

        for right_idx in range(left_idx + 1, len(geometries)):
            right_geom = geometries[right_idx]
            if right_geom.is_empty:
                continue
            comparisons += 1

            if adjacency_predicate == "intersects":
                is_adjacent = left_geom.intersects(right_geom)
            else:
                is_adjacent = left_geom.touches(right_geom)

            if is_adjacent:
                neighbors[left_idx].add(right_idx)
                neighbors[right_idx].add(left_idx)

    edge_count = sum(len(values) for values in neighbors.values()) // 2
    elapsed = time.perf_counter() - started_at
    emit(
        {
            "stage": "adjacency_completed",
            "total_items": total,
            "elapsed_seconds": elapsed,
            "comparisons": comparisons,
            "edge_count": edge_count,
        }
    )

    return {idx: tuple(sorted(values)) for idx, values in neighbors.items()}


def build_context_from_geojson(
    features: Iterable[Mapping[str, Any]],
    land_use_labels: Sequence[str] = DEFAULT_LAND_USE_LABELS,
    include_adjacency: bool = True,
    adjacency_predicate: str = "touches",
) -> OptimizationContext:
    """Construct a full optimization context from raw parcel features."""
    feature_list = list(features)
    parcels = build_parcels_from_geojson(feature_list, land_use_labels)
    adjacency: AdjacencyMap = {}
    if include_adjacency:
        adjacency = build_adjacency_from_geojson(
            feature_list,
            adjacency_predicate=adjacency_predicate,
        )
    return OptimizationContext(
        parcels=parcels,
        land_use_labels=tuple(land_use_labels),
        adjacency=adjacency,
    )
