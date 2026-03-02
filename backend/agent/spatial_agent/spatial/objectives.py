"""Objective functions for NSGA-II land-use optimization."""

from __future__ import annotations

from collections.abc import Mapping
import logging

from .types import Chromosome, ObjectiveFunction, OptimizationContext

logger = logging.getLogger(__name__)

_OBJECTIVE_LOG_COUNTS: dict[str, int] = {}
_OBJECTIVE_LOG_FIRST = 5
_OBJECTIVE_LOG_EVERY = 100


def _should_log_objective(name: str) -> bool:
    count = _OBJECTIVE_LOG_COUNTS.get(name, 0) + 1
    _OBJECTIVE_LOG_COUNTS[name] = count
    return count <= _OBJECTIVE_LOG_FIRST or count % _OBJECTIVE_LOG_EVERY == 0


def _log_objective(name: str, value: float, chromosome: Chromosome, context: OptimizationContext) -> None:
    if not logger.isEnabledFor(logging.DEBUG):
        return
    if not _should_log_objective(name):
        return
    logger.debug(
        "Objective evaluated | objective=%s | call_index=%d | value=%.6f | chromosome_length=%d | parcel_count=%d",
        name,
        _OBJECTIVE_LOG_COUNTS[name],
        value,
        len(chromosome),
        len(context.parcels),
    )


def mean_suitability_loss(
    chromosome: Chromosome,
    context: OptimizationContext,
) -> float:
    """Minimize negative mean suitability (equivalent to maximizing suitability)."""
    if not context.parcels:
        return 0.0

    total_score = 0.0
    for gene, parcel in zip(chromosome, context.parcels):
        if 0 <= gene < len(context.land_use_labels):
            label = context.land_use_labels[gene]
            total_score += parcel.suitability.get(label, 0.0)

    value = -(total_score / len(context.parcels))
    _log_objective("mean_suitability_loss", value, chromosome, context)
    return value


def environmental_risk_exposure(
    chromosome: Chromosome,
    context: OptimizationContext,
) -> float:
    """Minimize how much risky parcels are assigned to vulnerable land uses."""
    if not context.parcels:
        return 0.0

    risk_intensity = {
        "residential": 1.0,
        "commercial": 0.8,
        "industrial": 0.6,
        "green": 0.2,
    }

    total_exposure = 0.0
    for gene, parcel in zip(chromosome, context.parcels):
        if 0 <= gene < len(context.land_use_labels):
            label = context.land_use_labels[gene]
            intensity = risk_intensity.get(label, 1.0)
            total_exposure += parcel.risk_score_norm * intensity

    value = total_exposure / len(context.parcels)
    _log_objective("environmental_risk_exposure", value, chromosome, context)
    return value


def zoning_violation_penalty(
    chromosome: Chromosome,
    context: OptimizationContext,
) -> float:
    """Minimize assignment choices that violate parcel-level allowed uses."""
    if not context.parcels:
        return 0.0

    violations = 0
    for gene, parcel in zip(chromosome, context.parcels):
        if parcel.allowed_use_codes and gene not in parcel.allowed_use_codes:
            violations += 1

    value = violations / len(context.parcels)
    _log_objective("zoning_violation_penalty", value, chromosome, context)
    return value


def fragmentation_penalty(
    chromosome: Chromosome,
    context: OptimizationContext,
) -> float:
    """Minimize land-use fragmentation using parcel adjacency edges."""
    if not context.adjacency:
        return 0.0

    boundary_changes = 0
    edge_count = 0

    for left_idx, neighbors in context.adjacency.items():
        for right_idx in neighbors:
            if right_idx <= left_idx:
                continue
            edge_count += 1
            if chromosome[left_idx] != chromosome[right_idx]:
                boundary_changes += 1

    if edge_count == 0:
        return 0.0
    value = boundary_changes / edge_count
    _log_objective("fragmentation_penalty", value, chromosome, context)
    return value


def make_land_use_balance_penalty(
    target_mix: Mapping[str, float],
) -> ObjectiveFunction:
    """Create an objective that penalizes deviation from a desired land-use ratio."""
    normalized_target = {
        str(label).strip().lower(): float(value)
        for label, value in target_mix.items()
        if float(value) >= 0.0
    }
    total = sum(normalized_target.values())
    if total <= 0.0:
        raise ValueError("target_mix must contain at least one positive value")
    normalized_target = {label: value / total for label, value in normalized_target.items()}

    def land_use_balance_penalty(
        chromosome: Chromosome,
        context: OptimizationContext,
    ) -> float:
        if not chromosome:
            return 0.0

        counts = {label: 0 for label in context.land_use_labels}
        for gene in chromosome:
            if 0 <= gene < len(context.land_use_labels):
                counts[context.land_use_labels[gene]] += 1

        scale = float(len(chromosome))
        current_mix = {label: count / scale for label, count in counts.items()}

        deviation = 0.0
        for label in context.land_use_labels:
            deviation += abs(current_mix.get(label, 0.0) - normalized_target.get(label, 0.0))
        _log_objective("land_use_balance_penalty", deviation, chromosome, context)
        return deviation

    land_use_balance_penalty.__name__ = "land_use_balance_penalty"
    return land_use_balance_penalty


def default_objectives() -> tuple[ObjectiveFunction, ...]:
    """Default objective set for the Spatial Agent MVP."""
    return (
        zoning_violation_penalty,
        mean_suitability_loss,
        environmental_risk_exposure,
        fragmentation_penalty,
    )
