"""Unit tests for spatial land-use optimization modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'spatial'))

import pytest
import numpy as np
from shapely.geometry import Polygon, shape

from spatial.geo import Parcel, parse_parcels, build_adjacency, USE_TO_IDX, LAND_USES
from spatial.objectives import (
    risk_penalty,
    zoning_violations,
    fragmentation,
    green_fraction_deviation,
    evaluate_objectives,
    repair_plan,
    get_plan_summary
)
from spatial.nsga2 import (
    Individual,
    fast_non_dominated_sort,
    crowding_distance_assignment,
    tournament_selection,
    uniform_crossover,
    mutate,
    create_initial_population,
    NSGA2Optimizer
)


class TestGeo:
    """Tests for spatial.geo module."""
    
    def test_parse_parcels_basic(self):
        """Test basic parcel parsing."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "id": "parcel_1",
                        "risk_score": 0.5,
                        "allowed_uses": ["residential", "green"]
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-117.0, 32.0],
                            [-117.0, 32.01],
                            [-116.99, 32.01],
                            [-116.99, 32.0],
                            [-117.0, 32.0]
                        ]]
                    }
                }
            ]
        }
        
        parcels = parse_parcels(geojson)
        assert len(parcels) == 1
        assert parcels[0].id == "parcel_1"
        assert parcels[0].risk_score == 0.5
        assert parcels[0].allowed_uses == ["residential", "green"]
        assert parcels[0].geometry.is_valid
    
    def test_parse_parcels_missing_risk(self):
        """Test parcel parsing with missing risk_score (should use default)."""
        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"apn": "12345"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-117.0, 32.0],
                            [-117.0, 32.01],
                            [-116.99, 32.01],
                            [-116.99, 32.0],
                            [-117.0, 32.0]
                        ]]
                    }
                }
            ]
        }
        
        parcels = parse_parcels(geojson)
        assert len(parcels) == 1
        assert parcels[0].risk_score == 0.5  # Default value
    
    def test_parse_parcels_empty(self):
        """Test parsing empty feature collection raises error."""
        geojson = {
            "type": "FeatureCollection",
            "features": []
        }
        
        with pytest.raises(ValueError):
            parse_parcels(geojson)
    
    def test_build_adjacency(self):
        """Test adjacency building for adjacent parcels."""
        # Create two adjacent squares
        parcels = [
            Parcel(
                parcel_id="p1",
                geometry=Polygon([
                    [-117.0, 32.0],
                    [-117.0, 32.01],
                    [-116.99, 32.01],
                    [-116.99, 32.0],
                    [-117.0, 32.0]
                ])
            ),
            Parcel(
                parcel_id="p2",
                geometry=Polygon([
                    [-116.99, 32.0],
                    [-116.99, 32.01],
                    [-116.98, 32.01],
                    [-116.98, 32.0],
                    [-116.99, 32.0]
                ])
            ),
            Parcel(
                parcel_id="p3",
                geometry=Polygon([
                    [-117.0, 32.02],
                    [-117.0, 32.03],
                    [-116.99, 32.03],
                    [-116.99, 32.02],
                    [-117.0, 32.02]
                ])
            )
        ]
        
        adjacency = build_adjacency(parcels)
        
        # p1 and p2 should be adjacent (share boundary)
        assert 1 in adjacency[0], "p1 should be adjacent to p2"
        assert 0 in adjacency[1], "p2 should be adjacent to p1"
        
        # p3 should not be adjacent to p1 or p2 (separated vertically)
        assert 2 not in adjacency[0], "p1 should not be adjacent to p3"
        assert 2 not in adjacency[1], "p2 should not be adjacent to p3"


class TestObjectives:
    """Tests for spatial.objectives module."""
    
    @pytest.fixture
    def sample_parcels(self):
        """Create sample parcels for testing."""
        return [
            Parcel(
                parcel_id="p1",
                geometry=Polygon([[-117.0, 32.0], [-117.0, 32.01], [-116.99, 32.01], [-116.99, 32.0], [-117.0, 32.0]]),
                area=1000.0,
                risk_score=0.3,
                allowed_uses=["residential", "green"]
            ),
            Parcel(
                parcel_id="p2",
                geometry=Polygon([[-116.99, 32.0], [-116.99, 32.01], [-116.98, 32.01], [-116.98, 32.0], [-116.99, 32.0]]),
                area=1000.0,
                risk_score=0.7,
                allowed_uses=["industrial"]
            ),
            Parcel(
                parcel_id="p3",
                geometry=Polygon([[-117.0, 32.01], [-117.0, 32.02], [-116.99, 32.02], [-116.99, 32.01], [-117.0, 32.01]]),
                area=1000.0,
                risk_score=0.5,
                allowed_uses=LAND_USES.copy()
            )
        ]
    
    @pytest.fixture
    def sample_adjacency(self, sample_parcels):
        """Build adjacency for sample parcels."""
        return build_adjacency(sample_parcels)
    
    def test_risk_penalty(self, sample_parcels):
        """Test risk penalty calculation."""
        # Plan: residential, industrial, green
        plan = np.array([
            USE_TO_IDX["residential"],  # built, risk=0.3, area=1000
            USE_TO_IDX["industrial"],   # built, risk=0.7, area=1000
            USE_TO_IDX["green"]         # not built, no penalty
        ])
        
        penalty = risk_penalty(plan, sample_parcels)
        expected = (0.3 * 1000) + (0.7 * 1000)  # 1000 total
        assert abs(penalty - expected) < 0.1, f"Expected {expected}, got {penalty}"
    
    def test_zoning_violations(self, sample_parcels):
        """Test zoning violations counting."""
        # Plan: residential (allowed), industrial (allowed), residential (allowed - p3 allows all)
        plan = np.array([
            USE_TO_IDX["residential"],  # allowed for p1
            USE_TO_IDX["industrial"],   # allowed for p2
            USE_TO_IDX["residential"]   # allowed for p3
        ])
        
        violations = zoning_violations(plan, sample_parcels)
        assert violations == 0, "Should have no violations"
        
        # Plan: industrial on p1 (not allowed)
        plan[0] = USE_TO_IDX["industrial"]
        violations = zoning_violations(plan, sample_parcels)
        assert violations == 1, "Should have 1 violation"
    
    def test_fragmentation(self, sample_parcels, sample_adjacency):
        """Test fragmentation calculation."""
        # All same use = no fragmentation
        plan = np.array([
            USE_TO_IDX["residential"],
            USE_TO_IDX["residential"],
            USE_TO_IDX["residential"]
        ])
        
        frag = fragmentation(plan, sample_parcels, sample_adjacency)
        assert frag == 0, "All same use should have no fragmentation"
        
        # Different uses = fragmentation
        plan[1] = USE_TO_IDX["industrial"]
        frag = fragmentation(plan, sample_parcels, sample_adjacency)
        assert frag > 0, "Different uses should have fragmentation"
    
    def test_green_fraction_deviation(self, sample_parcels):
        """Test green fraction deviation calculation."""
        # Plan: 1 green out of 3 parcels (33.3%)
        plan = np.array([
            USE_TO_IDX["residential"],
            USE_TO_IDX["residential"],
            USE_TO_IDX["green"]
        ])
        
        # Target 30%, actual 33.3% - deviation should be ~0.033
        deviation = green_fraction_deviation(plan, sample_parcels, target_green_fraction=0.3)
        assert abs(deviation - 0.033) < 0.01, f"Expected ~0.033, got {deviation}"
    
    def test_repair_plan(self, sample_parcels):
        """Test plan repair for zoning violations."""
        # Plan with violation: industrial on p1 (only allows residential, green)
        plan = np.array([
            USE_TO_IDX["industrial"],   # violation
            USE_TO_IDX["industrial"],   # allowed
            USE_TO_IDX["residential"]   # allowed
        ])
        
        # Verify violation exists
        assert zoning_violations(plan, sample_parcels) == 1
        
        # Repair
        repaired = repair_plan(plan, sample_parcels)
        
        # Verify no violations after repair
        assert zoning_violations(repaired, sample_parcels) == 0
        
        # Verify repaired use is allowed
        assert repaired[0] in [USE_TO_IDX["residential"], USE_TO_IDX["green"]]


class TestNSGA2:
    """Tests for spatial.nsga2 module."""
    
    def test_individual_dominates(self):
        """Test dominance check."""
        ind1 = Individual(np.array([0, 1, 2]))
        ind1.objectives = np.array([1.0, 2.0, 3.0])
        
        ind2 = Individual(np.array([0, 1, 2]))
        ind2.objectives = np.array([2.0, 3.0, 4.0])  # Worse in all
        
        ind3 = Individual(np.array([0, 1, 2]))
        ind3.objectives = np.array([0.5, 2.5, 3.5])  # Better in first, worse in others
        
        assert ind1.dominates(ind2), "ind1 should dominate ind2"
        assert not ind2.dominates(ind1), "ind2 should not dominate ind1"
        assert not ind1.dominates(ind3), "Neither should dominate (trade-off)"
        assert not ind3.dominates(ind1), "Neither should dominate (trade-off)"
    
    def test_non_dominated_sort(self):
        """Test fast non-dominated sorting."""
        pop = [
            Individual(np.array([0])),  # Front 0 (best)
            Individual(np.array([1])),  # Front 0
            Individual(np.array([2])),  # Front 1 (dominated by above)
        ]
        
        # Set objectives
        pop[0].objectives = np.array([0.0, 0.0])  # Best
        pop[1].objectives = np.array([0.0, 1.0])  # Best
        pop[2].objectives = np.array([2.0, 2.0])  # Dominated
        
        fronts = fast_non_dominated_sort(pop)
        
        assert len(fronts) >= 1, "Should have at least one front"
        assert 0 in fronts[0], "Best individual should be in front 0"
        assert 1 in fronts[0], "Second best should be in front 0"
    
    def test_crowding_distance(self):
        """Test crowding distance assignment."""
        pop = [
            Individual(np.array([0])),
            Individual(np.array([1])),
            Individual(np.array([2])),
        ]
        
        for i, ind in enumerate(pop):
            ind.objectives = np.array([float(i), 0.0])
        
        front = [0, 1, 2]
        crowding_distance_assignment(front, pop)
        
        # Boundary individuals should have infinite distance
        assert pop[0].crowding_distance == float('inf'), "Boundary should have inf distance"
        assert pop[2].crowding_distance == float('inf'), "Boundary should have inf distance"
        
        # Middle should have finite distance
        assert pop[1].crowding_distance < float('inf'), "Middle should have finite distance"
    
    def test_tournament_selection(self):
        """Test tournament selection."""
        pop = [
            Individual(np.array([0])),
            Individual(np.array([1])),
        ]
        
        pop[0].objectives = np.array([0.0, 0.0])
        pop[0].rank = 0
        pop[0].crowding_distance = 1.0
        
        pop[1].objectives = np.array([1.0, 1.0])
        pop[1].rank = 1
        pop[1].crowding_distance = 0.5
        
        # Selection should prefer rank 0
        winner = tournament_selection(pop, tournament_size=2)
        assert isinstance(winner, Individual), "Should return an Individual"
    
    def test_uniform_crossover(self):
        """Test uniform crossover."""
        parent1 = Individual(np.array([0, 0, 0, 0]))
        parent2 = Individual(np.array([1, 1, 1, 1]))
        
        child1, child2 = uniform_crossover(parent1, parent2, crossover_rate=1.0)
        
        # Children should be mix of parents
        assert len(child1.chromosome) == 4
        assert len(child2.chromosome) == 4
        
        # With uniform crossover, children should have mix of 0s and 1s
        assert set(child1.chromosome).issubset({0, 1})
        assert set(child2.chromosome).issubset({0, 1})
    
    def test_mutate(self):
        """Test mutation."""
        ind = Individual(np.array([0, 0, 0]))
        
        # Allowed uses: all parcels can use 0 or 1
        allowed_uses = [[0, 1], [0, 1], [0, 1]]
        
        original = ind.chromosome.copy()
        mutate(ind, allowed_uses, mutation_rate=1.0)  # Force mutation
        
        # Should have changed
        assert not np.array_equal(ind.chromosome, original), "Should have mutated"
        
        # Should still be valid
        assert all(g in [0, 1] for g in ind.chromosome), "Should only have allowed values"
    
    def test_create_initial_population(self):
        """Test initial population creation."""
        allowed_uses = [[0, 1], [0, 1, 2]]
        pop = create_initial_population(10, 2, allowed_uses, seed=42)
        
        assert len(pop) == 10, "Should create 10 individuals"
        
        for ind in pop:
            assert len(ind.chromosome) == 2, "Each should have 2 genes"
            assert ind.chromosome[0] in [0, 1], "First gene should be allowed"
            assert ind.chromosome[1] in [0, 1, 2], "Second gene should be allowed"


class TestIntegration:
    """Integration tests for the full optimization pipeline."""
    
    def test_end_to_end_small(self):
        """Test end-to-end with small problem."""
        # Create 4 parcels
        parcels = [
            Parcel(
                parcel_id=f"p{i}",
                geometry=Polygon([
                    [-117.0 + i*0.01, 32.0],
                    [-117.0 + i*0.01, 32.01],
                    [-116.99 + i*0.01, 32.01],
                    [-116.99 + i*0.01, 32.0],
                    [-117.0 + i*0.01, 32.0]
                ]),
                area=1000.0,
                risk_score=0.5,
                allowed_uses=LAND_USES.copy()
            )
            for i in range(4)
        ]
        
        # Build adjacency
        adjacency = build_adjacency(parcels)
        
        # Create optimizer
        optimizer = NSGA2Optimizer(
            pop_size=20,
            generations=10,
            seed=42
        )
        
        # Allowed uses per parcel
        allowed_uses_per_parcel = [list(range(len(LAND_USES))) for _ in parcels]
        
        # Evaluate function
        def evaluate(chromosome):
            return evaluate_objectives(chromosome, parcels, adjacency, target_green_fraction=0.3)
        
        # Run optimization
        pop = optimizer.optimize(
            num_parcels=len(parcels),
            allowed_uses_per_parcel=allowed_uses_per_parcel,
            evaluate_fn=evaluate
        )
        
        # Check results
        pareto = optimizer.get_pareto_front()
        assert len(pareto) > 0, "Should have Pareto front"
        assert len(pareto) <= 20, "Pareto front should not exceed pop size"
        
        # Check that objectives are set
        for ind in pareto:
            assert ind.objectives is not None
            assert len(ind.objectives) == 4  # 4 objectives
    
    def test_reproducibility(self):
        """Test that same seed produces same results."""
        def run(seed):
            parcels = [
                Parcel(
                    parcel_id=f"p{i}",
                    geometry=Polygon([
                        [-117.0 + i*0.01, 32.0],
                        [-117.0 + i*0.01, 32.01],
                        [-116.99 + i*0.01, 32.01],
                        [-116.99 + i*0.01, 32.0],
                        [-117.0 + i*0.01, 32.0]
                    ]),
                    area=1000.0,
                    risk_score=0.5,
                    allowed_uses=LAND_USES.copy()
                )
                for i in range(4)
            ]
            
            adjacency = build_adjacency(parcels)
            allowed_uses_per_parcel = [list(range(len(LAND_USES))) for _ in parcels]
            
            optimizer = NSGA2Optimizer(
                pop_size=10,
                generations=5,
                seed=seed
            )
            
            def evaluate(chromosome):
                return evaluate_objectives(chromosome, parcels, adjacency, target_green_fraction=0.3)
            
            optimizer.optimize(
                num_parcels=len(parcels),
                allowed_uses_per_parcel=allowed_uses_per_parcel,
                evaluate_fn=evaluate
            )
            
            pareto = optimizer.get_pareto_front()
            # Return first chromosome of first individual
            return pareto[0].chromosome.tolist() if pareto else None
        
        result1 = run(42)
        result2 = run(42)
        result3 = run(123)
        
        assert result1 == result2, "Same seed should produce same results"
        assert result1 != result3, "Different seeds should produce different results"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
