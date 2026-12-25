"""Mathematical checks for the K-R3-4 path reconstruction."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from run_phase_k_r3_4 import vectors
from supplement_phase_k_r3_4 import dtw


class VectorTests(unittest.TestCase):
    def make(self, steps):
        return vectors(pd.DataFrame({
            f"{k}L{5-i}": [z[j]] for i, z in enumerate(steps) for j, k in enumerate("WR")
        }))

    def test_chronological_endpoints(self):
        steps = [(1, 0), (0, 2), (-1, 0), (0, -2), (3, 0)]
        row, path = self.make(steps)
        np.testing.assert_array_equal(path[0], np.cumsum(steps, axis=0))
        self.assertEqual(row.norm05.iat[0], 3)
        self.assertEqual(row.path_length.iat[0], 9)

    def test_turn_ignores_zero_steps(self):
        row, _ = self.make([(1, 0), (-1, 0), (0, 0), (0, 0), (0, 1)])
        self.assertAlmostEqual(row.turn_mean.iat[0], np.pi)
        self.assertEqual(row.turn_reverse.iat[0], 1)

    def test_zero_trajectory(self):
        row, _ = self.make([(0, 0)] * 5)
        self.assertEqual(row.path_eff.iat[0], 0)
        self.assertTrue(np.isnan(row.turn_mean.iat[0]))

    def test_endpoint_closes_but_path_retained(self):
        row, _ = self.make([(2, 0), (-2, 0), (0, 1), (0, -1), (0, 0)])
        self.assertEqual(row.norm05.iat[0], 0)
        self.assertEqual(row.path_length.iat[0], 6)

    def test_unknown_input_is_rejected(self):
        with self.assertRaises(AssertionError):
            self.make([(np.nan, 0)] * 5)

    def test_dtw_identity(self):
        a = np.array([[0, 0], [0, 1], [1, 1]])
        self.assertEqual(dtw(a, a), 0)

    def test_dtw_repeated_point_supported(self):
        a = np.array([[0, 0], [1, 1]])
        b = np.array([[0, 0], [0, 0], [1, 1]])
        self.assertEqual(dtw(a, b), 0)
        self.assertTrue(np.isnan(dtw(a, b, radius=0)))

    def test_dtw_sensitive_to_order(self):
        a = np.array([[0, 0], [1, 0], [0, 1]])
        self.assertGreater(dtw(a, a[::-1]), 0)
