import importlib.util
import unittest
from pathlib import Path

script=Path(__file__).resolve().parents[1]/"scripts"/"phase_kn5_gate.py"
spec=importlib.util.spec_from_file_location("phase_kn5_gate",script)
gate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class GateTests(unittest.TestCase):
    def test_wilson_matches_s01(self):
        lo,hi=gate.wilson(87,2000)
        self.assertAlmostEqual(lo,.03540115381062586)
        self.assertAlmostEqual(hi,.05334917455864245)

    def test_wilson_zero_failures(self):
        self.assertEqual(gate.wilson(0,2000)[0],0)
        self.assertAlmostEqual(gate.wilson(0,2000)[1],.0019171176005129348)

    def test_bh_keeps_input_order(self):
        self.assertEqual(gate.adjusted_bh([0.9,0.01,0.02]),[0.9,0.03,0.03])

    def test_candidate_ids_and_method_ratings(self):
        self.assertEqual(len(gate.PURPOSE),19)
        self.assertIn("T04/T08",gate.PURPOSE["IC02a"][2])
        self.assertNotEqual(gate.PURPOSE["IC01"][2],gate.PURPOSE["G-H06"][2])

    def test_power_scales_with_precision_and_clustering(self):
        base=gate.games_sensitivity(1000,.7,3)
        low_yield=gate.games_sensitivity(1000,.7,3,yield_ratio=.5)
        family=gate.games_sensitivity(1000,.7,3,family=3)
        self.assertGreaterEqual(low_yield,2*base-1)
        self.assertGreater(family,base)
        self.assertGreater(gate.games_sensitivity(1000,.7,1),base)
        with self.assertRaises(ValueError):
            gate.games_sensitivity(1000,.7,0)

    def test_only_frozen_aggregate_qa_sources(self):
        self.assertFalse(any("game_ledger" in name or ".gz" in name for name in gate.CODEX_SOURCES))
        self.assertFalse(any("validation_metrics" in name for name in gate.GEMINI_SOURCES))

    def test_gemini_q_ids_are_not_assumed_equivalent(self):
        self.assertIn("Gemini Q25",gate.GAPS["Q23"][1])
        self.assertIn("別件",gate.GAPS["Q26"][1])
