import os
from pathlib import Path

from spatial.synthesis.cache import LayoutCache
from spatial.synthesis.engine import SpatialSynthesisEngine


def _synthetic_plan_fc(n: int = 9, origin=(-117.0, 32.8), step: float = 0.001):
    # Lon/lat parcels so engine exercises EPSG:4326 -> UTM reprojection.
    ox, oy = origin
    features = []
    k = int(round(n ** 0.5))
    pid = 0
    for i in range(k):
        for j in range(k):
            x0 = ox + i * step
            y0 = oy + j * step
            x1 = x0 + step * 0.8
            y1 = y0 + step * 0.8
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


class _FakeJobStore:
    def __init__(self, plan_fc):
        self._plan_fc = plan_fc

    def get_plan_geojson(self, job_id: str, plan_id: str):
        return self._plan_fc


def test_layout_is_bytewise_deterministic(tmp_path, monkeypatch):
    from spatial import synthesis

    # Ensure deterministic global seed.
    monkeypatch.setenv("GEOVISION_LAYOUT_GLOBAL_SEED", "123")

    plan_fc = _synthetic_plan_fc(n=16)

    # Monkeypatch engine dependency on job store.
    monkeypatch.setattr("spatial.synthesis.engine.get_job_store", lambda: _FakeJobStore(plan_fc))

    cache = LayoutCache(Path(tmp_path))
    engine = SpatialSynthesisEngine(cache=cache)

    job_id = "job_x"
    plan_id = "plan_0"

    layout1 = engine.generate_layout(job_id=job_id, plan_id=plan_id, layout_job_id="lj1", params={})
    cache.store(job_id, plan_id, layout1)

    out_dir = Path(tmp_path) / job_id / "layouts" / plan_id
    b1 = (out_dir / "roads.geojson").read_bytes()

    # Second run same inputs => identical bytes.
    layout2 = engine.generate_layout(job_id=job_id, plan_id=plan_id, layout_job_id="lj2", params={})
    cache.store(job_id, plan_id, layout2)
    b2 = (out_dir / "roads.geojson").read_bytes()

    assert b1 == b2
