from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Optional

from spatial.synthesis.models import LayoutMetadata, UrbanLayout
from spatial.synthesis.storage import write_layout_bundle


class LayoutCache:
    def __init__(self, base_output_dir: Path) -> None:
        self.base_output_dir = base_output_dir

    def layout_dir(self, job_id: str, plan_id: str) -> Path:
        return self.base_output_dir / job_id / "layouts" / plan_id

    @staticmethod
    def _stable_params_hash(params: Optional[Dict[str, Any]]) -> str:
        try:
            raw = json.dumps(params or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        except Exception:
            raw = "{}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def compute_cache_key(
        self,
        job_id: str,
        plan_id: str,
        layout_version: str,
        ruleset_id: str,
        seed: int,
        params: Optional[Dict[str, Any]] = None,
    ) -> str:
        params_h = self._stable_params_hash(params)
        s = f"{job_id}|{plan_id}|{ruleset_id}|{seed}|{layout_version}|{params_h}"
        return hashlib.sha256(s.encode("utf-8")).hexdigest()

    def exists(self, job_id: str, plan_id: str, expected_cache_key: Optional[str] = None) -> bool:
        meta_path = self.layout_dir(job_id, plan_id) / "layout_meta.json"
        if not meta_path.exists():
            return False
        try:
            meta = json.loads(meta_path.read_text())
            if meta.get("status") != "COMPLETED":
                return False
            if expected_cache_key is not None:
                return str(meta.get("cache_key") or "") == str(expected_cache_key)
            return True
        except Exception:
            return False

    def load(self, job_id: str, plan_id: str) -> Optional[UrbanLayout]:
        ldir = self.layout_dir(job_id, plan_id)
        meta_path = ldir / "layout_meta.json"
        if not meta_path.exists():
            return None

        def _load_geojson(name: str) -> Dict[str, Any]:
            return json.loads((ldir / name).read_text())

        try:
            meta_raw = json.loads(meta_path.read_text())
            md = LayoutMetadata(
                job_id=meta_raw["job_id"],
                plan_id=meta_raw["plan_id"],
                layout_job_id=meta_raw.get("layout_job_id", ""),
                seed=int(meta_raw.get("seed", 0)),
                layout_engine=meta_raw.get("layout_engine", "SpatialSynthesisEngine"),
                version=meta_raw.get("version", "1.0.0"),
                ruleset=meta_raw.get("ruleset", "deterministic-v1"),
                generation_rules=meta_raw.get("generation_rules", meta_raw.get("ruleset", "deterministic-v1")),
                cache_key=meta_raw.get("cache_key", ""),
                created_at=meta_raw.get("created_at", ""),
                completed_at=meta_raw.get("completed_at"),
            )

            # Backward-compat: accept existing density.json, prefer density.geojson
            density: Dict[str, Any] = {}
            density_geo_path = ldir / "density.geojson"
            if density_geo_path.exists():
                density = json.loads(density_geo_path.read_text())
            else:
                density_path = ldir / "density.json"
                if density_path.exists():
                    density = json.loads(density_path.read_text())

            return UrbanLayout(
                roads=_load_geojson("roads.geojson"),
                blocks=_load_geojson("blocks.geojson"),
                plots=_load_geojson("plots.geojson"),
                buildings=_load_geojson("buildings.geojson"),
                green=_load_geojson("green.geojson"),
                networks=_load_geojson("networks.geojson"),
                density=density,
                metadata=md,
            )
        except Exception:
            return None

    def store(self, job_id: str, plan_id: str, layout: UrbanLayout) -> None:
        # Canonical persistence via storage helper (writes density.geojson)
        write_layout_bundle(self.base_output_dir, job_id, plan_id, layout)
