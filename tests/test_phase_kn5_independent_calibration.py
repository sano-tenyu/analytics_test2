"""Independent checks of variance calculations with artificial designs only."""
import importlib.util
import json
from pathlib import Path
import unittest

import numpy as np


path = Path(__file__).resolve().parents[1] / "scripts" / "phase_kn5_independent_calibration.py"
spec = importlib.util.spec_from_file_location("kn5_synthetic_calibration", path)
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)


class CalibrationTests(unittest.TestCase):
    def test_cr2_matches_explicit_residual_projection(self):
        # Unequal cluster sizes and non-unit weights, with an intercept.
        x = np.array([-1., 0., .2, 1.4, -.3, .7, 1., -.4, .6])
        w = np.sqrt([1, 1, 3, 2, 1, 2, 1, 4, 1])
        design = np.column_stack((x, np.ones(len(x)))) * w[:, None]
        outcome = np.array([0, 1, 0, 1, 0, 0, 1, 1, 0]) * w
        game = np.repeat([0, 1, 2], [2, 3, 4])
        inverse = np.linalg.inv(design.T @ design)
        contrast = inverse[:, 0]
        residual_maker = np.eye(len(x)) - design @ inverse @ design.T
        residual = residual_maker @ outcome
        vectors = []
        variance = 0.0
        for cluster in np.unique(game):
            indices = np.flatnonzero(game == cluster)
            values, eigenvectors = np.linalg.eigh(residual_maker[np.ix_(indices, indices)])
            adjustment = (eigenvectors / np.sqrt(values)) @ eigenvectors.T
            adjusted = adjustment @ design[indices] @ contrast
            variance += float(adjusted @ residual[indices]) ** 2
            vectors.append(residual_maker[:, indices] @ adjusted)
        gram = np.asarray(vectors) @ np.asarray(vectors).T
        df = np.trace(gram) ** 2 / np.sum(gram ** 2)
        np.testing.assert_allclose(cal.game_cr2(design, inverse, contrast, residual, game), (variance, df))

    def test_two_way_uses_intersection_subtraction(self):
        rng = np.random.default_rng(7)
        design = np.column_stack([rng.normal(size=16), np.ones(16)])
        y = rng.normal(size=16)
        game = np.repeat([0, 1, 2, 3], 4)
        team = np.tile([0, 0, 1, 1], 4)
        estimate, result = cal.assess(design, y, game, team)
        inverse = np.linalg.inv(design.T @ design)
        coefficients = np.linalg.lstsq(design, y, rcond=None)[0]
        score = (design @ inverse[:, 0]) * (y - design @ coefficients)

        def manual(component, groups):
            sums = [score[component == group].sum() for group in range(groups)]
            return (groups / (groups-1)) * (15 / 14) * sum(s ** 2 for s in sums)

        expected = manual(game, 4) + manual(team, 2) - manual(2*game+team, 8)
        np.testing.assert_allclose([estimate, result["game_team_two_way_CR1"][0]], [coefficients[0], expected])

    def test_thin_support_produces_no_inference(self):
        config = json.loads(cal.CONFIG.read_text())
        case = next(case for case in config["cases"] if case["design"] == "thin")
        self.assertIsNone(cal.design_rows(np.random.default_rng(91), config, case))

    def test_wilson_boundary(self):
        self.assertGreater(cal.wilson_upper(119, 2000), .07)
        self.assertLess(cal.wilson_upper(100, 2000), .07)

    def test_failure_stays_in_unconditional_denominator(self):
        config = json.loads(cal.CONFIG.read_text())
        config["cases"] = [case for case in config["cases"] if case["design"] == "thin"]
        config["replicates_per_case"] = 4
        rows = list(cal.run(config, "synthetic-test-only"))
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual((row["replicates"], row["successful"], row["coverage_all"]), (4, 0, 0))
            self.assertIsNone(row["coverage_success"])
            self.assertIsNone(row["rejection_wilson_upper"])


if __name__ == "__main__":
    unittest.main()
