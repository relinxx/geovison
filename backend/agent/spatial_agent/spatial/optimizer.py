"""High-level optimizer facade for the Spatial Agent MVP."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .config import SpatialConfig
from .nsga2 import NSGA2
from .objectives import default_objectives
from .types import (
    AdjacencyMap,
    Individual,
    ObjectiveFunction,
    OptimizationContext,
    OptimizationPlan,
    OptimizationResult,
    ParcelAssignment,
    ParcelRecord,
)


@dataclass(slots=True)
class SpatialOptimizer:
    """Coordinator that prepares context, runs NSGA-II, and decodes plans."""

    config: SpatialConfig = field(default_factory=SpatialConfig)
    objective_functions: Iterable[ObjectiveFunction] = field(default_factory=default_objectives)

    def __post_init__(self) -> None:
        self.objective_functions = tuple(self.objective_functions)
        if not self.objective_functions:
            raise ValueError("SpatialOptimizer requires at least one objective function")

    def optimize(
        self,
        parcels: Sequence[ParcelRecord],
        adjacency: Mapping[int, Sequence[int]] | None = None,
    ) -> OptimizationResult:
        """Optimize over typed parcel records and return top Pareto plans."""
        context = OptimizationContext(
            parcels=tuple(parcels),
            land_use_labels=self.config.land_use_labels,
            adjacency=self._coerce_adjacency(adjacency),
        )

        engine = NSGA2(
            config=self.config.nsga2,
            context=context,
            objectives=self.objective_functions,
        )
        population = engine.evolve()

        pareto_front = [candidate for candidate in population if candidate.rank == 0]
        if not pareto_front:
            pareto_front = population

        ordered = sorted(
            pareto_front,
            key=lambda candidate: candidate.crowding_distance,
            reverse=True,
        )
        selected = ordered[: self.config.nsga2.num_output_plans]

        plans = tuple(self._decode_plan(candidate, context) for candidate in selected)
        objective_names = tuple(
            self._objective_name(function, idx)
            for idx, function in enumerate(self.objective_functions)
        )

        return OptimizationResult(
            plans=plans,
            objective_names=objective_names,
            generations=self.config.nsga2.generations,
            population_size=self.config.nsga2.population_size,
        )

    def optimize_geojson_features(
        self,
        features: Iterable[Mapping[str, Any]],
        include_adjacency: bool = True,
        adjacency_predicate: str = "touches",
    ) -> OptimizationResult:
        """Optimize directly from GeoJSON parcel features."""
        from .geo import build_adjacency_from_geojson, build_parcels_from_geojson

        feature_list = list(features)
        parcels = build_parcels_from_geojson(
            feature_list,
            land_use_labels=self.config.land_use_labels,
        )

        adjacency: AdjacencyMap | None = None
        if include_adjacency:
            adjacency = build_adjacency_from_geojson(
                feature_list,
                adjacency_predicate=adjacency_predicate,
            )

        return self.optimize(parcels=parcels, adjacency=adjacency)

    def _decode_plan(
        self,
        candidate: Individual,
        context: OptimizationContext,
    ) -> OptimizationPlan:
        assignments = tuple(
            ParcelAssignment(
                parcel_id=parcel.parcel_id,
                use_code=gene,
                use_label=context.land_use_labels[gene],
            )
            for gene, parcel in zip(candidate.chromosome, context.parcels)
        )
        return OptimizationPlan(
            chromosome=candidate.chromosome,
            objectives=candidate.objectives,
            assignments=assignments,
            rank=candidate.rank,
            crowding_distance=candidate.crowding_distance,
        )

    @staticmethod
    def _objective_name(function: ObjectiveFunction, index: int) -> str:
        name = getattr(function, "__name__", "") or f"objective_{index}"
        return str(name)

    @staticmethod
    def _coerce_adjacency(
        adjacency: Mapping[int, Sequence[int]] | None,
    ) -> AdjacencyMap:
        if adjacency is None:
            return {}

        coerced: AdjacencyMap = {}
        for raw_idx, raw_neighbors in adjacency.items():
            try:
                idx = int(raw_idx)
            except (TypeError, ValueError):
                continue

            neighbors: set[int] = set()
            for raw_neighbor in raw_neighbors:
                try:
                    neighbor = int(raw_neighbor)
                except (TypeError, ValueError):
                    continue
                neighbors.add(neighbor)

            coerced[idx] = tuple(sorted(neighbors))

        return coerced
