"""Objective functions for land-use optimization.

Implements the four objectives for NSGA-II multi-objective optimization:
1. Risk penalty: Minimize total risk for built parcels
2. Zoning violations: Minimize parcels assigned to non-allowed uses
3. Fragmentation: Minimize land-use mismatches between adjacent parcels
4. Green fraction deviation: Match target green space percentage
"""

import logging
from typing import Dict, List, Set, Optional

import numpy as np
from spatial.geo import Parcel, LAND_USES, BUILT_USES

logger = logging.getLogger(__name__)

# Map land use names to integer indices for fast array operations
USE_TO_IDX = {use: i for i, use in enumerate(LAND_USES)}
IDX_TO_USE = {i: use for i, use in enumerate(LAND_USES)}

# Vectorized lookup tables
NUM_USES = len(LAND_USES)


def risk_penalty(plan: np.ndarray, parcels: List[Parcel]) -> float:
    """Compute total risk penalty for built parcels.
    
    J_risk = Σ built(x_i) × risk_i × area_i
    
    Where built(x) is 1 for residential, commercial, industrial, mixed.
    Green spaces have zero risk penalty.
    
    Args:
        plan: Array of land use indices (length N)
        parcels: List of N Parcel objects
        
    Returns:
        Total risk penalty (float, minimize)
    """
    total_penalty = 0.0
    
    for i, (use_idx, parcel) in enumerate(zip(plan, parcels)):
        use = IDX_TO_USE[use_idx]
        if use in BUILT_USES:
            # Risk penalty for built uses
            total_penalty += parcel.risk_score * parcel.area
    
    return total_penalty


def zoning_violations(plan: np.ndarray, parcels: List[Parcel]) -> int:
    """Count parcels assigned to non-allowed uses.
    
    J_zoning = Σ 1[x_i ∉ allowed_uses_i]
    
    Args:
        plan: Array of land use indices (length N)
        parcels: List of N Parcel objects
        
    Returns:
        Count of zoning violations (int, minimize)
    """
    violations = 0
    
    for use_idx, parcel in zip(plan, parcels):
        use = IDX_TO_USE[use_idx]
        if use not in parcel.allowed_uses:
            violations += 1
    
    return violations


def fragmentation(plan: np.ndarray, parcels: List[Parcel], adjacency: Dict[int, Set[int]]) -> int:
    """Count land-use mismatches between adjacent parcels.
    
    J_frag = Σ 1[x_i ≠ x_j] for all (i, j) in adjacency pairs
    
    This promotes contiguous zones of same land use.
    
    Args:
        plan: Array of land use indices (length N)
        parcels: List of N Parcel objects
        adjacency: Dict mapping parcel index to set of adjacent indices
        
    Returns:
        Fragmentation count (int, minimize)
    """
    mismatches = 0
    counted = set()
    
    for i, neighbors in adjacency.items():
        for j in neighbors:
            # Avoid double counting (each edge counted once)
            edge = tuple(sorted([i, j]))
            if edge in counted:
                continue
            counted.add(edge)
            
            if plan[i] != plan[j]:
                mismatches += 1
    
    return mismatches


def green_fraction_deviation(
    plan: np.ndarray,
    parcels: List[Parcel],
    target_green_fraction: float = 0.3
) -> float:
    """Compute deviation from target green space percentage.
    
    J_green = |green_fraction - target_green_fraction|
    
    Args:
        plan: Array of land use indices (length N)
        parcels: List of N Parcel objects
        target_green_fraction: Target percentage of green space (0.0 - 1.0)
        
    Returns:
        Absolute deviation from target (float, minimize)
    """
    green_idx = USE_TO_IDX["green"]
    
    total_area = sum(p.area for p in parcels)
    if total_area <= 0:
        return abs(target_green_fraction)  # Max deviation if no area
    
    green_area = sum(
        parcel.area for use_idx, parcel in zip(plan, parcels)
        if use_idx == green_idx
    )
    
    actual_green_fraction = green_area / total_area
    deviation = abs(actual_green_fraction - target_green_fraction)
    
    return deviation


def evaluate_objectives(
    plan: np.ndarray,
    parcels: List[Parcel],
    adjacency: Dict[int, Set[int]],
    target_green_fraction: float = 0.3
) -> np.ndarray:
    """Evaluate all 4 objectives for a single plan.
    
    Args:
        plan: Array of land use indices (length N)
        parcels: List of N Parcel objects
        adjacency: Dict mapping parcel index to set of adjacent indices
        target_green_fraction: Target green space percentage
        
    Returns:
        Array of 4 objective values [J_risk, J_zoning, J_frag, J_green]
    """
    objectives = np.zeros(4)
    
    objectives[0] = risk_penalty(plan, parcels)
    objectives[1] = zoning_violations(plan, parcels)
    objectives[2] = fragmentation(plan, parcels, adjacency)
    objectives[3] = green_fraction_deviation(plan, parcels, target_green_fraction)
    
    return objectives


def evaluate_population(
    population: List[np.ndarray],
    parcels: List[Parcel],
    adjacency: Dict[int, Set[int]],
    target_green_fraction: float = 0.3,
    n_jobs: int = 1
) -> np.ndarray:
    """Evaluate objectives for entire population.
    
    Args:
        population: List of plan arrays
        parcels: List of Parcel objects
        adjacency: Adjacency dict
        target_green_fraction: Target green percentage
        n_jobs: Number of parallel jobs (1 = serial)
        
    Returns:
        Array of shape (pop_size, 4) with objective values
    """
    pop_size = len(population)
    objectives = np.zeros((pop_size, 4))
    
    if n_jobs == 1:
        # Serial evaluation
        for i, plan in enumerate(population):
            objectives[i] = evaluate_objectives(
                plan, parcels, adjacency, target_green_fraction
            )
    else:
        # Parallel evaluation
        try:
            from joblib import Parallel, delayed
            
            results = Parallel(n_jobs=n_jobs)(
                delayed(evaluate_objectives)(
                    plan, parcels, adjacency, target_green_fraction
                )
                for plan in population
            )
            objectives = np.array(results)
        except ImportError:
            # Fallback to serial if joblib not available
            logger.warning("joblib not available, falling back to serial evaluation")
            for i, plan in enumerate(population):
                objectives[i] = evaluate_objectives(
                    plan, parcels, adjacency, target_green_fraction
                )
    
    return objectives


def repair_plan(plan: np.ndarray, parcels: List[Parcel]) -> np.ndarray:
    """Repair a plan to eliminate zoning violations.
    
    For each parcel assigned to a non-allowed use, randomly reassign
    to one of its allowed uses.
    
    Args:
        plan: Array of land use indices
        parcels: List of Parcel objects
        
    Returns:
        Repaired plan array
    """
    repaired = plan.copy()
    
    for i, (use_idx, parcel) in enumerate(zip(plan, parcels)):
        use = IDX_TO_USE[use_idx]
        if use not in parcel.allowed_uses:
            # Repair: assign random allowed use
            allowed_indices = [USE_TO_IDX[u] for u in parcel.allowed_uses]
            repaired[i] = np.random.choice(allowed_indices)
    
    return repaired


def get_plan_summary(plan: np.ndarray, parcels: List[Parcel]) -> Dict:
    """Generate human-readable summary of a plan.
    
    Returns:
        Dict with land use counts, areas, percentages
    """
    total_area = sum(p.area for p in parcels)
    use_counts = {use: 0 for use in LAND_USES}
    use_areas = {use: 0.0 for use in LAND_USES}
    
    for use_idx, parcel in zip(plan, parcels):
        use = IDX_TO_USE[use_idx]
        use_counts[use] += 1
        use_areas[use] += parcel.area
    
    summary = {
        "total_parcels": len(parcels),
        "total_area": total_area,
        "by_use": {}
    }
    
    for use in LAND_USES:
        area = use_areas[use]
        count = use_counts[use]
        summary["by_use"][use] = {
            "count": count,
            "area": area,
            "percent_parcels": 100 * count / len(parcels) if parcels else 0,
            "percent_area": 100 * area / total_area if total_area > 0 else 0
        }
    
    return summary


def objective_names() -> List[str]:
    """Return list of objective names for reporting."""
    return ["risk_penalty", "zoning_violations", "fragmentation", "green_deviation"]


def normalize_objectives(
    objectives: np.ndarray,
    reference_point: Optional[np.ndarray] = None
) -> np.ndarray:
    """Normalize objectives to [0, 1] range for visualization/comparison.
    
    Args:
        objectives: Array of shape (n_solutions, n_objectives)
        reference_point: Optional reference for normalization
        
    Returns:
        Normalized objectives
    """
    min_vals = objectives.min(axis=0)
    max_vals = objectives.max(axis=0)
    
    # Avoid division by zero
    ranges = max_vals - min_vals
    ranges[ranges == 0] = 1.0
    
    normalized = (objectives - min_vals) / ranges
    
    return normalized
