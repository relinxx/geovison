from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class RulesetV1:
    ruleset_id: str = "deterministic-v1"
    version: str = "1.0.0"

    # Building generation
    residential_setback_ratio: float = 0.06
    commercial_setback_ratio: float = 0.04

    # Road sampling
    keep_prob_arterial: float = 1.0
    keep_prob_collector: float = 0.45
    keep_prob_local: float = 0.12

    # Density defaults
    far_defaults: Dict[str, float] = None  # type: ignore[assignment]
    height_defaults: Dict[str, int] = None  # type: ignore[assignment]
    coverage_defaults: Dict[str, float] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        # dataclass(frozen=True) workaround: set via object.__setattr__
        if self.far_defaults is None:
            object.__setattr__(
                self,
                "far_defaults",
                {
                    "residential": 1.2,
                    "commercial": 2.5,
                    "mixed": 2.0,
                    "industrial": 1.0,
                    "green": 0.1,
                    "unknown": 1.0,
                },
            )
        if self.height_defaults is None:
            object.__setattr__(
                self,
                "height_defaults",
                {
                    "residential": 12,
                    "commercial": 24,
                    "mixed": 18,
                    "industrial": 15,
                    "green": 3,
                    "unknown": 12,
                },
            )
        if self.coverage_defaults is None:
            object.__setattr__(
                self,
                "coverage_defaults",
                {
                    "residential": 0.35,
                    "commercial": 0.55,
                    "mixed": 0.45,
                    "industrial": 0.40,
                    "green": 0.05,
                    "unknown": 0.35,
                },
            )


def get_default_ruleset() -> RulesetV1:
    return RulesetV1()
