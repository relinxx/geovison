from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np
from scipy.spatial import Voronoi
from shapely.geometry import LineString, MultiLineString, Point, Polygon, shape
from shapely.ops import split, unary_union


@dataclass
class LayoutInput:
    parcels_fc: Dict[str, Any]


def _fc(features: List[Dict[str, Any]], layer: str) -> Dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": features,
        "properties": {"layer": layer},
    }


def _line_feature(coords: List[Tuple[float, float]], props: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coords},
        "properties": props,
    }


def _poly_feature(poly: Polygon, props: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "type": "Feature",
        "geometry": poly.__geo_interface__,
        "properties": props,
    }


class LayoutGenerator:
    """Deterministic rule-based physical layout generator (v1).

    This v1 focuses on producing GIS-compatible layers that are:
    - deterministic (seeded)
    - fast
    - explainable

    It does not attempt full urban morphology realism yet.
    """

    def __init__(self, seed: int) -> None:
        self.seed = int(seed)
        self.rng = np.random.default_rng(self.seed)

    def generate(
        self,
        plan_fc: Dict[str, Any],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> Dict[str, Any]:
        print(f"Starting synthesis in {__file__}")
        if progress_callback:
            progress_callback("input", 1)
        # Input is plan FeatureCollection of parcels with properties including plan_use
        features = plan_fc.get("features") or []
        print("Synthesis input feature count:", len(features))

        parcels: List[Tuple[str, str, Polygon]] = []
        for f in features:
            geom = f.get("geometry")
            if not geom:
                continue
            props = f.get("properties") or {}
            pid = str(props.get("id") or props.get("parcel_id") or props.get("apn") or "")
            use = str(props.get("plan_use") or "")
            try:
                poly = shape(geom)
                if not isinstance(poly, Polygon):
                    # best effort: attempt polygonize via buffering 0
                    poly = poly.buffer(0)
                if poly.is_empty:
                    continue
                parcels.append((pid, use, poly))
            except Exception:
                continue

        if progress_callback:
            progress_callback("input", 3)
        print("Synthesis parsed parcel count:", len(parcels))

        if not parcels:
            empty = _fc([], "empty")
            return {
                "roads": empty,
                "blocks": empty,
                "plots": empty,
                "buildings": empty,
                "green": empty,
                "networks": empty,
                "density": empty,
            }

        def _round_xy(x: float, y: float, ndigits: int = 3) -> Tuple[float, float]:
            return (round(float(x), ndigits), round(float(y), ndigits))

        def _chaikin(coords: List[Tuple[float, float]], iterations: int = 2) -> List[Tuple[float, float]]:
            if len(coords) < 3:
                return coords
            out = coords
            for _ in range(max(0, int(iterations))):
                nxt: List[Tuple[float, float]] = [out[0]]
                for i in range(len(out) - 1):
                    (x0, y0) = out[i]
                    (x1, y1) = out[i + 1]
                    q = (0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1)
                    r = (0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1)
                    nxt.extend([q, r])
                nxt.append(out[-1])
                out = nxt
            return out

        def _kmeans(points: np.ndarray, k: int, rng: np.random.Generator, iters: int = 20) -> np.ndarray:
            """Deterministic k-means with seeded kmeans++ init."""
            n = int(points.shape[0])
            if k <= 0 or n == 0:
                return points
            if k >= n:
                return points.copy()

            centers = np.empty((k, 2), dtype=float)
            # first center
            idx0 = int(rng.integers(0, n))
            centers[0] = points[idx0]

            # kmeans++ remaining
            d2 = np.full((n,), np.inf, dtype=float)
            for ci in range(1, k):
                d2 = np.minimum(d2, np.sum((points - centers[ci - 1]) ** 2, axis=1))
                if float(d2.sum()) <= 0:
                    centers[ci] = points[int(rng.integers(0, n))]
                    continue
                probs = d2 / d2.sum()
                idx = int(rng.choice(n, p=probs))
                centers[ci] = points[idx]

            # Lloyd iterations
            for _ in range(max(1, int(iters))):
                # assign
                dist = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
                labels = dist.argmin(axis=1)
                # update
                new_centers = centers.copy()
                for ci in range(k):
                    mask = labels == ci
                    if not np.any(mask):
                        continue
                    new_centers[ci] = points[mask].mean(axis=0)
                if np.allclose(new_centers, centers):
                    centers = new_centers
                    break
                centers = new_centers
            return centers

        def _pca_axis(poly: Polygon) -> Tuple[float, float]:
            """Return a deterministic primary axis unit vector (ux, uy) for a polygon."""
            try:
                coords = list(poly.exterior.coords)
                if len(coords) < 3:
                    return (1.0, 0.0)
                pts = np.array([(float(x), float(y)) for x, y in coords], dtype=float)
                pts = pts - pts.mean(axis=0)
                cov = np.cov(pts.T)
                vals, vecs = np.linalg.eigh(cov)
                v = vecs[:, int(np.argmax(vals))]
                ux, uy = float(v[0]), float(v[1])
                norm = math.hypot(ux, uy)
                if norm <= 0:
                    return (1.0, 0.0)
                ux, uy = ux / norm, uy / norm
                # Canonicalize sign for determinism
                if ux < 0 or (abs(ux) < 1e-9 and uy < 0):
                    ux, uy = -ux, -uy
                return (ux, uy)
            except Exception:
                return (1.0, 0.0)

        def _split_block_into_plots(block: Polygon, min_lot_area: float, target_lot_area: float) -> List[Polygon]:
            """Deterministic strip subdivision based on PCA axis.

            This is a v1 heuristic: split block with parallel cut lines perpendicular
            to the primary axis at a spacing derived from target lot area.
            """
            if block.is_empty or float(block.area) <= 0:
                return []

            if float(block.area) <= target_lot_area * 1.25:
                return [block]

            ux, uy = _pca_axis(block)
            # perpendicular direction
            vx, vy = -uy, ux
            minx, miny, maxx, maxy = block.bounds
            diag = math.hypot(maxx - minx, maxy - miny)
            if diag <= 0:
                return [block]

            spacing = max(12.0, min(60.0, math.sqrt(max(target_lot_area, 1.0))))

            # Project bbox corners onto v to get min/max along split direction
            corners = [(minx, miny), (minx, maxy), (maxx, miny), (maxx, maxy)]
            proj = [c[0] * vx + c[1] * vy for c in corners]
            smin, smax = float(min(proj)), float(max(proj))
            if smax - smin <= spacing:
                return [block]

            # Build cut lines at deterministic positions
            cuts: List[LineString] = []
            t = smin + spacing
            while t < smax - spacing * 0.25:
                # A point on the cut line is any point with dot((x,y), v)=t.
                # Use block centroid projected then shift.
                cx, cy = float(block.centroid.x), float(block.centroid.y)
                cur = cx * vx + cy * vy
                dx = (t - cur) * vx
                dy = (t - cur) * vy
                px, py = cx + dx, cy + dy
                # long line along u through (px,py)
                p0 = (px - ux * diag * 2.0, py - uy * diag * 2.0)
                p1 = (px + ux * diag * 2.0, py + uy * diag * 2.0)
                cuts.append(LineString([p0, p1]))
                t += spacing

            geom = block
            for ln in cuts:
                try:
                    res = split(geom, ln)
                    if res.geom_type == "GeometryCollection":
                        parts = [g for g in res.geoms if isinstance(g, Polygon) and not g.is_empty]
                    elif res.geom_type == "MultiPolygon":
                        parts = [g for g in res.geoms if isinstance(g, Polygon) and not g.is_empty]
                    else:
                        parts = [res] if isinstance(res, Polygon) else []

                    # keep split if it increased polygon count
                    if len(parts) >= 2:
                        # for iterative splitting, keep union of parts as MultiPolygon
                        geom = unary_union(parts)
                except Exception:
                    continue

            out: List[Polygon] = []
            if geom.geom_type == "Polygon":
                out = [geom]
            elif geom.geom_type == "MultiPolygon":
                out = [p for p in geom.geoms if isinstance(p, Polygon)]

            # Filter and stable sort
            out2 = [p for p in out if float(p.area) >= float(min_lot_area) and not p.is_empty]
            out2.sort(key=lambda p: (
                -round(float(p.area), 3),
                round(float(p.centroid.x), 3),
                round(float(p.centroid.y), 3),
            ))
            return out2

        if progress_callback:
            progress_callback("roads", 5)

        print("=== NEW SYNTHESIS PIPELINE ACTIVE ===", __file__, "roads")

        # --- Roads (v1 planner-grade): centroid clustering + MST arterials + Voronoi locals
        study_area_raw = unary_union([poly for _, __, poly in parcels])
        study_area = study_area_raw
        # If parcels are slightly disjoint (small gaps), arterial clipping can fragment the MST.
        # Apply a small deterministic morphological closing to reduce fragmentation.
        try:
            if getattr(study_area, "geom_type", "") in ("MultiPolygon", "GeometryCollection"):
                # Scale closure distance from parcel scale (sqrt of mean parcel area).
                mean_area = float(np.mean([float(p.area) for _, __, p in parcels if getattr(p, "area", 0) > 0]) or 0.0)
                close_dist = max(2.0, min(25.0, math.sqrt(mean_area) * 0.08))
                study_area = study_area.buffer(close_dist, join_style=2).buffer(-close_dist, join_style=2)
        except Exception:
            pass
        if study_area.is_empty:
            roads_fc = _fc([], "roads")
        else:
            centroids = np.array([(float(p.centroid.x), float(p.centroid.y)) for _, __, p in parcels], dtype=float)
            n = int(centroids.shape[0])

            # Choose k deterministically (can be overridden later by params)
            k = max(3, int(round(math.sqrt(n) / 2.0)))
            k = min(k, n)
            arterial_nodes = _kmeans(centroids, k=k, rng=self.rng, iters=20)

            road_lines: List[Tuple[str, float, LineString]] = []

            # Build MST over arterial nodes
            G = nx.Graph()
            for i in range(k):
                G.add_node(i)
            for i in range(k):
                xi, yi = arterial_nodes[i]
                for j in range(i + 1, k):
                    xj, yj = arterial_nodes[j]
                    w = float((xi - xj) ** 2 + (yi - yj) ** 2)
                    G.add_edge(i, j, weight=w)
            T = nx.minimum_spanning_tree(G, weight="weight")
            for (i, j) in sorted(T.edges()):
                a = arterial_nodes[int(i)]
                b = arterial_nodes[int(j)]
                ls = LineString([tuple(a), tuple(b)])
                ls = ls.intersection(study_area)
                if ls.is_empty:
                    continue
                if ls.geom_type == "LineString":
                    road_lines.append(("arterial", 20.0, ls))
                elif ls.geom_type == "MultiLineString":
                    for part in ls.geoms:
                        if part.length > 0:
                            road_lines.append(("arterial", 20.0, part))

            if progress_callback:
                progress_callback("roads", 10)

            # Voronoi local/collector candidates from a deterministic subsample
            # Keep a bounded number of points for runtime stability
            max_pts = min(n, 400)
            if n > max_pts:
                idx = self.rng.choice(n, size=max_pts, replace=False)
                pts = centroids[idx]
            else:
                pts = centroids

            # Ensure unique points (Voronoi requirement)
            pts_unique = np.unique(np.round(pts, 6), axis=0)
            if int(pts_unique.shape[0]) >= 4:
                try:
                    vor = Voronoi(pts_unique)
                    # Build finite ridge segments
                    for (v0, v1) in vor.ridge_vertices:
                        if v0 < 0 or v1 < 0:
                            continue
                        p0 = vor.vertices[v0]
                        p1 = vor.vertices[v1]
                        ls = LineString([tuple(p0), tuple(p1)])
                        if ls.length <= 0:
                            continue
                        # clip
                        clipped = ls.intersection(study_area)
                        if clipped.is_empty:
                            continue
                        if clipped.geom_type == "LineString":
                            road_lines.append(("local", 8.0, clipped))
                        elif clipped.geom_type == "MultiLineString":
                            for part in clipped.geoms:
                                if part.length > 0:
                                    road_lines.append(("local", 8.0, part))
                except Exception:
                    pass

            # Prune tiny segments + smooth
            pruned: List[Tuple[str, float, LineString]] = []
            for cls, width, ls in road_lines:
                L = float(ls.length)
                if cls == "arterial" and L < 50:
                    continue
                if cls == "local" and L < 25:
                    continue
                coords = [(_round_xy(c[0], c[1])) for c in ls.coords]
                coords = _chaikin(coords, iterations=2)
                coords = [(_round_xy(c[0], c[1])) for c in coords]
                if len(coords) < 2:
                    continue
                pruned.append((cls, width, LineString(coords)))

            # Deduplicate by WKT-ish key and sort for stable output
            seen = set()
            stable: List[Tuple[str, float, LineString]] = []
            for cls, width, ls in pruned:
                key = (cls, width, tuple((_round_xy(x, y)) for x, y in ls.coords))
                if key in seen:
                    continue
                seen.add(key)
                stable.append((cls, width, ls))

            stable.sort(key=lambda t: (t[0], t[1], len(t[2].coords), tuple(t[2].coords)))

            road_features: List[Dict[str, Any]] = []
            for cls, width, ls in stable:
                coords = [(_round_xy(c[0], c[1])) for c in ls.coords]
                road_features.append(_line_feature(coords, {"class": cls, "width_m": float(width)}))

            roads_fc = _fc(road_features, "roads")

        if progress_callback:
            progress_callback("roads", 15)

        print("=== NEW SYNTHESIS PIPELINE ACTIVE ===", __file__, "blocks")

        # --- Blocks (v1 planner-grade): raw study area minus buffered roads
        min_block_area_m2 = 2_000.0
        try:
            road_buffers = []
            for feat in (roads_fc.get("features") or []):
                geom = feat.get("geometry")
                if not geom:
                    continue
                props = feat.get("properties") or {}
                width_m = float(props.get("width_m") or 8.0)
                try:
                    ls = shape(geom)
                    if ls.is_empty:
                        continue
                    # Use half-width buffer as corridor. Flat caps for cleaner polygonization.
                    road_buffers.append(ls.buffer(max(0.5, width_m / 2.0), cap_style=2, join_style=2))
                except Exception:
                    continue

            roads_union = unary_union(road_buffers) if road_buffers else None
            blocks_geom = study_area_raw
            if roads_union is not None and not getattr(roads_union, "is_empty", True):
                blocks_geom = study_area_raw.difference(roads_union)

            block_polys: List[Polygon] = []
            if blocks_geom.geom_type == "Polygon":
                block_polys = [blocks_geom]
            elif blocks_geom.geom_type == "MultiPolygon":
                block_polys = [p for p in blocks_geom.geoms if isinstance(p, Polygon)]
            else:
                block_polys = []

            # Filter + stable sort
            filtered: List[Polygon] = []
            for p in block_polys:
                try:
                    if float(p.area) >= float(min_block_area_m2) and not p.is_empty:
                        filtered.append(p)
                except Exception:
                    continue

            filtered.sort(key=lambda p: (
                -round(float(p.area), 3),
                round(float(p.centroid.x), 3),
                round(float(p.centroid.y), 3),
            ))

            block_features: List[Dict[str, Any]] = []
            for i, p in enumerate(filtered):
                block_features.append(
                    _poly_feature(
                        p,
                        {
                            "block_id": f"block_{i}",
                            "area_m2": float(p.area),
                            "type": "block",
                        },
                    )
                )

            blocks_fc = _fc(block_features, "blocks")
        except Exception:
            blocks_fc = _fc([], "blocks")

        if progress_callback:
            progress_callback("blocks", 30)

        print("=== NEW SYNTHESIS PIPELINE ACTIVE ===", __file__, "plots")

        # Defaults for density and built form
        far_defaults = {
            "residential": 1.2,
            "commercial": 2.5,
            "mixed": 2.0,
            "industrial": 1.0,
            "green": 0.1,
            "unknown": 1.0,
        }
        height_defaults = {
            "residential": 12,
            "commercial": 24,
            "mixed": 18,
            "industrial": 15,
            "green": 3,
            "unknown": 12,
        }
        coverage_defaults = {
            "residential": 0.35,
            "commercial": 0.55,
            "mixed": 0.45,
            "industrial": 0.40,
            "green": 0.05,
            "unknown": 0.35,
        }

        # --- Plots (v1 planner-grade): subdivide blocks into plots
        min_lot_area_m2 = 150.0
        target_lot_area_m2 = 350.0
        plot_polys: List[Tuple[str, Polygon]] = []
        try:
            for bf in (blocks_fc.get("features") or []):
                try:
                    bgeom = shape(bf.get("geometry"))
                    if not isinstance(bgeom, Polygon) or bgeom.is_empty:
                        continue
                    plots = _split_block_into_plots(bgeom, min_lot_area=min_lot_area_m2, target_lot_area=target_lot_area_m2)
                    bid = str((bf.get("properties") or {}).get("block_id") or "block")
                    for i, p in enumerate(plots):
                        plot_polys.append((f"{bid}_plot_{i}", p))
                except Exception:
                    continue
        except Exception:
            plot_polys = []

        # Stable sort
        plot_polys.sort(key=lambda t: (
            round(float(t[1].centroid.x), 3),
            round(float(t[1].centroid.y), 3),
            t[0],
        ))

        plot_features: List[Dict[str, Any]] = []
        for plot_id, poly in plot_polys:
            plot_features.append(_poly_feature(poly, {"plot_id": plot_id, "type": "plot"}))
        plots_fc = _fc(plot_features, "plots")

        if progress_callback:
            progress_callback("plots", 55)

        print("=== NEW SYNTHESIS PIPELINE ACTIVE ===", __file__, "buildings")

        # --- Buildings (v1 planner-grade): setbacks in meters, FAR/height from nearest parcel use
        # Build a deterministic spatial index by centroid distance (no rtree dependency)
        parcel_centroids = [(pid, (use or "unknown").lower(), float(poly.centroid.x), float(poly.centroid.y)) for pid, use, poly in parcels]

        def _nearest_land_use(x: float, y: float) -> str:
            best = "unknown"
            best_d2 = float("inf")
            for _, lu, cx, cy in parcel_centroids:
                d2 = (cx - x) ** 2 + (cy - y) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best = lu
            return best

        def _setback_m(lu: str) -> float:
            if lu in ("commercial", "mixed"):
                return 3.0
            if lu == "industrial":
                return 4.0
            return 3.0

        building_features: List[Dict[str, Any]] = []
        for plot_id, plot_poly in plot_polys:
            c = plot_poly.centroid
            lu = _nearest_land_use(float(c.x), float(c.y))
            setback = float(_setback_m(lu))
            footprint = plot_poly.buffer(-setback)
            if footprint.is_empty:
                continue

            far = float(far_defaults.get(lu, 1.0))
            height_m = int(height_defaults.get(lu, 12))
            coverage_ratio = float(coverage_defaults.get(lu, 0.35))

            def _emit(p: Polygon) -> None:
                building_features.append(
                    _poly_feature(
                        p,
                        {
                            "plot_id": plot_id,
                            "land_use": lu,
                            "height_m": height_m,
                            "far": far,
                            "coverage_ratio": coverage_ratio,
                            "type": "building",
                        },
                    )
                )

            if footprint.geom_type == "Polygon":
                _emit(footprint)
            elif footprint.geom_type == "MultiPolygon":
                for part in footprint.geoms:
                    if isinstance(part, Polygon) and not part.is_empty:
                        _emit(part)

        buildings_fc = _fc(building_features, "buildings")

        if progress_callback:
            progress_callback("buildings", 75)

        # --- Density (v1 planner-grade): choropleth polygons per plot
        density_features: List[Dict[str, Any]] = []
        for plot_id, plot_poly in plot_polys:
            c = plot_poly.centroid
            lu = _nearest_land_use(float(c.x), float(c.y))
            far = float(far_defaults.get(lu, 1.0))
            height_m = int(height_defaults.get(lu, 12))
            coverage_ratio = float(coverage_defaults.get(lu, 0.35))
            intensity = float(far * coverage_ratio)
            density_features.append(
                _poly_feature(
                    plot_poly,
                    {
                        "plot_id": plot_id,
                        "land_use": lu,
                        "far": far,
                        "height_m": height_m,
                        "coverage_ratio": coverage_ratio,
                        "intensity": intensity,
                        "type": "density",
                    },
                )
            )

        density_fc = _fc(density_features, "density")

        if progress_callback:
            progress_callback("density", 45)

        # --- Green (v1 planner-grade): seed green parcels + deterministic pocket parks
        green_polys = [poly for _, use, poly in parcels if (use or "").lower() == "green"]
        green_features: List[Dict[str, Any]] = []

        study_area_for_green = study_area_raw
        target_green_fraction = 0.10
        try:
            green_area = float(unary_union(green_polys).area) if green_polys else 0.0
            total_area = float(study_area_for_green.area) if not study_area_for_green.is_empty else 0.0
            frac = (green_area / total_area) if total_area > 0 else 0.0

            if frac < target_green_fraction:
                # Add pocket parks from largest blocks deterministically
                need_area = total_area * target_green_fraction - green_area
                added = 0.0
                blocks_sorted = []
                for bf in (blocks_fc.get("features") or []):
                    try:
                        bgeom = shape(bf.get("geometry"))
                        if isinstance(bgeom, Polygon) and not bgeom.is_empty:
                            blocks_sorted.append(bgeom)
                    except Exception:
                        continue
                blocks_sorted.sort(key=lambda p: (-round(float(p.area), 3), round(float(p.centroid.x), 3), round(float(p.centroid.y), 3)))
                for b in blocks_sorted:
                    if added >= need_area:
                        break
                    # park as central inset polygon
                    park = b.buffer(-10.0)
                    if park.is_empty:
                        continue
                    if park.geom_type == "Polygon":
                        green_polys.append(park)
                        added += float(park.area)
                    elif park.geom_type == "MultiPolygon":
                        # take largest part
                        parts = [p for p in park.geoms if isinstance(p, Polygon) and not p.is_empty]
                        if not parts:
                            continue
                        parts.sort(key=lambda p: -float(p.area))
                        green_polys.append(parts[0])
                        added += float(parts[0].area)
        except Exception:
            pass

        if green_polys:
            merged = unary_union(green_polys)
            if merged.geom_type == "Polygon":
                green_features.append(_poly_feature(merged, {"type": "green_space"}))
            elif merged.geom_type == "MultiPolygon":
                for i, gp in enumerate(merged.geoms):
                    green_features.append(_poly_feature(gp, {"type": "green_space", "part": i}))

        green_fc = _fc(green_features, "green")

        if progress_callback:
            progress_callback("green", 85)

        # --- Networks (v1 planner-grade): arterials as transit + block centroid connectors
        network_features: List[Dict[str, Any]] = []

        # Transit corridors along arterials
        for rf in (roads_fc.get("features") or []):
            props = rf.get("properties") or {}
            if props.get("class") != "arterial":
                continue
            geom = rf.get("geometry") or {}
            if geom.get("type") == "LineString":
                coords = geom.get("coordinates") or []
                if len(coords) >= 2:
                    network_features.append(_line_feature([(float(x), float(y)) for x, y in coords], {"type": "transit", "mode": "bus"}))

        # Pedestrian connectors between nearby block centroids (deterministic order)
        block_centroids: List[Tuple[str, float, float]] = []
        for bf in (blocks_fc.get("features") or []):
            try:
                bid = str((bf.get("properties") or {}).get("block_id") or "block")
                bgeom = shape(bf.get("geometry"))
                if not isinstance(bgeom, Polygon) or bgeom.is_empty:
                    continue
                c = bgeom.centroid
                block_centroids.append((bid, float(c.x), float(c.y)))
            except Exception:
                continue
        block_centroids.sort(key=lambda t: (t[1], t[2], t[0]))
        for i in range(len(block_centroids) - 1):
            a = block_centroids[i]
            b = block_centroids[i + 1]
            network_features.append(
                _line_feature(
                    [(a[1], a[2]), (b[1], b[2])],
                    {"type": "pedestrian_link", "from": a[0], "to": b[0]},
                )
            )

        networks_fc = _fc(network_features, "networks")

        if progress_callback:
            progress_callback("networks", 100)

        return {
            "roads": roads_fc,
            "blocks": blocks_fc,
            "plots": plots_fc,
            "buildings": buildings_fc,
            "green": green_fc,
            "networks": networks_fc,
            "density": density_fc,
        }
