from shapely.geometry import shape
from shapely.ops import unary_union

from spatial.synthesis.generator import LayoutGenerator


def _synthetic_plan_fc(n: int = 16, origin=(500000.0, 3600000.0), step: float = 120.0):
    ox, oy = origin
    features = []
    k = int(round(n ** 0.5))
    pid = 0
    for i in range(k):
        for j in range(k):
            x0 = ox + i * step
            y0 = oy + j * step
            x1 = x0 + step * 0.9
            y1 = y0 + step * 0.9
            coords = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": [coords]},
                    "properties": {"id": f"p{pid}", "plan_use": "residential"},
                }
            )
            pid += 1

    return {"type": "FeatureCollection", "features": features}


def test_blocks_area_reasonable_vs_study_area():
    fc = _synthetic_plan_fc(n=36)
    parcels = [shape(f["geometry"]) for f in fc["features"]]
    study_area = unary_union(parcels)

    gen = LayoutGenerator(seed=7)
    layers = gen.generate(fc)
    blocks_fc = layers["blocks"]

    blocks = [shape(f["geometry"]) for f in (blocks_fc.get("features") or [])]
    assert len(blocks) > 0

    blocks_union = unary_union(blocks)

    # Blocks should be within study area (difference should be small).
    assert blocks_union.area <= study_area.area

    # Some area should remain as blocks; avoid degenerate outputs.
    assert blocks_union.area >= study_area.area * 0.20
