"""NSGA-II (Non-dominated Sorting Genetic Algorithm II) implementation.

Lightweight, pure-Python/NumPy implementation for land-use optimization.
No external MOEA library dependencies.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List, Optional, Set, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class Individual:
    """Represents a solution (chromosome) in the population.
    
    Attributes:
        chromosome: Array of land use indices (length N)
        objectives: Array of objective values (length M)
        rank: Non-domination rank (lower is better)
        crowding_distance: Distance metric for diversity (higher is better)
        dominated_count: Number of solutions dominating this individual
        dominated_set: Set of solutions this individual dominates
    """
    
    def __init__(self, chromosome: np.ndarray):
        self.chromosome = chromosome.copy()
        self.objectives: Optional[np.ndarray] = None
        self.rank: int = -1
        self.crowding_distance: float = 0.0
        self.dominated_count: int = 0
        self.dominated_set: Set[int] = set()
        self._id: int = id(self)  # Unique identifier
    
    def __repr__(self) -> str:
        return f"Individual(rank={self.rank}, objectives={self.objectives})"
    
    def dominates(self, other: 'Individual') -> bool:
        """Check if this individual dominates another.
        
        Dominance: all objectives are <= and at least one is <.
        """
        if self.objectives is None or other.objectives is None:
            raise ValueError("Objectives must be evaluated before dominance check")
        
        strictly_better_all = np.all(self.objectives < other.objectives)
        return bool(strictly_better_all)


def fast_non_dominated_sort(population: List[Individual]) -> List[List[int]]:
    """Perform fast non-dominated sorting on population.
    
    Returns list of fronts, where each front is a list of indices into population.
    Front 0 is the Pareto front (rank 1), Front 1 is rank 2, etc.
    
    Algorithm: O(MN^2) where M = num objectives, N = pop size
    """
    n = len(population)
    
    # Reset dominance info
    for i, ind in enumerate(population):
        ind.dominated_count = 0
        ind.dominated_set = set()
        ind.rank = -1
    
    # Compute dominance relationships
    fronts: List[List[int]] = [[]]
    
    for i in range(n):
        p = population[i]
        for j in range(i + 1, n):
            p, q = population[i], population[j]
            
            if p.dominates(q):
                p.dominated_set.add(j)
                q.dominated_count += 1
            elif q.dominates(p):
                q.dominated_set.add(i)
                p.dominated_count += 1
        
        # First front: solutions with no dominators
        if population[i].dominated_count == 0:
            population[i].rank = 0
            fronts[0].append(i)
    
    # Build subsequent fronts
    i = 0
    while len(fronts[i]) > 0:
        next_front: List[int] = []
        
        for p_idx in fronts[i]:
            p = population[p_idx]
            for q_idx in p.dominated_set:
                q = population[q_idx]
                q.dominated_count -= 1
                
                if q.dominated_count == 0:
                    q.rank = i + 1
                    next_front.append(q_idx)
        
        i += 1
        fronts.append(next_front)
    
    # Remove empty last front
    if len(fronts[-1]) == 0:
        fronts.pop()
    
    return fronts


def crowding_distance_assignment(front: List[int], population: List[Individual]) -> None:
    """Assign crowding distance to individuals in a front.
    
    Higher crowding distance = more diverse solution = preferred for selection.
    Boundary solutions (best in any objective) get infinite distance.
    """
    if len(front) <= 2:
        # Boundary solutions get infinite distance
        for idx in front:
            population[idx].crowding_distance = float('inf')
        return
    
    # Reset distances
    for idx in front:
        population[idx].crowding_distance = 0.0
    
    num_objectives = len(population[front[0]].objectives)
    
    for m in range(num_objectives):
        # Sort by objective m
        sorted_front = sorted(front, key=lambda idx: population[idx].objectives[m])
        
        # Boundary solutions get infinite distance
        population[sorted_front[0]].crowding_distance = float('inf')
        population[sorted_front[-1]].crowding_distance = float('inf')
        
        # Compute min and max for normalization
        f_min = population[sorted_front[0]].objectives[m]
        f_max = population[sorted_front[-1]].objectives[m]
        
        if f_max - f_min < 1e-10:
            continue  # All same value, skip
        
        # Intermediate solutions
        for i in range(1, len(sorted_front) - 1):
            idx = sorted_front[i]
            f_prev = population[sorted_front[i - 1]].objectives[m]
            f_next = population[sorted_front[i + 1]].objectives[m]
            
            population[idx].crowding_distance += (f_next - f_prev) / (f_max - f_min)


def tournament_selection(
    population: List[Individual],
    tournament_size: int = 2
) -> Individual:
    """Binary tournament selection based on rank and crowding distance.
    
    Selection criteria:
    1. Lower rank (better non-domination level) wins
    2. If same rank, higher crowding distance (more diverse) wins
    """
    # Randomly select tournament_size individuals
    contestants = np.random.choice(len(population), size=tournament_size, replace=False)
    
    winner_idx = contestants[0]
    
    for idx in contestants[1:]:
        p = population[idx]
        winner = population[winner_idx]
        
        if p.rank < winner.rank:
            winner_idx = idx
        elif p.rank == winner.rank:
            if p.crowding_distance > winner.crowding_distance:
                winner_idx = idx
    
    # Return a copy to avoid modifying original during crossover
    winner = population[winner_idx]
    return Individual(winner.chromosome)


def uniform_crossover(
    parent1: Individual,
    parent2: Individual,
    crossover_rate: float = 0.9
) -> Tuple[Individual, Individual]:
    """Perform uniform crossover between two parents.
    
    Each gene (parcel) has 50% chance of swapping between parents.
    """
    if np.random.random() > crossover_rate:
        # No crossover, return copies of parents
        return Individual(parent1.chromosome), Individual(parent2.chromosome)
    
    n = len(parent1.chromosome)
    mask = np.random.random(n) < 0.5
    
    child1_chrom = np.where(mask, parent2.chromosome, parent1.chromosome)
    child2_chrom = np.where(mask, parent1.chromosome, parent2.chromosome)
    
    return Individual(child1_chrom), Individual(child2_chrom)


def two_point_crossover(
    parent1: Individual,
    parent2: Individual,
    crossover_rate: float = 0.9
) -> Tuple[Individual, Individual]:
    """Perform two-point crossover between two parents."""
    if np.random.random() > crossover_rate:
        return Individual(parent1.chromosome), Individual(parent2.chromosome)
    
    n = len(parent1.chromosome)
    points = sorted(np.random.choice(n, size=2, replace=False))
    
    child1_chrom = parent1.chromosome.copy()
    child2_chrom = parent2.chromosome.copy()
    
    child1_chrom[points[0]:points[1]] = parent2.chromosome[points[0]:points[1]]
    child2_chrom[points[0]:points[1]] = parent1.chromosome[points[0]:points[1]]
    
    return Individual(child1_chrom), Individual(child2_chrom)


def mutate(
    individual: Individual,
    allowed_uses_per_parcel: List[List[int]],
    mutation_rate: float = 0.03
) -> None:
    """Mutate individual by flipping random parcels to allowed uses.
    
    Args:
        individual: Individual to mutate (modified in place)
        allowed_uses_per_parcel: List of allowed use indices for each parcel
        mutation_rate: Probability of mutating each parcel
    """
    n = len(individual.chromosome)
    
    for i in range(n):
        if np.random.random() < mutation_rate:
            # Mutate this parcel to a random allowed use
            allowed = allowed_uses_per_parcel[i]
            if len(allowed) > 1:
                # Choose different from current if possible
                current = individual.chromosome[i]
                other_uses = [u for u in allowed if u != current]
                if other_uses:
                    individual.chromosome[i] = np.random.choice(other_uses)


def create_initial_population(
    pop_size: int,
    num_parcels: int,
    allowed_uses_per_parcel: List[List[int]],
    seed: Optional[int] = None
) -> List[Individual]:
    """Create random initial population respecting allowed uses.
    
    Args:
        pop_size: Number of individuals
        num_parcels: Number of parcels (chromosome length)
        allowed_uses_per_parcel: List of allowed use indices for each parcel
        seed: Random seed for reproducibility
        
    Returns:
        List of Individual objects
    """
    if seed is not None:
        np.random.seed(seed)
    
    population = []
    
    for _ in range(pop_size):
        chromosome = np.zeros(num_parcels, dtype=int)
        
        for i in range(num_parcels):
            allowed = allowed_uses_per_parcel[i]
            chromosome[i] = np.random.choice(allowed)
        
        population.append(Individual(chromosome))
    
    return population


def environmental_selection(
    combined_population: List[Individual],
    pop_size: int
) -> List[Individual]:
    """Select next generation from combined parent+offspring population.
    
    Uses non-dominated sorting and crowding distance to select best pop_size
    individuals.
    """
    # Sort by rank and crowding distance
    sorted_pop = sorted(
        combined_population,
        key=lambda ind: (ind.rank, -ind.crowding_distance)
    )
    
    # Take first pop_size individuals
    return sorted_pop[:pop_size]


class NSGA2Optimizer:
    """High-level NSGA-II optimizer interface."""
    
    def __init__(
        self,
        pop_size: int = 100,
        generations: int = 100,
        mutation_rate: float = 0.03,
        crossover_rate: float = 0.9,
        crossover_type: str = "uniform",  # "uniform" or "two_point"
        seed: Optional[int] = None,
        n_jobs: int = 1
    ):
        self.pop_size = pop_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.crossover_type = crossover_type
        self.seed = seed
        self.n_jobs = max(1, int(n_jobs))
        
        self.population: List[Individual] = []
        self.best_objectives_history: List[np.ndarray] = []
    
    def optimize(
        self,
        num_parcels: int,
        allowed_uses_per_parcel: List[List[int]],
        evaluate_fn: Callable[[np.ndarray], np.ndarray],
        progress_callback: Optional[Callable[[int, int, np.ndarray], None]] = None
    ) -> List[Individual]:
        """Run NSGA-II optimization.
        
        Args:
            num_parcels: Number of parcels (chromosome length)
            allowed_uses_per_parcel: Allowed uses for each parcel
            evaluate_fn: Function that takes chromosome and returns objectives array
            progress_callback: Called each generation with (gen, total, best_objectives)
            
        Returns:
            Final population (Pareto front is population with rank 0)
        """
        if self.seed is not None:
            np.random.seed(self.seed)

        def eval_many(chromosomes: List[np.ndarray]) -> List[np.ndarray]:
            if self.n_jobs <= 1:
                return [evaluate_fn(c) for c in chromosomes]
            with ThreadPoolExecutor(max_workers=self.n_jobs) as ex:
                return list(ex.map(evaluate_fn, chromosomes))
        
        # Initialize population
        logger.info(f"Initializing population (size={self.pop_size})")
        self.population = create_initial_population(
            self.pop_size, num_parcels, allowed_uses_per_parcel, self.seed
        )
        
        # Evaluate initial population
        initial_objs = eval_many([ind.chromosome for ind in self.population])
        for ind, obj in zip(self.population, initial_objs):
            ind.objectives = obj
        
        # Evolution loop
        for gen in range(self.generations):
            # Non-dominated sorting and crowding distance
            fronts = fast_non_dominated_sort(self.population)
            for front in fronts:
                crowding_distance_assignment(front, self.population)
            
            # Create offspring through selection, crossover, mutation
            offspring: List[Individual] = []
            
            while len(offspring) < self.pop_size:
                # Tournament selection
                parent1 = tournament_selection(self.population)
                parent2 = tournament_selection(self.population)
                
                # Crossover
                if self.crossover_type == "uniform":
                    child1, child2 = uniform_crossover(parent1, parent2, self.crossover_rate)
                else:
                    child1, child2 = two_point_crossover(parent1, parent2, self.crossover_rate)
                
                # Mutation
                mutate(child1, allowed_uses_per_parcel, self.mutation_rate)
                mutate(child2, allowed_uses_per_parcel, self.mutation_rate)

                offspring.extend([child1, child2])

            # Trim offspring to pop_size (if odd number created extra)
            offspring = offspring[:self.pop_size]

            # Evaluate offspring (potentially in parallel)
            offspring_objs = eval_many([ind.chromosome for ind in offspring])
            for ind, obj in zip(offspring, offspring_objs):
                ind.objectives = obj
            
            # Environmental selection: combine parent + offspring, select best
            combined = self.population + offspring
            fronts = fast_non_dominated_sort(combined)
            for front in fronts:
                crowding_distance_assignment(front, combined)
            
            self.population = environmental_selection(combined, self.pop_size)
            
            # Track progress
            front0 = [ind for ind in self.population if ind.rank == 0]
            if front0:
                best_obj = np.array([ind.objectives for ind in front0]).min(axis=0)
                self.best_objectives_history.append(best_obj)
                
                if progress_callback:
                    progress_callback(gen + 1, self.generations, best_obj)
            
            if (gen + 1) % 10 == 0:
                logger.info(f"Generation {gen + 1}/{self.generations}, Front 0 size: {len(front0)}")
        
        # Final sorting
        fronts = fast_non_dominated_sort(self.population)
        for front in fronts:
            crowding_distance_assignment(front, self.population)
        
        logger.info(f"Optimization complete. Final Pareto front size: {len(fronts[0])}")
        
        return self.population
    
    def get_pareto_front(self) -> List[Individual]:
        """Get Pareto-optimal solutions (rank 0) from final population."""
        return [ind for ind in self.population if ind.rank == 0]
    
    def get_diverse_solutions(self, k: int) -> List[Individual]:
        """Select k diverse solutions from Pareto front using crowding distance."""
        pareto = self.get_pareto_front()
        
        if len(pareto) <= k:
            return pareto
        
        # Sort by crowding distance (descending)
        sorted_pareto = sorted(pareto, key=lambda ind: -ind.crowding_distance)
        
        return sorted_pareto[:k]


def dominates_vectorized(objectives: np.ndarray, i: int, j: int) -> bool:
    """Vectorized dominance check for two solutions in objective array."""
    return np.all(objectives[i] <= objectives[j]) and np.any(objectives[i] < objectives[j])
