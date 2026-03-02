"""High-level optimizer for land-use planning.

Coordinates NSGA-II optimization with progress tracking and result selection.
"""

import logging
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from spatial.geo import Parcel, build_adjacency, parse_parcels, LAND_USES
from spatial.objectives import (
    evaluate_objectives,
    get_plan_summary,
    objective_names,
    repair_plan,
    USE_TO_IDX,
    IDX_TO_USE,
)
from spatial.nsga2 import NSGA2Optimizer

logger = logging.getLogger(__name__)


class Plan:
    """Represents a land-use plan with chromosome, objectives, and metadata."""
    
    def __init__(
        self,
        plan_id: str,
        chromosome: np.ndarray,
        objectives: np.ndarray,
        parcels: List[Parcel],
        rank: int = 0,
        crowding_distance: float = 0.0
    ):
        self.plan_id = plan_id
        self.chromosome = chromosome
        self.objectives = objectives
        self.parcels = parcels
        self.rank = rank
        self.crowding_distance = crowding_distance
        
        # Cache KPIs
        self.kpis: Dict[str, Any] = self._compute_kpis()
    
    def _compute_kpis(self) -> Dict[str, Any]:
        """Compute KPIs from objectives."""
        obj_names = objective_names()
        return {
            obj_names[i]: float(self.objectives[i])
            for i in range(len(self.objectives))
        }
    
    def to_geojson(self) -> Dict[str, Any]:
        """Convert plan to GeoJSON FeatureCollection."""
        features = []
        
        for i, parcel in enumerate(self.parcels):
            use = IDX_TO_USE[self.chromosome[i]]
            feature = parcel.to_geojson_feature(plan_use=use)
            feature["properties"]["plan_id"] = self.plan_id
            feature["properties"]["kpis"] = self.kpis
            features.append(feature)
        
        summary = get_plan_summary(self.chromosome, self.parcels)
        
        return {
            "type": "FeatureCollection",
            "features": features,
            "properties": {
                "plan_id": self.plan_id,
                "kpis": self.kpis,
                "rank": self.rank,
                "crowding_distance": self.crowding_distance,
                "summary": summary
            }
        }


class LandUseOptimizer:
    """High-level interface for land-use optimization.
    
    Coordinates data loading, NSGA-II optimization, and result selection.
    """
    
    def __init__(
        self,
        parcels: List[Parcel],
        population_size: int = 50,
        generations: int = 50,
        mutation_rate: float = 0.03,
        crossover_rate: float = 0.9,
        crossover_type: str = "uniform",
        seed: Optional[int] = None,
        target_green_fraction: float = 0.3,
        strict_zoning: bool = False,
        n_jobs: int = 1
    ):
        """Initialize optimizer.
        
        Args:
            parcels: List of Parcel objects to optimize
            population_size: NSGA-II population size
            generations: Number of generations
            mutation_rate: Mutation probability per gene
            crossover_rate: Crossover probability
            crossover_type: "uniform" or "two_point"
            seed: Random seed for reproducibility
            target_green_fraction: Target green space percentage (0-1)
            strict_zoning: If True, repair zoning violations immediately
            n_jobs: Parallel evaluation jobs (1 = serial)
        """
        self.parcels = parcels
        self.num_parcels = len(parcels)
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.crossover_type = crossover_type
        self.seed = seed
        self.target_green_fraction = target_green_fraction
        self.strict_zoning = strict_zoning
        self.n_jobs = n_jobs
        
        # Build adjacency graph (cached)
        logger.info("Building adjacency graph...")
        start = time.time()
        self.adjacency = build_adjacency(parcels)
        logger.info(f"Adjacency built in {time.time() - start:.2f}s")
        
        # Pre-compute allowed uses as indices for each parcel
        self.allowed_uses_per_parcel: List[List[int]] = []
        for parcel in parcels:
            indices = [USE_TO_IDX[u] for u in parcel.allowed_uses if u in USE_TO_IDX]
            if not indices:
                # Fallback: all uses allowed
                indices = list(range(len(IDX_TO_USE)))
            self.allowed_uses_per_parcel.append(indices)
        
        # Progress tracking
        self.current_generation: int = 0
        self.best_objectives_history: List[np.ndarray] = []
        
        # Results
        self.plans: List[Plan] = []
        self.optimizer: Optional[NSGA2Optimizer] = None
    
    def _evaluate(self, chromosome: np.ndarray) -> np.ndarray:
        """Evaluate objectives for a chromosome.
        
        Args:
            chromosome: Array of land use indices
            
        Returns:
            Array of 4 objective values
        """
        # Repair if strict zoning
        if self.strict_zoning:
            chromosome = repair_plan(chromosome, self.parcels)
        
        return evaluate_objectives(
            chromosome,
            self.parcels,
            self.adjacency,
            self.target_green_fraction
        )
    
    def optimize(
        self,
        progress_callback: Optional[Callable[[int, int, Dict], None]] = None
    ) -> List[Plan]:
        """Run optimization and return plans.
        
        Args:
            progress_callback: Called each generation with (gen, total, info_dict)
            
        Returns:
            List of Plan objects (Pareto front)
        """
        logger.info(f"Starting optimization: {self.num_parcels} parcels, "
                   f"pop={self.population_size}, gen={self.generations}")
        
        start_time = time.time()
        
        # Create optimizer
        self.optimizer = NSGA2Optimizer(
            pop_size=self.population_size,
            generations=self.generations,
            mutation_rate=self.mutation_rate,
            crossover_rate=self.crossover_rate,
            crossover_type=self.crossover_type,
            seed=self.seed,
            n_jobs=self.n_jobs
        )
        
        # Define progress callback wrapper
        def on_progress(gen: int, total: int, best_obj: np.ndarray):
            self.current_generation = gen
            self.best_objectives_history.append(best_obj)
            
            if progress_callback:
                info = {
                    "best_risk": float(best_obj[0]),
                    "best_zoning": int(best_obj[1]),
                    "best_fragmentation": int(best_obj[2]),
                    "best_green_dev": float(best_obj[3]),
                    "elapsed_time": time.time() - start_time
                }
                progress_callback(gen, total, info)
        
        # Run optimization
        final_pop = self.optimizer.optimize(
            num_parcels=self.num_parcels,
            allowed_uses_per_parcel=self.allowed_uses_per_parcel,
            evaluate_fn=self._evaluate,
            progress_callback=on_progress
        )
        
        # Extract Pareto front
        pareto_front = self.optimizer.get_pareto_front()
        
        # Convert to Plan objects
        self.plans = []
        for i, ind in enumerate(pareto_front):
            plan = Plan(
                plan_id=f"plan_{i}",
                chromosome=ind.chromosome.copy(),
                objectives=ind.objectives.copy(),
                parcels=self.parcels,
                rank=ind.rank,
                crowding_distance=ind.crowding_distance
            )
            self.plans.append(plan)
        
        elapsed = time.time() - start_time
        logger.info(f"Optimization complete: {len(self.plans)} plans in {elapsed:.2f}s")
        
        return self.plans
    
    def select_k_diverse(self, k: int = 3) -> List[Plan]:
        """Select k diverse plans from Pareto front.
        
        Uses crowding distance to maximize diversity.
        
        Args:
            k: Number of plans to select
            
        Returns:
            List of selected Plan objects
        """
        if not self.plans:
            return []
        
        if len(self.plans) <= k:
            return self.plans
        
        # Sort by crowding distance (descending)
        sorted_plans = sorted(self.plans, key=lambda p: -p.crowding_distance)
        
        # Renumber selected plans
        selected = sorted_plans[:k]
        for i, plan in enumerate(selected):
            plan.plan_id = f"plan_{i}"
        
        return selected
    
    def get_best_plan(self, objective: str = "risk_penalty") -> Optional[Plan]:
        """Get best plan for a specific objective.
        
        Args:
            objective: Objective name to minimize
            
        Returns:
            Best Plan or None
        """
        if not self.plans:
            return None
        
        obj_names = objective_names()
        if objective not in obj_names:
            raise ValueError(f"Unknown objective: {objective}. Valid: {obj_names}")
        
        obj_idx = obj_names.index(objective)
        
        return min(self.plans, key=lambda p: p.objectives[obj_idx])
    
    def get_summary(self) -> Dict[str, Any]:
        """Get optimization summary statistics."""
        if not self.plans:
            return {"status": "not_run"}
        
        obj_names = objective_names()
        
        # Compute statistics across all plans
        objectives = np.array([p.objectives for p in self.plans])
        
        summary = {
            "num_parcels": self.num_parcels,
            "num_plans": len(self.plans),
            "population_size": self.population_size,
            "generations": self.generations,
            "target_green_fraction": self.target_green_fraction,
            "seed": self.seed,
            "objectives": {}
        }
        
        for i, name in enumerate(obj_names):
            values = objectives[:, i]
            summary["objectives"][name] = {
                "min": float(values.min()),
                "max": float(values.max()),
                "mean": float(values.mean()),
                "median": float(np.median(values))
            }
        
        return summary


def run_optimization(
    geojson: Dict[str, Any],
    population_size: int = 50,
    generations: int = 50,
    mutation_rate: float = 0.03,
    crossover_rate: float = 0.9,
    seed: Optional[int] = None,
    target_green_fraction: float = 0.3,
    strict_zoning: bool = False,
    n_jobs: int = 1,
    progress_callback: Optional[Callable[[int, int, Dict], None]] = None
) -> Tuple[List[Plan], Dict[str, Any]]:
    """Convenience function to run full optimization pipeline.
    
    Args:
        geojson: Input GeoJSON FeatureCollection
        population_size: NSGA-II population size
        generations: Number of generations
        mutation_rate: Mutation rate
        crossover_rate: Crossover rate
        seed: Random seed
        target_green_fraction: Target green percentage
        strict_zoning: Repair zoning violations
        n_jobs: Parallel jobs
        progress_callback: Progress callback
        
    Returns:
        Tuple of (list of plans, summary dict)
    """
    # Parse parcels
    parcels = parse_parcels(geojson)
    
    # Create optimizer
    optimizer = LandUseOptimizer(
        parcels=parcels,
        population_size=population_size,
        generations=generations,
        mutation_rate=mutation_rate,
        crossover_rate=crossover_rate,
        seed=seed,
        target_green_fraction=target_green_fraction,
        strict_zoning=strict_zoning,
        n_jobs=n_jobs
    )
    
    # Run optimization
    plans = optimizer.optimize(progress_callback=progress_callback)
    
    # Get summary
    summary = optimizer.get_summary()
    
    return plans, summary


def create_plan_from_chromosome(
    chromosome: np.ndarray,
    parcels: List[Parcel],
    plan_id: str = "plan_manual"
) -> Plan:
    """Create a Plan object from a chromosome (for testing/manual creation).
    
    Args:
        chromosome: Land use indices
        parcels: List of parcels
        plan_id: Plan identifier
        
    Returns:
        Plan object
    """
    adjacency = build_adjacency(parcels)
    objectives = evaluate_objectives(chromosome, parcels, adjacency)
    
    return Plan(
        plan_id=plan_id,
        chromosome=chromosome,
        objectives=objectives,
        parcels=parcels
    )
