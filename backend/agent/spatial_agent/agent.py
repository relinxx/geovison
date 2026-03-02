"""Spatial Agent - Generates spatial data and geometries."""

import logging
import time
from typing import Any, Dict, List, Optional

import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, MultiPoint
from shapely.ops import unary_union, voronoi_diagram

logger = logging.getLogger(__name__)


class SpatialAgent:
    """Agent responsible for spatial data generation and manipulation."""
    
    def __init__(self):
        """Initialize the spatial agent."""
        logger.info("SpatialAgent initialized")
        logger.debug("SpatialAgent instance ready for generation requests")
    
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

        started_at = time.perf_counter()
        logger.info("Generating spatial data: %s for %d parcels", generation_type, len(parcels))
        logger.debug(
            "Generation request received | generation_type=%s | parcel_count=%d | parameters=%s",
            generation_type,
            len(parcels),
            parameters,
        )
        
        try:
            if generation_type == "parcel_subdivision":
                logger.debug("Dispatching generation workflow | workflow=parcel_subdivision")
                result = self._subdivide_parcels(parcels, parameters)
            elif generation_type == "buffer_zones":
                logger.debug("Dispatching generation workflow | workflow=buffer_zones")
                result = self._create_buffer_zones(parcels, parameters)
            elif generation_type == "voronoi":
                logger.debug("Dispatching generation workflow | workflow=voronoi")
                result = self._generate_voronoi(parcels, parameters)
            elif generation_type == "grid":
                logger.debug("Dispatching generation workflow | workflow=grid")
                result = self._generate_grid(parcels, parameters)
            else:
                raise ValueError(f"Unknown generation type: {generation_type}")

            logger.info("Successfully generated %d features", len(result.get("features", [])))
            logger.debug(
                "Generation workflow completed | generation_type=%s | feature_count=%d | elapsed_seconds=%.4f",
                generation_type,
                len(result.get("features", [])),
                time.perf_counter() - started_at,
            )
            return result
            
        except Exception as e:
            logger.error("Error in spatial generation: %s", e, exc_info=True)
            raise
    
    def _subdivide_parcels(
        self,
        parcels: List[Dict[str, Any]],
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Subdivide parcels into smaller units."""
        started_at = time.perf_counter()
        target_area = parameters.get("target_area", 1000.0)  # m²
        min_area = parameters.get("min_area", 100.0)  # m²
        logger.debug(
            "Parcel subdivision started | parcel_count=%d | target_area=%.3f | min_area=%.3f",
            len(parcels),
            target_area,
            min_area,
        )
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        logger.debug("Subdivision GeoDataFrame created | rows=%d | columns=%s", len(gdf), tuple(gdf.columns))
        
        # Reproject to metric CRS for area calculations
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        logger.debug("Subdivision geometries reprojected | target_crs=%s", metric_crs)
        
        subdivided_features = []
        reused_count = 0
        subdivided_parent_count = 0
        candidate_cells = 0
        accepted_cells = 0
        
        for idx, row in gdf.iterrows():
            geom = row.geometry
            area_m2 = geom.area
            logger.debug(
                "Subdivision parcel processing | index=%s | area_m2=%.3f | threshold_target_area=%.3f",
                idx,
                area_m2,
                target_area,
            )
            
            if area_m2 < target_area:
                # Parcel is already small enough, keep as is
                logger.debug(
                    "Subdivision parcel retained | index=%s | reason=area_below_target | area_m2=%.3f",
                    idx,
                    area_m2,
                )
                subdivided_features.append({
                    "type": "Feature",
                    "properties": row.drop("geometry").to_dict(),
                    "geometry": gpd.GeoSeries([geom], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
                })
                reused_count += 1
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
                subdivided_parent_count += 1
                logger.debug(
                    "Subdivision grid prepared | index=%s | bounds=%s | rows=%d | cols=%d | cell_size=(%.3f, %.3f)",
                    idx,
                    bounds,
                    n_rows,
                    n_cols,
                    cell_width,
                    cell_height,
                )
                
                sub_count = 0
                for i in range(n_rows):
                    for j in range(n_cols):
                        candidate_cells += 1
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
                            accepted_cells += 1
                logger.debug(
                    "Subdivision parcel completed | index=%s | generated_subfeatures=%d",
                    idx,
                    sub_count,
                )
        
        logger.debug(
            "Parcel subdivision completed | output_features=%d | reused_parcels=%d | subdivided_parcels=%d | candidate_cells=%d | accepted_cells=%d | elapsed_seconds=%.4f",
            len(subdivided_features),
            reused_count,
            subdivided_parent_count,
            candidate_cells,
            accepted_cells,
            time.perf_counter() - started_at,
        )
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
        started_at = time.perf_counter()
        distance = parameters.get("distance", 50.0)  # meters
        units = parameters.get("units", "meters")
        logger.debug(
            "Buffer generation started | parcel_count=%d | distance=%.3f | units=%s",
            len(parcels),
            distance,
            units,
        )
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        logger.debug("Buffer GeoDataFrame created | rows=%d", len(gdf))
        
        # Reproject to metric CRS for buffering
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        logger.debug("Buffer geometries reprojected | target_crs=%s", metric_crs)
        
        # Create buffers
        buffered = gdf.copy()
        buffered.geometry = gdf.geometry.buffer(distance)
        logger.debug("Buffer geometry computation complete")
        
        # Convert back to 4326 and create features
        buffered = buffered.to_crs("EPSG:4326")
        logger.debug("Buffer geometries transformed back to EPSG:4326")
        
        features = []
        for idx, row in buffered.iterrows():
            logger.debug(
                "Buffer feature prepared | index=%s | geometry_type=%s",
                idx,
                row.geometry.geom_type if row.geometry is not None else "None",
            )
            features.append({
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "buffer_distance": distance,
                    "buffer_units": units
                },
                "geometry": row.geometry.__geo_interface__
            })
        
        logger.debug(
            "Buffer generation completed | output_features=%d | elapsed_seconds=%.4f",
            len(features),
            time.perf_counter() - started_at,
        )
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
        started_at = time.perf_counter()
        logger.debug(
            "Voronoi generation started | parcel_count=%d | parameters=%s",
            len(parcels),
            parameters,
        )
        # Convert to GeoDataFrame and get centroids
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        if gdf.empty:
            logger.debug("Voronoi generation exited early | reason=empty_input")
            return {"type": "FeatureCollection", "features": []}

        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        logger.debug("Voronoi geometries reprojected | parcel_count=%d | target_crs=%s", len(gdf), metric_crs)

        centroids = gdf.geometry.centroid
        indexed_points = [
            (idx, point)
            for idx, point in centroids.items()
            if point is not None and not point.is_empty
        ]
        logger.debug(
            "Voronoi centroid extraction complete | centroid_count=%d",
            len(indexed_points),
        )
        if not indexed_points:
            logger.debug("Voronoi generation exited early | reason=no_valid_centroids")
            return {"type": "FeatureCollection", "features": []}

        # Clip Voronoi cells to the parcel extent to keep output bounded.
        extent = unary_union(gdf.geometry)
        clip_geom = extent.envelope if extent and not extent.is_empty else MultiPoint(
            [point for _, point in indexed_points]
        ).envelope
        logger.debug(
            "Voronoi clipping geometry prepared | clip_type=%s | clip_bounds=%s",
            clip_geom.geom_type if clip_geom is not None else "None",
            clip_geom.bounds if clip_geom is not None else None,
        )

        voronoi_cells_by_index: Dict[Any, Any] = {}
        boundary_fallbacks = 0
        parcel_fallbacks = 0
        if len(indexed_points) == 1:
            # With one point, use the parcel geometry as the single region.
            only_index = indexed_points[0][0]
            voronoi_cells_by_index[only_index] = gdf.loc[only_index].geometry
            logger.debug("Voronoi single-point shortcut used | parcel_index=%s", only_index)
        else:
            points_geom = MultiPoint([point for _, point in indexed_points])
            voronoi_geom = voronoi_diagram(points_geom, envelope=clip_geom, edges=False)
            cells = [
                cell.intersection(clip_geom)
                for cell in getattr(voronoi_geom, "geoms", [])
                if cell is not None and not cell.is_empty
            ]
            logger.debug(
                "Voronoi cells computed | seed_points=%d | clipped_cells=%d",
                len(indexed_points),
                len(cells),
            )

            for idx, point in indexed_points:
                matched_cell = None
                used_boundary_fallback = False
                used_parcel_fallback = False
                for cell in cells:
                    if cell.covers(point):
                        matched_cell = cell if matched_cell is None else matched_cell.union(cell)

                if matched_cell is None and cells:
                    # Fallback for numeric edge cases where point lands on shared boundaries.
                    matched_cell = min(cells, key=lambda candidate: candidate.distance(point))
                    boundary_fallbacks += 1
                    used_boundary_fallback = True

                if matched_cell is None or matched_cell.is_empty:
                    matched_cell = gdf.loc[idx].geometry
                    parcel_fallbacks += 1
                    used_parcel_fallback = True

                voronoi_cells_by_index[idx] = matched_cell.intersection(clip_geom)
                logger.debug(
                    "Voronoi cell assigned | parcel_index=%s | used_boundary_fallback=%s | used_parcel_fallback=%s",
                    idx,
                    used_boundary_fallback,
                    used_parcel_fallback,
                )

        features = []
        skipped_cells = 0
        for i, (idx, row) in enumerate(gdf.iterrows()):
            cell_geometry = voronoi_cells_by_index.get(idx, row.geometry)
            if cell_geometry is None or cell_geometry.is_empty:
                skipped_cells += 1
                logger.debug(
                    "Voronoi cell skipped | parcel_index=%s | reason=missing_or_empty_cell",
                    idx,
                )
                continue
            features.append({
                "type": "Feature",
                "properties": {
                    **row.drop("geometry").to_dict(),
                    "voronoi_region": i
                },
                "geometry": gpd.GeoSeries([cell_geometry], crs=metric_crs).to_crs("EPSG:4326").iloc[0].__geo_interface__
            })
            logger.debug("Voronoi feature created | parcel_index=%s | region=%d", idx, i)
        
        logger.debug(
            "Voronoi generation completed | output_features=%d | skipped_cells=%d | boundary_fallbacks=%d | parcel_fallbacks=%d | elapsed_seconds=%.4f",
            len(features),
            skipped_cells,
            boundary_fallbacks,
            parcel_fallbacks,
            time.perf_counter() - started_at,
        )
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
        started_at = time.perf_counter()
        cell_size = parameters.get("cell_size", 100.0)  # meters
        cell_units = parameters.get("cell_units", "meters")
        logger.debug(
            "Grid generation started | parcel_count=%d | cell_size=%.3f | cell_units=%s",
            len(parcels),
            cell_size,
            cell_units,
        )
        
        # Convert to GeoDataFrame
        gdf = gpd.GeoDataFrame.from_features(parcels, crs="EPSG:4326")
        logger.debug("Grid GeoDataFrame created | rows=%d", len(gdf))
        
        # Reproject to metric CRS
        metric_crs = "EPSG:3857"
        gdf = gdf.to_crs(metric_crs)
        logger.debug("Grid geometries reprojected | target_crs=%s", metric_crs)
        
        # Get overall bounds
        bounds = gdf.total_bounds
        minx, miny, maxx, maxy = bounds
        estimated_cols = int(max(0, np.ceil((maxx - minx) / max(cell_size, 1e-9))))
        estimated_rows = int(max(0, np.ceil((maxy - miny) / max(cell_size, 1e-9))))
        logger.debug(
            "Grid bounds prepared | bounds=%s | estimated_rows=%d | estimated_cols=%d",
            bounds,
            estimated_rows,
            estimated_cols,
        )
        
        # Generate grid cells
        features = []
        cell_id = 0
        tested_cells = 0
        
        x = minx
        column_index = 0
        while x < maxx:
            y = miny
            column_hits = 0
            while y < maxy:
                tested_cells += 1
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
                    column_hits += 1
                
                y += cell_size
            logger.debug(
                "Grid column completed | column_index=%d | x=%.3f | cells_intersecting=%d",
                column_index,
                x,
                column_hits,
            )
            column_index += 1
            x += cell_size
        
        logger.debug(
            "Grid generation completed | tested_cells=%d | output_features=%d | elapsed_seconds=%.4f",
            tested_cells,
            len(features),
            time.perf_counter() - started_at,
        )
        return {
            "type": "FeatureCollection",
            "features": features
        }
