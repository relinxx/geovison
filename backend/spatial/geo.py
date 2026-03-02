"""Geometry utilities for spatial land-use optimization.

Handles parcel parsing, adjacency building, area computation, and geometry validation.
"""

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, shape
from shapely.strtree import STRtree
from shapely.validation import explain_validity, make_valid

logger = logging.getLogger(__name__)

# Land use categories
LAND_USES = ["residential", "commercial", "industrial", "green", "mixed"]
BUILT_USES = {"residential", "commercial", "industrial", "mixed"}

# Backward-compatible mappings expected by some tests/modules
USE_TO_IDX = {u: i for i, u in enumerate(LAND_USES)}
IDX_TO_USE = {i: u for i, u in enumerate(LAND_USES)}

# Default values for missing data
DEFAULT_RISK_SCORE = 0.5
DEFAULT_ALLOWED_USES = LAND_USES  # Permissive if not specified


class Parcel:
    """Represents a single parcel with geometry and attributes."""
    
    def __init__(
        self,
        parcel_id: str,
        geometry: Any,
        area: Optional[float] = None,
        risk_score: Optional[float] = None,
        allowed_uses: Optional[List[str]] = None,
        original_properties: Optional[Dict] = None
    ):
        self.id = parcel_id
        self.geometry = geometry
        self.area = area if area is not None else self._compute_area(geometry)
        self.risk_score = risk_score if risk_score is not None else DEFAULT_RISK_SCORE
        self.allowed_uses = allowed_uses if allowed_uses is not None else DEFAULT_ALLOWED_USES.copy()
        self.original_properties = original_properties or {}
        self._bounds = None
    
    def _compute_area(self, geom) -> float:
        """Compute area in square meters (reproject to Web Mercator)."""
        try:
            gdf = gpd.GeoDataFrame(geometry=[geom], crs="EPSG:4326")
            gdf = gdf.to_crs("EPSG:3857")
            return float(gdf.geometry.area.iloc[0])
        except Exception as e:
            logger.warning(f"Failed to compute area: {e}")
            return 0.0
    
    def get_bounds(self) -> Tuple[float, float, float, float]:
        """Get bounding box (minx, miny, maxx, maxy)."""
        if self._bounds is None:
            self._bounds = self.geometry.bounds
        return self._bounds
    
    def is_built_use(self, use: str) -> bool:
        """Check if land use is considered 'built' (affects risk calculation)."""
        return use in BUILT_USES
    
    def to_geojson_feature(self, plan_use: Optional[str] = None) -> Dict[str, Any]:
        """Convert to GeoJSON Feature dict."""
        props = dict(self.original_properties)
        props.update({
            "parcel_id": self.id,
            "area": self.area,
            "risk_score": self.risk_score,
            "allowed_uses": self.allowed_uses,
        })
        if plan_use is not None:
            props["plan_use"] = plan_use
        
        return {
            "type": "Feature",
            "properties": props,
            "geometry": self.geometry.__geo_interface__
        }


def sanitize_geometry(geom) -> Any:
    """Repair invalid geometry using make_valid."""
    if geom.is_valid:
        return geom
    
    try:
        repaired = make_valid(geom)
        if repaired.is_valid:
            logger.debug("Successfully repaired invalid geometry")
            return repaired
    except Exception as e:
        logger.warning(f"Could not repair geometry: {e}")
    
    return geom


def parse_parcels(geojson: Dict[str, Any]) -> List[Parcel]:
    """Parse GeoJSON FeatureCollection into list of Parcel objects.
    
    Validates input and handles missing fields with defaults.
    
    Args:
        geojson: GeoJSON FeatureCollection dict
        
    Returns:
        List of Parcel objects
        
    Raises:
        ValueError: If input is invalid or empty
    """
    if not isinstance(geojson, dict):
        raise ValueError("Input must be a GeoJSON object (dict)")
    
    if geojson.get("type") != "FeatureCollection":
        raise ValueError("Input must be a GeoJSON FeatureCollection")
    
    features = geojson.get("features", [])
    if not features:
        raise ValueError("FeatureCollection contains no features")
    
    parcels = []
    for i, feature in enumerate(features):
        try:
            parcel = _parse_single_parcel(feature, index=i)
            parcels.append(parcel)
        except Exception as e:
            logger.warning(f"Failed to parse parcel {i}: {e}")
            continue
    
    if not parcels:
        raise ValueError("No valid parcels could be parsed from input")
    
    logger.info(f"Parsed {len(parcels)} parcels from GeoJSON")
    return parcels


def _parse_single_parcel(feature: Dict[str, Any], index: int) -> Parcel:
    """Parse a single GeoJSON feature into a Parcel."""
    if not isinstance(feature, dict):
        raise ValueError("Feature must be a dict")
    
    if feature.get("type") != "Feature":
        raise ValueError("Feature must have type 'Feature'")
    
    # Extract ID from various possible fields
    props = feature.get("properties", {}) or {}
    parcel_id = (
        props.get("id")
        or props.get("parcel_id")
        or props.get("apn")
        or props.get("APN")
        or f"parcel_{index}"
    )
    
    # Parse geometry
    geom_dict = feature.get("geometry")
    if not geom_dict:
        raise ValueError("Feature missing geometry")
    
    try:
        geom = shape(geom_dict)
        geom = sanitize_geometry(geom)
    except Exception as e:
        raise ValueError(f"Invalid geometry: {e}")
    
    # Extract optional fields with defaults
    risk_score = props.get("risk_score")
    if risk_score is not None:
        try:
            risk_score = float(risk_score)
            risk_score = max(0.0, min(1.0, risk_score))  # Clamp to [0, 1]
        except (TypeError, ValueError):
            logger.warning(f"Invalid risk_score for {parcel_id}, using default")
            risk_score = None
    
    # Parse allowed uses
    allowed_uses = None
    if "allowed_uses" in props:
        uses = props["allowed_uses"]
        if isinstance(uses, str):
            allowed_uses = [u.strip() for u in uses.split(",")]
        elif isinstance(uses, list):
            allowed_uses = uses
    elif "zoning_code" in props:
        # Map zoning codes to land uses (simplified mapping)
        zoning = str(props["zoning_code"]).upper()
        allowed_uses = _zoning_to_uses(zoning)
    
    # Pre-computed area (optional)
    area = props.get("area")
    if area is not None:
        try:
            area = float(area)
        except (TypeError, ValueError):
            area = None
    
    return Parcel(
        parcel_id=parcel_id,
        geometry=geom,
        area=area,
        risk_score=risk_score,
        allowed_uses=allowed_uses,
        original_properties=props
    )


def _zoning_to_uses(zoning: str) -> List[str]:
    """Simple zoning code to land use mapping."""
    zoning = zoning.upper()
    
    # Residential zones
    if any(x in zoning for x in ["R-", "RS", "RD", "RM", "RH", "R1", "R2", "R3"]):
        return ["residential", "green"]
    
    # Commercial zones
    if any(x in zoning for x in ["C-", "CC", "CN", "CG", "C1", "C2", "MIXED"]):
        return ["commercial", "residential", "mixed"]
    
    # Industrial zones
    if any(x in zoning for x in ["M-", "MI", "MX", "IP", "IL", "I-"]):
        return ["industrial", "commercial", "mixed"]
    
    # Open space / conservation
    if any(x in zoning for x in ["OS", "OC", "RE", "A-", "AG", "CONSERVE"]):
        return ["green"]
    
    # Default: permissive
    return LAND_USES.copy()


def build_adjacency(parcels: List[Parcel], touch_tolerance: float = 1e-6) -> Dict[int, Set[int]]:
    """Build adjacency graph using STRtree spatial index.
    
    Two parcels are adjacent if their geometries touch (share boundary)
    or are within tolerance distance.
    
    Args:
        parcels: List of Parcel objects
        touch_tolerance: Buffer distance for detecting near-touching parcels (degrees)
        
    Returns:
        Dict mapping parcel index to set of adjacent parcel indices
    """
    if not parcels:
        return {}
    
    # Build spatial index
    geometries = [p.geometry for p in parcels]
    tree = STRtree(geometries)
    
    adjacency: Dict[int, Set[int]] = {i: set() for i in range(len(parcels))}
    
    for i, parcel in enumerate(parcels):
        # Query with small buffer to catch near-touching parcels
        buffered = parcel.geometry.buffer(touch_tolerance)
        candidates = tree.query(buffered)
        
        for j in candidates:
            if i == j:
                continue
            
            other = parcels[j]
            
            # Check if geometries actually touch or intersect
            if parcel.geometry.touches(other.geometry):
                adjacency[i].add(j)
                adjacency[j].add(i)
            elif parcel.geometry.intersects(other.geometry):
                # Check if it's more than just a touch (overlap)
                intersection = parcel.geometry.intersection(other.geometry)
                if intersection.length > 0 and intersection.area < touch_tolerance:
                    # Boundary intersection (line or point)
                    adjacency[i].add(j)
                    adjacency[j].add(i)
    
    # Log statistics
    total_edges = sum(len(neighbors) for neighbors in adjacency.values()) // 2
    avg_degree = np.mean([len(neighbors) for neighbors in adjacency.values()])
    logger.info(f"Built adjacency: {len(parcels)} nodes, {total_edges} edges, avg degree {avg_degree:.2f}")
    
    return adjacency


def compute_shared_boundary_length(p1: Parcel, p2: Parcel) -> float:
    """Compute length of shared boundary between two parcels (in meters).
    
    Returns:
        Shared boundary length in meters (approximate)
    """
    try:
        intersection = p1.geometry.intersection(p2.geometry)
        if intersection.is_empty:
            return 0.0
        
        # Reproject to metric CRS for length calculation
        gdf = gpd.GeoDataFrame(geometry=[intersection], crs="EPSG:4326")
        gdf = gdf.to_crs("EPSG:3857")
        
        geom = gdf.geometry.iloc[0]
        if geom.geom_type == "LineString":
            return float(geom.length)
        elif geom.geom_type == "MultiLineString":
            return float(geom.length)
        elif geom.geom_type in ("Point", "MultiPoint"):
            return 0.0
        else:
            # Polygon intersection - return perimeter contribution
            return float(geom.boundary.length)
    except Exception as e:
        logger.debug(f"Failed to compute shared boundary: {e}")
        return 0.0


def validate_parcels(parcels: List[Parcel]) -> Tuple[bool, List[str]]:
    """Validate parcel list and return warnings.
    
    Returns:
        (is_valid, list_of_warnings)
    """
    warnings = []
    
    if len(parcels) == 0:
        return False, ["No parcels provided"]
    
    if len(parcels) > 10000:
        warnings.append(f"Large parcel count ({len(parcels)}), may be slow")
    
    # Check for missing risk scores
    missing_risk = sum(1 for p in parcels if p.risk_score == DEFAULT_RISK_SCORE)
    if missing_risk > 0:
        warnings.append(f"{missing_risk} parcels missing risk_score, using default {DEFAULT_RISK_SCORE}")
    
    # Check for permissive zoning
    permissive = sum(1 for p in parcels if set(p.allowed_uses) == set(LAND_USES))
    if permissive == len(parcels):
        warnings.append("All parcels have permissive zoning (no constraints)")
    
    # Check for zero-area parcels
    zero_area = sum(1 for p in parcels if p.area <= 0)
    if zero_area > 0:
        warnings.append(f"{zero_area} parcels have zero or negative area")
    
    # Check for invalid geometries
    invalid = sum(1 for p in parcels if not p.geometry.is_valid)
    if invalid > 0:
        warnings.append(f"{invalid} parcels have invalid geometry (attempted repair)")
    
    return len(warnings) == 0 or missing_risk == len(parcels), warnings
