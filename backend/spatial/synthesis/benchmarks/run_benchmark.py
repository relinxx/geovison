from __future__ import annotations

import argparse
import os
import time
import tracemalloc
from pathlib import Path
from typing import Any, Dict

from spatial.synthesis.cache import LayoutCache
from spatial.synthesis.engine import SpatialSynthesisEngine


def _synthetic_plan_fc(n: int, origin=(-117.0, 32.8), step: float = 0.0008) -> Dict[str, Any]:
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1024)
    ap.add_argument("--out", type=str, default=str(Path(__file__).resolve().parents[4] / "outputs" / "bench"))
    ap.add_argument("--global-seed", type=int, default=123)
    args = ap.parse_args()

    os.environ["GEOVISION_LAYOUT_GLOBAL_SEED"] = str(int(args.global_seed))

    plan_fc = _synthetic_plan_fc(n=int(args.n))

    import spatial.synthesis.engine as engine_mod

    engine_mod.get_job_store = lambda: _FakeJobStore(plan_fc)  # type: ignore[assignment]

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    cache = LayoutCache(out_root)
    engine = SpatialSynthesisEngine(cache=cache)

    tracemalloc.start()
    t0 = time.perf_counter()
    layout = engine.generate_layout(job_id="bench_job", plan_id="plan_0", layout_job_id="bench_lj", params={})
    cache.store("bench_job", "plan_0", layout)
    dt = time.perf_counter() - t0
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"n={args.n}")
    print(f"runtime_seconds={dt:.3f}")
    print(f"mem_current_mb={cur / (1024 * 1024):.2f}")
    print(f"mem_peak_mb={peak / (1024 * 1024):.2f}")
    print(f"output_dir={out_root / 'bench_job' / 'layouts' / 'plan_0'}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
