from __future__ import annotations

import unittest

from ._helpers import BACKEND_DIR, make_sample_context  # noqa: F401

from agent.spatial_agent.spatial.objectives import (
    environmental_risk_exposure,
    fragmentation_penalty,
    make_land_use_balance_penalty,
    mean_suitability_loss,
    zoning_violation_penalty,
)


class TestObjectives(unittest.TestCase):
    def setUp(self) -> None:
        self.context = make_sample_context()
        self.chromosome = (0, 3, 1)  # residential, green, commercial

    def test_mean_suitability_loss(self) -> None:
        # (0.9 + 0.9 + 0.7) / 3 = 0.833333...
        value = mean_suitability_loss(self.chromosome, self.context)
        self.assertAlmostEqual(value, -(2.5 / 3.0), places=6)

    def test_environmental_risk_exposure(self) -> None:
        # (0.2*1.0 + 0.8*0.2 + 0.5*0.8) / 3 = 0.253333...
        value = environmental_risk_exposure(self.chromosome, self.context)
        self.assertAlmostEqual(value, 0.2533333333, places=6)

    def test_zoning_violation_penalty(self) -> None:
        valid = zoning_violation_penalty(self.chromosome, self.context)
        self.assertEqual(valid, 0.0)

        invalid = zoning_violation_penalty((2, 0, 1), self.context)
        self.assertAlmostEqual(invalid, 2.0 / 3.0, places=6)

    def test_fragmentation_penalty(self) -> None:
        # adjacency edges are (0,1), (1,2) and both differ here => 1.0
        value = fragmentation_penalty(self.chromosome, self.context)
        self.assertEqual(value, 1.0)

    def test_land_use_balance_penalty_factory(self) -> None:
        objective = make_land_use_balance_penalty(
            {"residential": 0.5, "green": 0.5}
        )
        value = objective(self.chromosome, self.context)
        self.assertAlmostEqual(value, 2.0 / 3.0, places=6)


if __name__ == "__main__":
    unittest.main()
