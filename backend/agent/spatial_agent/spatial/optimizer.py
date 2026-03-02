"""High-level optimizer facade for the Spatial Agent MVP."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
import logging
import time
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

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class SpatialOptimizer:
    """Coordinator that prepares context, runs NSGA-II, and decodes plans."""

    config: SpatialConfig = field(default_factory=SpatialConfig)
    objective_functions: Iterable[ObjectiveFunction] = field(default_factory=default_objectives)

    def __post_init__(self) -> None:
        self.objective_functions = tuple(self.objective_functions)
        if not self.objective_functions:
            raise ValueError("SpatialOptimizer requires at least one objective function")
        logger.debug(
            "SpatialOptimizer initialized | objective_count=%d | land_use_labels=%s | nsga2=%s",
            len(self.objective_functions),
            self.config.land_use_labels,
            self.config.nsga2,
        )

    def optimize(
        self,
        parcels: Sequence[ParcelRecord],
        adjacency: Mapping[int, Sequence[int]] | None = None,
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
        progress_every_generations: int = 10,
    ) -> OptimizationResult:
        """Optimize over typed parcel records and return top Pareto plans."""
        started_at = time.perf_counter()
        logger.debug(
            "Optimization started | parcel_count=%d | incoming_adjacency_size=%d | progress_every_generations=%d",
            len(parcels),
            len(adjacency or {}),
            progress_every_generations,
        )
        self._notify_progress(
            progress_callback,
            {
                "stage": "optimizer_context_started",
                "parcel_count": len(parcels),
                "elapsed_seconds": 0.0,
            },
        )

        context = OptimizationContext(
            parcels=tuple(parcels),
            land_use_labels=self.config.land_use_labels,
            adjacency=self._coerce_adjacency(adjacency),
        )
        adjacency_edge_count = sum(len(neighbors) for neighbors in context.adjacency.values()) // 2
        logger.debug(
            "Optimization context ready | parcel_count=%d | land_use_labels=%s | adjacency_nodes=%d | adjacency_edges=%d",
            len(context.parcels),
            context.land_use_labels,
            len(context.adjacency),
            adjacency_edge_count,
        )
        self._notify_progress(
            progress_callback,
            {
                "stage": "optimizer_context_ready",
                "parcel_count": len(context.parcels),
                "elapsed_seconds": time.perf_counter() - started_at,
            },
        )

        engine = NSGA2(
            config=self.config.nsga2,
            context=context,
            objectives=self.objective_functions,
            progress_callback=progress_callback,
            progress_every_generations=progress_every_generations,
        )
        logger.debug(
            "NSGA2 engine created | population_size=%d | generations=%d | mutation_rate=%.4f | crossover_rate=%.4f",
            self.config.nsga2.population_size,
            self.config.nsga2.generations,
            self.config.nsga2.mutation_rate,
            self.config.nsga2.crossover_rate,
        )
        population = engine.evolve()
        logger.debug("NSGA2 evolve completed | final_population=%d", len(population))

        pareto_front = [candidate for candidate in population if candidate.rank == 0]
        if not pareto_front:
            pareto_front = population
        logger.debug(
            "Pareto selection complete | pareto_count=%d | population_count=%d",
            len(pareto_front),
            len(population),
        )

        ordered = sorted(
            pareto_front,
            key=lambda candidate: candidate.crowding_distance,
            reverse=True,
        )
        selected = ordered[: self.config.nsga2.num_output_plans]
        logger.debug(
            "Plan candidates selected | requested=%d | selected=%d",
            self.config.nsga2.num_output_plans,
            len(selected),
        )

        plans = tuple(self._decode_plan(candidate, context) for candidate in selected)
        objective_names = tuple(
            self._objective_name(function, idx)
            for idx, function in enumerate(self.objective_functions)
        )
        logger.debug("Objective names resolved | names=%s", objective_names)
        for idx, plan in enumerate(plans):
            logger.debug(
                "Decoded plan[%d] | rank=%d | crowding_distance=%.6f | objectives=%s | assignments=%d",
                idx,
                plan.rank,
                plan.crowding_distance,
                plan.objectives,
                len(plan.assignments),
            )

        self._notify_progress(
            progress_callback,
            {
                "stage": "optimizer_completed",
                "parcel_count": len(context.parcels),
                "plan_count": len(plans),
                "elapsed_seconds": time.perf_counter() - started_at,
            },
        )
        logger.debug(
            "Optimization completed | plan_count=%d | total_elapsed_seconds=%.4f",
            len(plans),
            time.perf_counter() - started_at,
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
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
        progress_every_generations: int = 10,
    ) -> OptimizationResult:
        """Optimize directly from GeoJSON parcel features."""
        started_at = time.perf_counter()
        logger.debug(
            "GeoJSON optimization started | include_adjacency=%s | adjacency_predicate=%s",
            include_adjacency,
            adjacency_predicate,
        )
        self._notify_progress(
            progress_callback,
            {
                "stage": "preprocess_started",
                "elapsed_seconds": 0.0,
            },
        )

        feature_list = list(features)
        logger.debug("GeoJSON features loaded | feature_count=%d", len(feature_list))
        self._notify_progress(
            progress_callback,
            {
                "stage": "preprocess_features_loaded",
                "feature_count": len(feature_list),
                "elapsed_seconds": time.perf_counter() - started_at,
            },
        )

        parcels: tuple[ParcelRecord, ...]
        adjacency: AdjacencyMap | None = None
        used_fallback_parser = False

        try:
            from .geo import build_adjacency_from_geojson, build_parcels_from_geojson

            parcel_started = time.perf_counter()
            parcels = build_parcels_from_geojson(
                feature_list,
                land_use_labels=self.config.land_use_labels,
            )
            logger.debug(
                "Parcel preprocessing completed | parser=geo | parcel_count=%d | elapsed_seconds=%.4f",
                len(parcels),
                time.perf_counter() - parcel_started,
            )
            self._notify_progress(
                progress_callback,
                {
                    "stage": "preprocess_parcels_ready",
                    "parcel_count": len(parcels),
                    "elapsed_seconds": time.perf_counter() - started_at,
                    "parcel_build_seconds": time.perf_counter() - parcel_started,
                },
            )

            if include_adjacency:
                adjacency_started = time.perf_counter()
                adjacency = build_adjacency_from_geojson(
                    feature_list,
                    adjacency_predicate=adjacency_predicate,
                    progress_callback=progress_callback,
                    progress_interval=max(10, len(feature_list) // 20 if feature_list else 10),
                )
                adjacency_edge_count = sum(len(neighbors) for neighbors in adjacency.values()) // 2
                logger.debug(
                    "Adjacency preprocessing completed | parser=geo | node_count=%d | edge_count=%d | elapsed_seconds=%.4f",
                    len(adjacency),
                    adjacency_edge_count,
                    time.perf_counter() - adjacency_started,
                )
                self._notify_progress(
                    progress_callback,
                    {
                        "stage": "preprocess_adjacency_ready",
                        "elapsed_seconds": time.perf_counter() - started_at,
                        "adjacency_build_seconds": time.perf_counter() - adjacency_started,
                    },
                )
            else:
                logger.debug("Adjacency preprocessing skipped by configuration")
                self._notify_progress(
                    progress_callback,
                    {
                        "stage": "preprocess_adjacency_skipped",
                        "elapsed_seconds": time.perf_counter() - started_at,
                    },
                )
        except Exception as exc:
            used_fallback_parser = True
            logger.warning(
                "GeoJSON preprocessing failed (%s: %s); switching to fallback parser without geometry dependencies",
                type(exc).__name__,
                exc,
            )
            logger.debug("GeoJSON preprocessing exception details", exc_info=True)
            self._notify_progress(
                progress_callback,
                {
                    "stage": "preprocess_fallback_started",
                    "feature_count": len(feature_list),
                    "elapsed_seconds": time.perf_counter() - started_at,
                },
            )
            parcel_started = time.perf_counter()
            parcels = self._fallback_build_parcels(feature_list)
            self._notify_progress(
                progress_callback,
                {
                    "stage": "preprocess_parcels_ready",
                    "parcel_count": len(parcels),
                    "elapsed_seconds": time.perf_counter() - started_at,
                    "parcel_build_seconds": time.perf_counter() - parcel_started,
                    "fallback_parser": True,
                },
            )
            logger.debug(
                "Parcel preprocessing completed | parser=fallback | parcel_count=%d | elapsed_seconds=%.4f",
                len(parcels),
                time.perf_counter() - parcel_started,
            )
            adjacency = {}
            if include_adjacency:
                logger.debug(
                    "Adjacency preprocessing skipped | reason=fallback_parser_without_geometry",
                )
                self._notify_progress(
                    progress_callback,
                    {
                        "stage": "preprocess_adjacency_skipped",
                        "elapsed_seconds": time.perf_counter() - started_at,
                        "reason": "fallback_parser_without_geometry",
                    },
                )
            else:
                self._notify_progress(
                    progress_callback,
                    {
                        "stage": "preprocess_adjacency_skipped",
                        "elapsed_seconds": time.perf_counter() - started_at,
                    },
                )

        logger.debug(
            "GeoJSON preprocessing ready for optimization | parcel_count=%d | adjacency_nodes=%d | used_fallback_parser=%s",
            len(parcels),
            len(adjacency or {}),
            used_fallback_parser,
        )

        return self.optimize(
            parcels=parcels,
            adjacency=adjacency,
            progress_callback=progress_callback,
            progress_every_generations=progress_every_generations,
        )

    def _fallback_build_parcels(
        self,
        features: Sequence[Mapping[str, Any]],
    ) -> tuple[ParcelRecord, ...]:
        """Build parcel records without geometry libraries (best-effort fallback)."""
        label_to_code = {
            label: index
            for index, label in enumerate(self.config.land_use_labels)
        }
        default_allowed_codes = tuple(range(len(self.config.land_use_labels)))
        parcels: list[ParcelRecord] = []

        for index, feature in enumerate(features):
            properties = feature.get("properties", {})
            if not isinstance(properties, Mapping):
                properties = {}

            parcel_id = self._resolve_parcel_id(feature, properties, index)
            centroid_x, centroid_y = self._extract_centroid(properties)
            area_m2 = max(0.0, self._safe_float(properties.get("area_m2", properties.get("area", 0.0)), 0.0))

            allowed_codes = self._extract_allowed_use_codes(
                properties,
                label_to_code=label_to_code,
                default_allowed_codes=default_allowed_codes,
            )

            parcel = ParcelRecord(
                parcel_id=parcel_id,
                area_m2=area_m2,
                centroid_x=centroid_x,
                centroid_y=centroid_y,
                risk_score_norm=self._extract_risk_score(properties),
                suitability=self._extract_suitability(properties),
                allowed_use_codes=allowed_codes,
                properties=dict(properties),
            )
            parcels.append(parcel)
            logger.debug(
                "Fallback parcel parsed | index=%d | parcel_id=%s | area_m2=%.3f | centroid=(%.6f, %.6f) | allowed_codes=%s",
                index,
                parcel.parcel_id,
                parcel.area_m2,
                parcel.centroid_x,
                parcel.centroid_y,
                parcel.allowed_use_codes,
            )

        return tuple(parcels)

    @staticmethod
    def _safe_float(value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
        return min(max(value, lower), upper)

    def _extract_suitability(self, properties: Mapping[str, Any]) -> dict[str, float]:
        suitability: dict[str, float] = {}
        for label in self.config.land_use_labels:
            raw_value = properties.get(f"suitability_{label}", properties.get(label, 0.0))
            suitability[label] = self._clamp(self._safe_float(raw_value, 0.0))
        return suitability

    def _extract_risk_score(self, properties: Mapping[str, Any]) -> float:
        if "risk_score_norm" in properties:
            return self._clamp(self._safe_float(properties.get("risk_score_norm"), 0.0))
        if "environmental_risk" in properties:
            return self._clamp(self._safe_float(properties.get("environmental_risk"), 0.0))
        if "xgb_risk_score" in properties:
            return self._clamp(self._safe_float(properties.get("xgb_risk_score"), 0.0) / 100.0)
        if "rule_risk_score" in properties:
            return self._clamp(self._safe_float(properties.get("rule_risk_score"), 0.0) / 100.0)
        return 0.0

    def _extract_allowed_use_codes(
        self,
        properties: Mapping[str, Any],
        *,
        label_to_code: Mapping[str, int],
        default_allowed_codes: tuple[int, ...],
    ) -> tuple[int, ...]:
        explicit = properties.get("allowed_uses")
        tokens: list[str] = []
        if isinstance(explicit, str):
            tokens = [token.strip().lower() for token in explicit.split(",") if token and token.strip()]
        elif isinstance(explicit, Iterable):
            tokens = [str(token).strip().lower() for token in explicit if str(token).strip()]

        if tokens:
            inferred = tuple(
                code
                for label, code in label_to_code.items()
                if label in tokens
            )
            if inferred:
                return inferred

        return default_allowed_codes

    def _extract_centroid(self, properties: Mapping[str, Any]) -> tuple[float, float]:
        centroid_data = properties.get("centroid")
        if isinstance(centroid_data, Mapping):
            return (
                self._safe_float(centroid_data.get("x"), 0.0),
                self._safe_float(centroid_data.get("y"), 0.0),
            )
        return (
            self._safe_float(properties.get("centroid_x"), 0.0),
            self._safe_float(properties.get("centroid_y"), 0.0),
        )

    @staticmethod
    def _resolve_parcel_id(
        feature: Mapping[str, Any],
        properties: Mapping[str, Any],
        index: int,
    ) -> str:
        parcel_id_candidates = (
            properties.get("parcel_id"),
            properties.get("parcelId"),
            properties.get("APN"),
            properties.get("apn"),
            properties.get("PARCELID"),
            properties.get("PARNO"),
            properties.get("join_key"),
            properties.get("id"),
            feature.get("id"),
            f"parcel-{index}",
        )
        return next(
            (
                str(candidate).strip()
                for candidate in parcel_id_candidates
                if candidate is not None and str(candidate).strip()
            ),
            f"parcel-{index}",
        )

    def _decode_plan(
        self,
        candidate: Individual,
        context: OptimizationContext,
    ) -> OptimizationPlan:
        logger.debug(
            "Decoding plan | chromosome_length=%d | rank=%d | crowding_distance=%.6f | objective_values=%s",
            len(candidate.chromosome),
            candidate.rank,
            candidate.crowding_distance,
            candidate.objectives,
        )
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
            logger.debug("Adjacency coercion skipped | source=None")
            return {}

        coerced: AdjacencyMap = {}
        skipped_indices = 0
        skipped_neighbors = 0
        for raw_idx, raw_neighbors in adjacency.items():
            try:
                idx = int(raw_idx)
            except (TypeError, ValueError):
                skipped_indices += 1
                continue

            neighbors: set[int] = set()
            for raw_neighbor in raw_neighbors:
                try:
                    neighbor = int(raw_neighbor)
                except (TypeError, ValueError):
                    skipped_neighbors += 1
                    continue
                neighbors.add(neighbor)

            coerced[idx] = tuple(sorted(neighbors))

        logger.debug(
            "Adjacency coercion completed | input_nodes=%d | output_nodes=%d | skipped_indices=%d | skipped_neighbors=%d",
            len(adjacency),
            len(coerced),
            skipped_indices,
            skipped_neighbors,
        )
        return coerced

    @staticmethod
    def _notify_progress(
        progress_callback: Callable[[dict[str, Any]], None] | None,
        event: dict[str, Any],
    ) -> None:
        if progress_callback is None:
            return
        try:
            progress_callback(event)
        except Exception:
            logger.debug(
                "Progress callback raised exception and was ignored | event_stage=%s",
                event.get("stage"),
                exc_info=True,
            )
            return
