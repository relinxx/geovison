from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from spatial.synthesis.models import UrbanLayout


def layout_dir(base_output_dir: Path, job_id: str, plan_id: str) -> Path:
    return base_output_dir / job_id / "layouts" / plan_id


def _stable_dumps(obj: Dict[str, Any]) -> str:
    # Stable JSON encoding for bytewise determinism
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def write_geojson(path: Path, obj: Dict[str, Any]) -> None:
    path.write_text(_stable_dumps(obj) + "\n", encoding="utf-8")


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text())


def write_layout_bundle(base_output_dir: Path, job_id: str, plan_id: str, layout: UrbanLayout) -> Path:
    ldir = layout_dir(base_output_dir, job_id, plan_id)
    ldir.mkdir(parents=True, exist_ok=True)

    write_geojson(ldir / "roads.geojson", layout.roads)
    write_geojson(ldir / "blocks.geojson", layout.blocks)
    write_geojson(ldir / "plots.geojson", layout.plots)
    write_geojson(ldir / "buildings.geojson", layout.buildings)
    write_geojson(ldir / "green.geojson", layout.green)
    write_geojson(ldir / "networks.geojson", layout.networks)
    write_geojson(ldir / "density.geojson", layout.density)

    meta = layout.metadata.to_dict() if layout.metadata else {}
    meta["status"] = "COMPLETED"
    (ldir / "layout_meta.json").write_text(_stable_dumps(meta) + "\n", encoding="utf-8")

    return ldir


def read_layout_bundle(base_output_dir: Path, job_id: str, plan_id: str) -> Optional[Dict[str, Any]]:
    ldir = layout_dir(base_output_dir, job_id, plan_id)
    meta_path = ldir / "layout_meta.json"
    if not meta_path.exists():
        return None

    try:
        meta = read_json(meta_path)
        return {"dir": ldir, "meta": meta}
    except Exception:
        return None
