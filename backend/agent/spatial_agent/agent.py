"""Spatial Agent - Generates spatial data and geometries."""

import hashlib
import json
import logging
from typing import Any, Callable, Dict, List, Optional, Union

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Polygon, MultiPolygon, shape
from shapely.ops import unary_union, split
from shapely.validation import explain_validity, make_valid

logger = logging.getLogger(__name__)


class SpatialAgent:
    """Agent responsible for spatial data generation and manipulation."""
    
    def __init__(self):
        """Initialize the spatial agent with caching."""
        self.cache = {}
        self.cache_max_size = 100
        logger.info("SpatialAgent initialized with caching")
    
    def _validate_parcels(self, parcels: List[Dict[str, Any]]) -> None:
        """Validate parcel GeoJSON features."""
        if not parcels:
            raise ValueError("Parcels list cannot be empty")
        
        for i, parcel in enumerate(parcels):
            if not isinstance(parcel, dict):
                raise ValueError(f"Parcel {i} must be a dictionary")
            
            if "type" not in parcel or parcel["type"] != "Feature":
                raise ValueError(f"Parcel {i} must be a GeoJSON Feature")
            
            if "geometry" not in parcel:
                raise ValueError(f"Parcel {i} missing geometry")
            
            geom = parcel["geometry"]
            if "type" not in geom or "coordinates" not in geom:
                raise ValueError(f"Parcel {i} has invalid geometry")
            
            # Validate geometry is valid
            try:
                shapely_geom = shape(geom)
                if not shapely_geom.is_valid:
                    logger.warning(f"Parcel {i} has invalid geometry: {explain_validity(shapely_geom)}")
            except Exception as e:
                raise ValueError(f"Parcel {i} has unparseable geometry: {e}")

    def _validate_parameters(
        self,
        generation_type: str,
        parameters: Dict[str, Any]
    ) -> None:
        """Validate parameters for specific generation types."""
        valid_types = ["parcel_subdivision", "buffer_zones", "voronoi", "grid", "merge_parcels", "split_parcels"]
        if generation_type not in valid_types:
            raise ValueError(f"Unknown generation type: {generation_type}. Valid types: {valid_types}")
        
        if generation_type == "parcel_subdivision":
            target_area = parameters.get("target_area", 1000.0)
            min_area = parameters.get("min_area", 100.0)
            
            if target_area <= 0:
                raise ValueError("target_area must be positive")
            if min_area <= 0:
                raise ValueError("min_area must be positive")
            if min_area > target_area:
                raise ValueError("min_area cannot exceed target_area")
        
        elif generation_type == "buffer_zones":
            distance = parameters.get("distance", 50.0)
            if distance <= 0:
                raise ValueError("buffer distance must be positive")
        
        elif generation_type == "grid":
            cell_size = parameters.get("cell_size", 100.0)
            if cell_size <= 0:
                raise ValueError("cell_size must be positive")
        
        elif generation_type == "split_parcels":
            if "split_geometry" not in parameters:
                raise ValueError("split_geometry is required for split_parcels")

    def _repair_geometry(self, geom) -> Union[Polygon, MultiPolygon]:
        """Repair invalid geometry if possible."""
        if geom.is_valid:
            return geom
        
        try:
            repaired = make_valid(geom)
            if repaired.is_valid:
                logger.info("Successfully repaired invalid geometry")
                return repaired
        except Exception as e:
            logger.warning(f"Could not repair geometry: {e}")
        
        return geom

    def _compute_cache_key(
        self,
        parcels: List[Dict[str, Any]],
        generation_type: str,
        parameters: Dict[str, Any]
    ) -> str:
        """Compute cache key for request including geometry content."""
        # Hash geometry content to detect changes
        geom_hashes = []
        for p in parcels:
            geom = json.dumps(p.get("geometry", {}), sort_keys=True)
            geom_hashes.append(hashlib.md5(geom.encode()).hexdigest()[:8])
        
        cache_data = {
            "parcel_count": len(parcels),
            "geom_hashes": geom_hashes,
            "generation_type": generation_type,
            "parameters": parameters
        }
        cache_str = json.dumps(cache_data, sort_keys=True)
        return hashlib.md5(cache_str.encode()).hexdigest()

    def _clean_cache_if_needed(self):
        """Remove oldest entries if cache exceeds max size."""
        if len(self.cache) > self.cache_max_size:
            # Remove oldest 20% of entries
            keys_to_remove = list(self.cache.keys())[:int(self.cache_max_size * 0.2)]
            for key in keys_to_remove:
                del self.cache[key]
            logger.info(f"Cleaned {len(keys_to_remove)} old cache entries")
    
    def generate(
        self,
        parcels: List[Dict[str, Any]],
        generation_type: str = "parcel_subdivision",
        parameters: Optional[Dict[str, Any]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Any]:
        """Generate spatial data with validation and caching."""
        if parameters is None:
            parameters = {}
        
        # Validate inputs
        self._validate_parcels(parcels)
        self._validate_parameters(generation_type, parameters)
        
        # Check cache
        use_cache = parameters.pop("use_cache", True)
        cache_key = None
        if use_cache:
            cache_key = self._compute_cache_key(parcels, generation_type, parameters)
            if cache_key in self.cache:
                logger.info(f"Cache hit for {generation_type}")
                return self.cache[cache_key]
        
        logger.info(f"Generating {generation_type} for {len(parcels)} parcels")
        
        try:
            if generation_type == "parcel_subdivision":
                result = self._subdivide_parcels(parcels, parameters, progress_callback)
            elif generation_type == "buffer_zones":
                result = self._create_buffer_zones(parcels, parameters)
            elif generation_type == "voronoi":
                result = self._generate_voronoi(parcels, parameters)
            elif generation_type == "grid":
                result = self._generate_grid(parcels, parameters)
            elif generation_type == "merge_parcels":
                result = self._merge_parcels(parcels, parameters)
            elif generation_type == "split_parcels":
                result = self._split_parcels(parcels, parameters, progress_callback)
            else:
                raise ValueError(f"Unknown generation type: {generation_type}")
            
            logger.info(f"Successfully generated {len(result.get('features', []))} features")
            
            # Store in cache
            if use_cache and cache_key:
                self._clean_cache_if_needed()
                self.cache[cache_key] = result
            
            return result
            
        except Exception as e:
            logger.error(f"Error in spatial generation: {e}", exc_info=True)
            raise ValueError(f"Spatial generation failed: {str(e)}")
    
    def _subdivide_parcels(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any],
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Any]:
        """Enhanced parcel subdivision with MultiPolygon handling and progress tracking."""
        target_area = parameters.get("target_area", 1000.0)
        min_area = parameters.get("min_area", 100.0)
        method = parameters.get("method", "grid")  # grid, quadtree
        
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        subdivided_features = []
        total = len(gdf)
        
        for idx, row in gdf.iterrows():
            if progress_callback:
                progress_callback(idx + 1, total)
            
            geom = row.geometry
            geom = self._repair_geometry(geom)
            
            if isinstance(geom, MultiPolygon):
                for poly_idx, poly in enumerate(geom.geoms):
                    subdivided_features.extend(
                        self._subdivide_single_polygon(
                            poly, row, f"{idx}_{poly_idx}", target_area, min_area, method
                        )
                    )
            elif isinstance(geom, Polygon):
                subdivided_features.extend(
                    self._subdivide_single_polygon(
                        geom, row, str(idx), target_area, min_area, method
                    )
                )
            else:
                logger.warning(f"Skipping unsupported geometry type: {type(geom)}")
        
        return {
            "type": "FeatureCollection",
            "features": subdivided_features
        }

    def _subdivide_single_polygon(
        self,
        geom: Polygon,
        row: pd.Series,
        parent_idx: str,
        target_area: float,
        min_area: float,
        method: str
    ) -> List[Dict[str, Any]]:
        """Subdivide a single polygon using grid or quadtree method."""
        area_m2 = geom.area
        
        if area_m2 < target_area:
            return [{
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "subdivision_id": f"{parent_idx}_0",
                    "parent_id": parent_idx,
                    "area_m2": area_m2
                },
                "geometry": gpd.GeoSeries([geom], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0].__geo_interface__
            }]
        
        if method == "grid":
            return self._grid_subdivide(geom, row, parent_idx, target_area, min_area)
        elif method == "quadtree":
            return self._quadtree_subdivide(geom, row, parent_idx, target_area, min_area)
        else:
            return self._grid_subdivide(geom, row, parent_idx, target_area, min_area)

    def _grid_subdivide(
        self,
        geom: Polygon,
        row: pd.Series,
        parent_idx: str,
        target_area: float,
        min_area: float
    ) -> List[Dict[str, Any]]:
        """Subdivide using grid method."""
        area_m2 = geom.area
        bounds = geom.bounds
        minx, miny, maxx, maxy = bounds
        
        n_cells = max(1, int(np.ceil(area_m2 / target_area)))
        n_cols = max(1, int(np.sqrt(n_cells)))
        n_rows = max(1, int(np.ceil(n_cells / n_cols)))
        
        width = maxx - minx
        height = maxy - miny
        cell_width = width / n_cols
        cell_height = height / n_rows
        
        features = []
        sub_count = 0
        
        for i in range(n_rows):
            for j in range(n_cols):
                cell_minx = minx + j * cell_width
                cell_miny = miny + i * cell_height
                cell_maxx = cell_minx + cell_width
                cell_maxy = cell_miny + cell_height
                
                cell = Polygon([
                    (cell_minx, cell_miny),
                    (cell_maxx, cell_miny),
                    (cell_maxx, cell_maxy),
                    (cell_minx, cell_maxy)
                ])
                
                cell_geom = geom.intersection(cell)
                
                if isinstance(cell_geom, MultiPolygon):
                    for sub_cell in cell_geom.geoms:
                        if sub_cell.area >= min_area:
                            props = row.drop("geometry").to_dict()
                            props["subdivision_id"] = f"{parent_idx}_{sub_count}"
                            props["parent_id"] = parent_idx
                            props["area_m2"] = sub_cell.area
                            
                            features.append({
                                "type": "Feature",
                                "properties": props,
                                "geometry": gpd.GeoSeries([sub_cell], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0].__geo_interface__
                            })
                            sub_count += 1
                elif isinstance(cell_geom, Polygon) and cell_geom.area >= min_area:
                    props = row.drop("geometry").to_dict()
                    props["subdivision_id"] = f"{parent_idx}_{sub_count}"
                    props["parent_id"] = parent_idx
                    props["area_m2"] = cell_geom.area
                    
                    features.append({
                        "type": "Feature",
                        "properties": props,
                        "geometry": gpd.GeoSeries([cell_geom], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
                    sub_count += 1
        
        return features

    def _quadtree_subdivide(
        self,
        geom: Polygon,
        row: pd.Series,
        parent_idx: str,
        target_area: float,
        min_area: float
    ) -> List[Dict[str, Any]]:
        """Subdivide using quadtree method (recursive)."""
        features = []
        
        def subdivide_recursive(poly: Polygon, depth: int, counter: List[int]):
            if poly.area <= target_area or depth > 10:
                if poly.area >= min_area:
                    props = row.drop("geometry").to_dict()
                    props["subdivision_id"] = f"{parent_idx}_{counter[0]}"
                    props["parent_id"] = parent_idx
                    props["area_m2"] = poly.area
                    props["quadtree_depth"] = depth
                    
                    features.append({
                        "type": "Feature",
                        "properties": props,
                        "geometry": gpd.GeoSeries([poly], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
                    counter[0] += 1
                return
            
            bounds = poly.bounds
            minx, miny, maxx, maxy = bounds
            midx = (minx + maxx) / 2
            midy = (miny + maxy) / 2
            
            quadrants = [
                Polygon([(minx, miny), (midx, miny), (midx, midy), (minx, midy)]),
                Polygon([(midx, miny), (maxx, miny), (maxx, midy), (midx, midy)]),
                Polygon([(minx, midy), (midx, midy), (midx, maxy), (minx, maxy)]),
                Polygon([(midx, midy), (maxx, midy), (maxx, maxy), (midx, maxy)])
            ]
            
            for quad in quadrants:
                intersection = poly.intersection(quad)
                if not intersection.is_empty and intersection.area > min_area:
                    if isinstance(intersection, MultiPolygon):
                        for sub_poly in intersection.geoms:
                            subdivide_recursive(sub_poly, depth + 1, counter)
                    elif isinstance(intersection, Polygon):
                        subdivide_recursive(intersection, depth + 1, counter)
        
        subdivide_recursive(geom, 0, [0])
        return features
    
    def _create_buffer_zones(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create buffer zones around parcels."""
        distance = parameters.get("distance", 50.0)  # meters
        units = parameters.get("units", "meters")
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        
        # Reproject to metric CRS for buffering
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        # Create buffers
        buffered = gdf.copy()
        buffered.geometry = gdf.geometry.buffer(distance)
        
        # Convert back to 4326 and create features
        buffered = buffered.to_crs("EPSG:4326")
        
        features = []
        for idx, row in buffered.iterrows():
            features.append({
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "buffer_distance": distance,
                    "buffer_units": units
                },
                "geometry": row.geometry.__geo_interface__
            })
        
        return {
            "type": "FeatureCollection",
            "features": features
        }
    
    def _generate_voronoi(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate Voronoi diagrams with proper clipping and cell matching using spatial join."""
        try:
            from shapely.ops import voronoi_diagram
        except ImportError:
            raise ImportError("shapely >= 2.0 required for Voronoi generation")
        
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        # Get centroids
        centroids = gdf.geometry.centroid
        
        # Create bounding box for clipping with buffer
        bounds = gdf.total_bounds
        buffer_pct = parameters.get("buffer_percent", 0.1)
        width = bounds[2] - bounds[0]
        height = bounds[3] - bounds[1]
        
        clip_box = Polygon([
            (bounds[0] - width * buffer_pct, bounds[1] - height * buffer_pct),
            (bounds[2] + width * buffer_pct, bounds[1] - height * buffer_pct),
            (bounds[2] + width * buffer_pct, bounds[3] + height * buffer_pct),
            (bounds[0] - width * buffer_pct, bounds[3] + height * buffer_pct)
        ])
        
        # Generate Voronoi using shapely
        from shapely.geometry import MultiPoint
        points = MultiPoint([p for p in centroids])
        voronoi_polys = voronoi_diagram(points, envelope=clip_box)
        
        # Create GeoDataFrame of Voronoi cells
        voronoi_df = gpd.GeoDataFrame(
            geometry=list(voronoi_polys.geoms),
            crs=metric_crs
        )
        
        # Create centroids GeoDataFrame for spatial join
        centroid_df = gpd.GeoDataFrame(
            geometry=centroids,
            crs=metric_crs
        )
        centroid_df["parcel_idx"] = range(len(centroid_df))
        
        # Spatial join: find which Voronoi cell contains each centroid
        joined = gpd.sjoin(centroid_df, voronoi_df, predicate="within", how="left")
        
        # Match cells to original parcels
        features = []
        for idx, row in gdf.iterrows():
            # Find the Voronoi cell for this parcel
            match = joined[joined["parcel_idx"] == idx]
            if len(match) > 0 and match.index_right.iloc[0] is not None:
                cell_idx = match.index_right.iloc[0]
                cell = voronoi_df.geometry.iloc[cell_idx]
                
                # Clip to bounding box
                cell_clipped = cell.intersection(clip_box)
                
                if not cell_clipped.is_empty:
                    features.append({
                        "type": "Feature",
                        "properties": {
                            **row.drop("geometry").to_dict(),
                            "voronoi_region": int(cell_idx),
                            "area_m2": cell_clipped.area,
                            "centroid_x": centroids.iloc[idx].x,
                            "centroid_y": centroids.iloc[idx].y
                        },
                        "geometry": gpd.GeoSeries([cell_clipped], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
            else:
                # Fallback: use original geometry if no match
                logger.warning(f"No Voronoi cell found for parcel {idx}, using original geometry")
                features.append({
                    "type": "Feature",
                    "properties": {
                        **row.drop("geometry").to_dict(),
                        "voronoi_region": None,
                        "area_m2": row.geometry.area
                    },
                    "geometry": gpd.GeoSeries([row.geometry], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
        
        return {
            "type": "FeatureCollection",
            "features": features
        }
    
    def _generate_grid(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate a grid overlay."""
        cell_size = parameters.get("cell_size", 100.0)  # meters
        cell_units = parameters.get("cell_units", "meters")
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        
        # Reproject to metric CRS
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        # Get overall bounds
        bounds = gdf.total_bounds
        minx, miny, maxx, maxy = bounds
        
        # Generate grid cells
        features = []
        cell_id = 0
        
        x = minx
        while x < maxx:
            y = miny
            while y < maxy:
                cell = Polygon([
                    (x, y),
                    (x + cell_size, y),
                    (x + cell_size, y + cell_size),
                    (x, y + cell_size)
                ])
                
                # Check intersection with any parcel
                intersects = gdf.geometry.intersects(cell).any()
                
                if intersects:
                    features.append({
                        "type": "Feature",
                        "properties": {
                            "cell_id": cell_id,
                            "cell_size": cell_size,
                            "cell_units": cell_units
                        },
                        "geometry": gpd.GeoSeries([cell], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
                    cell_id += 1
                
                y += cell_size
            x += cell_size
        
        return {
            "type": "FeatureCollection",
            "features": features
        }

    def _merge_parcels(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge adjacent parcels based on criteria."""
        merge_by = parameters.get("merge_by", "adjacency")  # adjacency, attribute, or threshold
        attribute = parameters.get("attribute")  # for attribute-based merging
        threshold = parameters.get("threshold", 0.0)  # for threshold-based merging
        
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        if merge_by == "adjacency":
            # Merge all touching parcels
            merged_geom = unary_union(gdf.geometry)
            
            # Handle MultiPolygon result
            if isinstance(merged_geom, MultiPolygon):
                features = []
                for i, poly in enumerate(merged_geom.geoms):
                    features.append({
                        "type": "Feature",
                        "properties": {
                            "merge_group": i,
                            "area_m2": poly.area,
                            "parcel_count": len(gdf),
                            "merge_by": "adjacency"
                        },
                        "geometry": gpd.GeoSeries([poly], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
            else:
                features = [{
                    "type": "Feature",
                    "properties": {
                        "merge_group": 0,
                        "area_m2": merged_geom.area,
                        "parcel_count": len(gdf),
                        "merge_by": "adjacency"
                    },
                    "geometry": gpd.GeoSeries([merged_geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                }]
        
        elif merge_by == "attribute" and attribute:
            if attribute not in gdf.columns:
                raise ValueError(f"Attribute '{attribute}' not found in parcel properties")
            
            # Group by attribute and merge within groups
            features = []
            for group_val, group_df in gdf.groupby(attribute):
                if len(group_df) == 0:
                    continue
                    
                merged_geom = unary_union(group_df.geometry)
                
                features.append({
                    "type": "Feature",
                    "properties": {
                        "merge_group": str(group_val),
                        "area_m2": merged_geom.area,
                        "parcel_count": len(group_df),
                        "merge_by": "attribute",
                        "merge_attribute": attribute
                    },
                    "geometry": gpd.GeoSeries([merged_geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
        
        elif merge_by == "threshold":
            # Merge parcels below area threshold with neighbors
            features = []
            
            for idx, row in gdf.iterrows():
                if row.geometry.area < threshold:
                    # Find touching parcels
                    touches = gdf[gdf.geometry.touches(row.geometry)]
                    if len(touches) > 0:
                        # Merge with largest touching parcel
                        largest_neighbor = touches.loc[touches.geometry.area.idxmax()]
                        merged = unary_union([row.geometry, largest_neighbor.geometry])
                        
                        features.append({
                            "type": "Feature",
                            "properties": {
                                "merge_group": f"threshold_{idx}",
                                "area_m2": merged.area,
                                "parcel_count": 2,
                                "merge_by": "threshold",
                                "original_area": row.geometry.area
                            },
                            "geometry": gpd.GeoSeries([merged], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                        })
                    else:
                        # No neighbors, keep as is
                        features.append({
                            "type": "Feature",
                            "properties": {
                                **row.drop("geometry").to_dict(),
                                "area_m2": row.geometry.area
                            },
                            "geometry": gpd.GeoSeries([row.geometry], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                        })
                else:
                    # Above threshold, keep as is
                    features.append({
                        "type": "Feature",
                        "properties": {
                            **row.drop("geometry").to_dict(),
                            "area_m2": row.geometry.area
                        },
                        "geometry": gpd.GeoSeries([row.geometry], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                    })
        
        else:
            raise ValueError(f"Unsupported merge_by: {merge_by}")
        
        return {
            "type": "FeatureCollection",
            "features": features
        }

    def _split_parcels(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any],
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Any]:
        """Split parcels by lines or polygons using proper geometry operations."""
        split_by = parameters.get("split_by", "line")  # line, polygon
        split_geometry = parameters.get("split_geometry")  # GeoJSON geometry
        
        if not split_geometry:
            raise ValueError("split_geometry is required for split operation")
        
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        # Convert split geometry to shapely
        split_geom = shape(split_geometry)
        split_gdf = gpd.GeoDataFrame([{"geometry": split_geom}], crs="EPSG:4326")
        split_gdf = split_gdf.to_crs(metric_crs)
        split_geom_metric = split_gdf.geometry.iloc[0]
        
        features = []
        total = len(gdf)
        
        for idx, row in gdf.iterrows():
            if progress_callback:
                progress_callback(idx + 1, total)
            
            geom = row.geometry
            
            # Ensure geometry is valid
            geom = self._repair_geometry(geom)
            
            try:
                if split_by == "line":
                    # Ensure split geometry is a LineString
                    if hasattr(split_geom_metric, 'boundary'):
                        split_line = split_geom_metric.boundary
                    else:
                        split_line = split_geom_metric
                    
                    # Split the geometry
                    split_result = split(geom, split_line)
                    parts = list(split_result.geoms) if hasattr(split_result, 'geoms') else [split_result]
                
                elif split_by == "polygon":
                    # Split by polygon boundary
                    boundary = split_geom_metric.boundary
                    split_result = split(geom, boundary)
                    parts = list(split_result.geoms) if hasattr(split_result, 'geoms') else [split_result]
                
                else:
                    raise ValueError(f"Unsupported split_by: {split_by}")
                
                # Add valid parts
                for i, part in enumerate(parts):
                    if not part.is_empty and part.area > 0:
                        # Determine which side of the split line
                        part_centroid = part.centroid
                        split_centroid = split_geom_metric.centroid
                        
                        side = "inside" if part.distance(split_geom_metric) < 0.1 else "outside"
                        
                        features.append({
                            "type": "Feature",
                            "properties": {
                                **row.drop("geometry").to_dict(),
                                "split_part": i,
                                "parent_id": str(idx),
                                "area_m2": part.area,
                                "split_side": side
                            },
                            "geometry": gpd.GeoSeries([part], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                        })
            except Exception as e:
                logger.warning(f"Split failed for parcel {idx}: {e}, using original geometry")
                features.append({
                    "type": "Feature",
                    "properties": {
                        **row.drop("geometry").to_dict(),
                        "split_error": str(e)
                    },
                    "geometry": gpd.GeoSeries([geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
        
        return {
            "type": "FeatureCollection",
            "features": features
        }
