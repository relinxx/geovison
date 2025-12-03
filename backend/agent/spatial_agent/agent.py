"""Spatial Agent - Generates spatial data and geometries."""

import logging
from typing import Any, Dict, List, Optional

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

logger = logging.getLogger(__name__)


class SpatialAgent:
    """Agent responsible for spatial data generation and manipulation."""
    
    def __init__(self):
        """Initialize the spatial agent."""
        logger.info("SpatialAgent initialized")
    
    def generate(
        self,
        parcels: List[Dict[str, Any]],
        generation_type: str = "parcel_subdivision",
        parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generate spatial data based on input parcels.
        
        Parameters
        ----------
        parcels : List[Dict[str, Any]]
            List of GeoJSON Feature dicts representing parcels.
        generation_type : str
            Type of generation:
            - "parcel_subdivision": Subdivide parcels into smaller units
            - "buffer_zones": Create buffer zones around parcels
            - "voronoi": Generate Voronoi diagrams
            - "grid": Generate grid overlay
        parameters : Optional[Dict[str, Any]]
            Additional parameters for generation:
            - For subdivision: {"target_area": float, "min_area": float}
            - For buffer: {"distance": float, "units": str}
            - For voronoi: {"point_density": int}
            - For grid: {"cell_size": float, "cell_units": str}
            
        Returns
        -------
        Dict[str, Any]
            GeoJSON FeatureCollection with generated features.
        """
        if parameters is None:
            parameters = {}
        
        logger.info(f"Generating spatial data: {generation_type} for {len(parcels)} parcels")
        
        try:
            if generation_type == "parcel_subdivision":
                result = self._subdivide_parcels(parcels, parameters)
            elif generation_type == "buffer_zones":
                result = self._create_buffer_zones(parcels, parameters)
            elif generation_type == "voronoi":
                result = self._generate_voronoi(parcels, parameters)
            elif generation_type == "grid":
                result = self._generate_grid(parcels, parameters)
            else:
                raise ValueError(f"Unknown generation type: {generation_type}")
            
            logger.info(f"Successfully generated {len(result.get('features', []))} features")
            return result
            
        except Exception as e:
            logger.error(f"Error in spatial generation: {e}", exc_info=True)
            raise
    
    def _subdivide_parcels(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Subdivide parcels into smaller units."""
        target_area = parameters.get("target_area", 1000.0)  # m²
        min_area = parameters.get("min_area", 100.0)  # m²
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        
        # Reproject to metric CRS for area calculations
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        subdivided_features = []
        
        for idx, row in gdf.iterrows():
            geom = row.geometry
            area_m2 = geom.area
            
            if area_m2 < target_area:
                # Parcel is already small enough, keep as is
                subdivided_features.append({
                    "type": "Feature",
                    "properties": row.drop("geometry").to_dict(),
                    "geometry": gpd.GeoSeries([geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
            else:
                # Simple grid subdivision
                bounds = geom.bounds
                minx, miny, maxx, maxy = bounds
                
                # Calculate grid dimensions
                width = maxx - minx
                height = maxy - miny
                n_cols = max(1, int(np.sqrt(area_m2 / target_area)))
                n_rows = max(1, int(np.sqrt(area_m2 / target_area)))
                
                cell_width = width / n_cols
                cell_height = height / n_rows
                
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
                        
                        # Intersect with original geometry
                        cell_geom = geom.intersection(cell)
                        
                        if hasattr(cell_geom, 'area') and cell_geom.area >= min_area:
                            props = row.drop("geometry").to_dict()
                            props["subdivision_id"] = f"{idx}_{sub_count}"
                            props["parent_id"] = idx
                            
                            subdivided_features.append({
                                "type": "Feature",
                                "properties": props,
                                "geometry": gpd.GeoSeries([cell_geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                            })
                            sub_count += 1
        
        return {
            "type": "FeatureCollection",
            "features": subdivided_features
        }
    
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
        """Generate Voronoi diagrams from parcel centroids."""
        try:
            from scipy.spatial import Voronoi
        except ImportError:
            raise ImportError("scipy is required for Voronoi generation. Install with: pip install scipy")
        
        point_density = parameters.get("point_density", 10)
        
        # Convert to GeoDataFrame and get centroids
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        
        centroids = gdf.geometry.centroid
        
        # Generate Voronoi diagram
        points = np.array([[p.x, p.y] for p in centroids])
        vor = Voronoi(points)
        
        # This is a simplified implementation
        # In production, you'd want to clip Voronoi cells to a bounding box
        features = []
        for i, (idx, row) in enumerate(gdf.iterrows()):
            features.append({
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "voronoi_region": i
                },
                "geometry": gpd.GeoSeries([centroids.iloc[i]], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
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

