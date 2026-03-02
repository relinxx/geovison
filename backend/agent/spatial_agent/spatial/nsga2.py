"""NSGA-II engine for integer-encoded land-use optimization."""

from __future__ import annotations

import logging
import math
import random
import time
from collections.abc import Callable, Iterable
from typing import Any

from .config import NSGA2Config
from .types import Chromosome, Individual, ObjectiveFunction, OptimizationContext

logger = logging.getLogger(__name__)


class NSGA2:
    """Minimal, typed NSGA-II implementation for integer chromosome search."""

    def __init__(
        self,
        config: NSGA2Config,
        context: OptimizationContext,
        objectives: Iterable[ObjectiveFunction],
        progress_callback: Callable[[dict[str, Any]], None] | None = None,
        progress_every_generations: int = 10,
    ) -> None:
        self.config = config
        self.context = context
        self.objectives = tuple(objectives)
        if not self.objectives:
            raise ValueError("At least one objective function is required")
        self._progress_callback = progress_callback
        self._progress_every_generations = max(1, int(progress_every_generations))

        self._rng = random.Random(self.config.random_seed)
        self._use_count = len(self.context.land_use_labels)

        default_allowed = tuple(range(self._use_count))
        self._allowed_codes_by_gene: tuple[tuple[int, ...], ...] = tuple(
            parcel.allowed_use_codes or default_allowed
            for parcel in self.context.parcels
        )
        self._last_offspring_stats: dict[str, int] = {}
        self._last_survivor_stats: dict[str, Any] = {}

        logger.debug(
            "NSGA2 initialized | parcels=%d | use_count=%d | objective_count=%d | population_size=%d | generations=%d | seed=%s",
            len(self.context.parcels),
            self._use_count,
            len(self.objectives),
            self.config.population_size,
            self.config.generations,
            self.config.random_seed,
        )

    def evolve(self) -> list[Individual]:
        """Run NSGA-II and return the final ranked population."""
        started_at = time.perf_counter()
        logger.debug("NSGA2 evolve started")
        self._emit_progress(
            {
                "stage": "nsga2_started",
                "generation": 0,
                "total_generations": self.config.generations,
                "elapsed_seconds": 0.0,
                "population_size": self.config.population_size,
            }
        )

        population = self._initialize_population()
        self._evaluate_population(population)
        self._rank_population(population)
        logger.debug(
            "Initial population prepared | size=%d | objective_ranges=%s",
            len(population),
            self._objective_ranges(population),
        )

        self._emit_progress(
            {
                "stage": "nsga2_initialized",
                "generation": 0,
                "total_generations": self.config.generations,
                "elapsed_seconds": time.perf_counter() - started_at,
                "population_size": len(population),
            }
        )

        for generation_index in range(self.config.generations):
            generation = generation_index + 1
            logger.debug("Generation %d started | current_population=%d", generation, len(population))
            offspring = self._create_offspring(population)
            self._evaluate_population(offspring)
            combined = population + offspring
            population = self._select_survivors(combined)
            logger.debug(
                "Generation %d completed | offspring=%d | offspring_stats=%s | survivor_stats=%s | objective_ranges=%s",
                generation,
                len(offspring),
                self._last_offspring_stats,
                self._last_survivor_stats,
                self._objective_ranges(population),
            )

            if (
                generation == 1
                or generation == self.config.generations
                or generation % self._progress_every_generations == 0
            ):
                elapsed = time.perf_counter() - started_at
                self._emit_progress(
                    {
                        "stage": "nsga2_generation",
                        "generation": generation,
                        "total_generations": self.config.generations,
                        "progress_ratio": generation / float(self.config.generations),
                        "elapsed_seconds": elapsed,
                    }
                )

        self._rank_population(population)
        logger.debug(
            "NSGA2 final ranking complete | population=%d | front0_count=%d",
            len(population),
            sum(1 for individual in population if individual.rank == 0),
        )
        self._emit_progress(
            {
                "stage": "nsga2_completed",
                "generation": self.config.generations,
                "total_generations": self.config.generations,
                "elapsed_seconds": time.perf_counter() - started_at,
                "population_size": len(population),
            }
        )
        return self._sort_population(population)

    def _emit_progress(self, event: dict[str, Any]) -> None:
        logger.debug(
            "Progress event emitted | stage=%s | generation=%s | elapsed_seconds=%s",
            event.get("stage"),
            event.get("generation"),
            event.get("elapsed_seconds"),
        )
        if self._progress_callback is None:
            return
        try:
            self._progress_callback(event)
        except Exception:
            logger.debug(
                "Progress callback failed and was ignored | stage=%s",
                event.get("stage"),
                exc_info=True,
            )
            return

    def _initialize_population(self) -> list[Individual]:
        population = [
            Individual(chromosome=self._random_chromosome())
            for _ in range(self.config.population_size)
        ]
        logger.debug(
            "Population initialized | size=%d | chromosome_length=%d",
            len(population),
            len(population[0].chromosome) if population else 0,
        )
        return population

    def _random_chromosome(self) -> Chromosome:
        genes = [self._rng.choice(allowed_codes) for allowed_codes in self._allowed_codes_by_gene]
        return tuple(genes)

    def _evaluate_population(self, population: list[Individual]) -> None:
        if not population:
            logger.debug("Population evaluation skipped | reason=empty_population")
            return

        logger.debug("Population evaluation started | population_size=%d", len(population))
        for index, individual in enumerate(population):
            objective_values: list[float] = []
            for objective in self.objectives:
                try:
                    objective_values.append(float(objective(individual.chromosome, self.context)))
                except Exception:
                    logger.exception(
                        "Objective evaluation failed | objective=%s | individual_index=%d | chromosome=%s",
                        getattr(objective, "__name__", str(objective)),
                        index,
                        individual.chromosome,
                    )
                    raise
            individual.objectives = tuple(objective_values)
            if index < 3:
                logger.debug(
                    "Objective sample | individual_index=%d | objectives=%s",
                    index,
                    individual.objectives,
                )
        logger.debug("Population evaluation completed | objective_ranges=%s", self._objective_ranges(population))

    def _rank_population(self, population: list[Individual]) -> list[list[Individual]]:
        fronts = self._fast_non_dominated_sort(population)
        for rank, front in enumerate(fronts):
            for individual in front:
                individual.rank = rank
            self._assign_crowding_distance(front)
        logger.debug(
            "Population ranking completed | front_count=%d | front_sizes=%s",
            len(fronts),
            tuple(len(front) for front in fronts),
        )
        return fronts

    def _fast_non_dominated_sort(self, population: list[Individual]) -> list[list[Individual]]:
        size = len(population)
        logger.debug("Non-dominated sort started | population_size=%d", size)
        dominated_by_count = [0] * size
        dominates_set: list[set[int]] = [set() for _ in range(size)]
        fronts: list[list[int]] = [[]]

        for left_idx in range(size):
            for right_idx in range(size):
                if left_idx == right_idx:
                    continue
                left = population[left_idx]
                right = population[right_idx]
                if self._dominates(left, right):
                    dominates_set[left_idx].add(right_idx)
                elif self._dominates(right, left):
                    dominated_by_count[left_idx] += 1

            if dominated_by_count[left_idx] == 0:
                fronts[0].append(left_idx)

        current_front = 0
        while current_front < len(fronts) and fronts[current_front]:
            next_front: list[int] = []
            for left_idx in fronts[current_front]:
                for right_idx in dominates_set[left_idx]:
                    dominated_by_count[right_idx] -= 1
                    if dominated_by_count[right_idx] == 0:
                        next_front.append(right_idx)
            if next_front:
                fronts.append(next_front)
            current_front += 1

        resolved_fronts = [[population[idx] for idx in front] for front in fronts if front]
        logger.debug(
            "Non-dominated sort completed | front_count=%d | front_sizes=%s",
            len(resolved_fronts),
            tuple(len(front) for front in resolved_fronts),
        )
        return resolved_fronts

    @staticmethod
    def _dominates(left: Individual, right: Individual) -> bool:
        no_worse = all(left_value <= right_value for left_value, right_value in zip(left.objectives, right.objectives))
        strictly_better = any(left_value < right_value for left_value, right_value in zip(left.objectives, right.objectives))
        return no_worse and strictly_better

    def _assign_crowding_distance(self, front: list[Individual]) -> None:
        if not front:
            return

        for individual in front:
            individual.crowding_distance = 0.0

        if len(front) <= 2:
            for individual in front:
                individual.crowding_distance = math.inf
            return

        objective_count = len(front[0].objectives)
        for objective_idx in range(objective_count):
            front.sort(key=lambda candidate: candidate.objectives[objective_idx])
            front[0].crowding_distance = math.inf
            front[-1].crowding_distance = math.inf

            min_value = front[0].objectives[objective_idx]
            max_value = front[-1].objectives[objective_idx]
            span = max_value - min_value
            if span == 0.0:
                continue

            for candidate_idx in range(1, len(front) - 1):
                candidate = front[candidate_idx]
                if math.isinf(candidate.crowding_distance):
                    continue
                previous_value = front[candidate_idx - 1].objectives[objective_idx]
                next_value = front[candidate_idx + 1].objectives[objective_idx]
                candidate.crowding_distance += (next_value - previous_value) / span

    def _create_offspring(self, population: list[Individual]) -> list[Individual]:
        offspring: list[Individual] = []
        crossover_events = 0
        mutation_gene_changes = 0
        repair_gene_changes = 0
        mating_rounds = 0
        while len(offspring) < self.config.population_size:
            mating_rounds += 1
            parent_a = self._tournament_select(population)
            parent_b = self._tournament_select(population)

            child_a, child_b = self._crossover(parent_a.chromosome, parent_b.chromosome)
            if child_a != parent_a.chromosome or child_b != parent_b.chromosome:
                crossover_events += 1

            mutated_a = self._mutate(child_a)
            mutated_b = self._mutate(child_b)
            mutation_gene_changes += self._count_gene_changes(child_a, mutated_a)
            mutation_gene_changes += self._count_gene_changes(child_b, mutated_b)

            repaired_a = self._repair_chromosome(mutated_a)
            repaired_b = self._repair_chromosome(mutated_b)
            repair_gene_changes += self._count_gene_changes(mutated_a, repaired_a)
            repair_gene_changes += self._count_gene_changes(mutated_b, repaired_b)

            offspring.append(Individual(chromosome=repaired_a))
            if len(offspring) < self.config.population_size:
                offspring.append(Individual(chromosome=repaired_b))

        self._last_offspring_stats = {
            "offspring_size": len(offspring),
            "mating_rounds": mating_rounds,
            "crossover_events": crossover_events,
            "mutation_gene_changes": mutation_gene_changes,
            "repair_gene_changes": repair_gene_changes,
        }
        return offspring

    def _tournament_select(self, population: list[Individual]) -> Individual:
        participants = [
            self._rng.choice(population)
            for _ in range(self.config.tournament_size)
        ]
        winner = participants[0]
        for contender in participants[1:]:
            winner = self._better_individual(winner, contender)
        return winner

    def _better_individual(self, left: Individual, right: Individual) -> Individual:
        if left.rank != right.rank:
            return left if left.rank < right.rank else right
        if left.crowding_distance != right.crowding_distance:
            return left if left.crowding_distance > right.crowding_distance else right
        return left if self._rng.random() < 0.5 else right

    def _crossover(self, left: Chromosome, right: Chromosome) -> tuple[Chromosome, Chromosome]:
        if len(left) < 2 or self._rng.random() > self.config.crossover_rate:
            return left, right

        split = self._rng.randint(1, len(left) - 1)
        child_a = left[:split] + right[split:]
        child_b = right[:split] + left[split:]
        return child_a, child_b

    def _mutate(self, chromosome: Chromosome) -> Chromosome:
        genes = list(chromosome)
        for gene_idx, current_gene in enumerate(genes):
            if self._rng.random() > self.config.mutation_rate:
                continue

            allowed_codes = self._allowed_codes_by_gene[gene_idx]
            if len(allowed_codes) == 1:
                genes[gene_idx] = allowed_codes[0]
                continue

            candidate_codes = [code for code in allowed_codes if code != current_gene]
            genes[gene_idx] = self._rng.choice(candidate_codes or list(allowed_codes))

        return tuple(genes)

    def _repair_chromosome(self, chromosome: Chromosome) -> Chromosome:
        repaired = list(chromosome)
        for gene_idx, gene in enumerate(chromosome):
            allowed_codes = self._allowed_codes_by_gene[gene_idx]
            if gene not in allowed_codes:
                repaired[gene_idx] = self._rng.choice(allowed_codes)
        return tuple(repaired)

    def _select_survivors(self, combined_population: list[Individual]) -> list[Individual]:
        fronts = self._rank_population(combined_population)
        survivors: list[Individual] = []

        for front in fronts:
            if len(survivors) + len(front) <= self.config.population_size:
                survivors.extend(front)
                continue

            remaining_slots = self.config.population_size - len(survivors)
            ranked_front = sorted(front, key=lambda candidate: candidate.crowding_distance, reverse=True)
            survivors.extend(ranked_front[:remaining_slots])
            break

        self._last_survivor_stats = {
            "combined_population": len(combined_population),
            "survivor_count": len(survivors),
            "front_count": len(fronts),
            "front_sizes": tuple(len(front) for front in fronts),
        }
        return survivors

    @staticmethod
    def _sort_population(population: list[Individual]) -> list[Individual]:
        return sorted(
            population,
            key=lambda individual: (
                individual.rank,
                -individual.crowding_distance,
                individual.objectives,
            ),
        )

    @staticmethod
    def _count_gene_changes(left: Chromosome, right: Chromosome) -> int:
        return sum(1 for left_gene, right_gene in zip(left, right) if left_gene != right_gene)

    @staticmethod
    def _objective_ranges(population: list[Individual]) -> tuple[tuple[float, float], ...]:
        if not population or not population[0].objectives:
            return tuple()

        objective_count = len(population[0].objectives)
        ranges: list[tuple[float, float]] = []
        for objective_idx in range(objective_count):
            values = [candidate.objectives[objective_idx] for candidate in population]
            ranges.append((min(values), max(values)))
        return tuple(ranges)
