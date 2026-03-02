from __future__ import annotations

import hashlib
from typing import Any, Callable, Dict, Optional

from pyproj import CRS

from spatial.job_store import get_job_store
from spatial.synthesis.cache import LayoutCache
from spatial.synthesis.generator import LayoutGenerator
from spatial.synthesis.models import LayoutMetadata, UrbanLayout, now_iso
from spatial.synthesis.rules import get_default_ruleset
from spatial.synthesis.utils import (
    detect_source_crs,
    get_global_seed,
    choose_metric_crs,
    reproject_geojson_fc,
)


class SpatialSynthesisEngine:
    """API-facing orchestration layer for producing an UrbanLayout from a land-use plan."""

    ENGINE_NAME = "SpatialSynthesisEngine"
    ENGINE_VERSION = "1.0.0"

    def __init__(self, cache: LayoutCache) -> None:
        self.cache = cache

    @staticmethod
    def derive_seed(job_id: str, plan_id: str, ruleset_id: str, global_seed: int) -> int:
        h = hashlib.sha256(f"{job_id}|{plan_id}|{ruleset_id}|{global_seed}".encode("utf-8")).hexdigest()
        return int(h[:8], 16)

    @staticmethod
    def _normalize_params(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not isinstance(params, dict):
            return {}
        # reserve keys used by the engine
        out = dict(params)
        return out

    def generate_layout(
        self,
        job_id: str,
        plan_id: str,
        layout_job_id: str,
        params: Dict[str, Any],
        progress_callback: Optional[Callable[[str, int], None]] = None,
    ) -> UrbanLayout:
        job_store = get_job_store()
        plan_geojson = job_store.get_plan_geojson(job_id, plan_id)
        if not plan_geojson:
            raise ValueError(f"Plan {plan_id} not found for job {job_id}")

        ruleset = get_default_ruleset()
        global_seed = get_global_seed()

        # API may pass explicit seed/ruleset via params; ruleset switching is additive for future
        requested_ruleset = str(params.get("ruleset") or ruleset.ruleset_id)
        seed = params.get("seed")
        if seed is None:
            seed = self.derive_seed(job_id, plan_id, requested_ruleset, global_seed)
        seed = int(seed)

        normalized_params = self._normalize_params(params.get("params") if isinstance(params.get("params"), dict) else params)

        cache_key = self.cache.compute_cache_key(
            job_id=job_id,
            plan_id=plan_id,
            layout_version=self.ENGINE_VERSION,
            ruleset_id=requested_ruleset,
            seed=seed,
            params=normalized_params,
        )

        # CRS preprocessing (default EPSG:4326) + metric reprojection
        override_source_crs = None
        if isinstance(params, dict):
            override_source_crs = params.get("source_crs")
        src_crs: CRS = detect_source_crs(plan_geojson, override=str(override_source_crs) if override_source_crs else None)
        metric_crs: CRS = choose_metric_crs(plan_geojson, src_crs)
        plan_geojson_metric = reproject_geojson_fc(plan_geojson, src_crs, metric_crs)

        gen = LayoutGenerator(seed=seed)
        layers = gen.generate(plan_geojson_metric, progress_callback=progress_callback)

        md = LayoutMetadata(
            job_id=job_id,
            plan_id=plan_id,
            layout_job_id=layout_job_id,
            seed=seed,
            layout_engine=self.ENGINE_NAME,
            version=self.ENGINE_VERSION,
            ruleset=requested_ruleset,
            generation_rules=requested_ruleset,
            cache_key=cache_key,
            created_at=now_iso(),
            completed_at=now_iso(),
        )

        return UrbanLayout(
            roads=layers["roads"],
            blocks=layers["blocks"],
            plots=layers["plots"],
            buildings=layers["buildings"],
            green=layers["green"],
            networks=layers["networks"],
            density=layers["density"],
            metadata=md,
        )
