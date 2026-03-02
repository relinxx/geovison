from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class LayoutMetadata:
    job_id: str
    plan_id: str
    layout_job_id: str
    seed: int
    layout_engine: str
    version: str
    ruleset: str
    generation_rules: str
    cache_key: str
    created_at: str
    completed_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "plan_id": self.plan_id,
            "layout_job_id": self.layout_job_id,
            "seed": self.seed,
            "layout_engine": self.layout_engine,
            "version": self.version,
            "ruleset": self.ruleset,
            "generation_rules": self.generation_rules,
            "cache_key": self.cache_key,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


@dataclass
class UrbanLayout:
    roads: Dict[str, Any]
    blocks: Dict[str, Any]
    plots: Dict[str, Any]
    buildings: Dict[str, Any]
    green: Dict[str, Any]
    networks: Dict[str, Any]
    density: Dict[str, Any]
    metadata: Optional[LayoutMetadata] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "roads": self.roads,
            "blocks": self.blocks,
            "plots": self.plots,
            "buildings": self.buildings,
            "green": self.green,
            "networks": self.networks,
            "density": self.density,
        }
        if self.metadata is not None:
            out["metadata"] = self.metadata.to_dict()
        return out


def now_iso() -> str:
    return datetime.utcnow().isoformat()
