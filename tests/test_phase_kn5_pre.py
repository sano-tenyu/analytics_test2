import importlib.util
import sys
import unittest
from pathlib import Path

script = Path(__file__).resolve().parents[1] / "scripts" / "phase_kn5_pre.py"
spec = importlib.util.spec_from_file_location("phase_kn5_pre", script)
phase = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = phase
spec.loader.exec_module(phase)


class PreparationTests(unittest.TestCase):
    def test_reported_gemini_bh_values(self):
        q = phase.bh_adjust([.006318868239010067, .00030954368385582853, 1, 1, .27, .31, .92])
        self.assertAlmostEqual(q[0], .022116038836535235)
        self.assertAlmostEqual(q[1], .0021668057869907997)

    def test_wilson_preserves_replication_denominator(self):
        self.assertAlmostEqual(phase.wilson_upper(87, 2000), .05334917455864245)
        self.assertAlmostEqual(phase.wilson_upper(0, 2000), .0019171176005129348)

    def test_candidate_ids_are_unique_and_no_opening_approved(self):
        rows = phase.candidate_rows()
        self.assertEqual(len(rows), len({row["candidate_id"] for row in rows}))
        self.assertTrue(all(row["release"].startswith("不可。") for row in rows))
        self.assertEqual(sum(row["role"] == "主要候補1枠" for row in rows), 1)

    def test_prioritized_estimands_have_distinct_measurements(self):
        rows = phase.candidate_rows()
        for left, right in (("IC01", "G-H06"), ("IC02a", "IC02b"), ("IC02a", "G-H08")):
            self.assertNotEqual(phase.select(rows, candidate_id=left)["exposure"],
                                phase.select(rows, candidate_id=right)["exposure"])

    def test_result_endpoints_and_horizons_remain_separate(self):
        rows = phase.estimand_rows(phase.candidate_rows())
        self.assertEqual(len(rows), len({row["estimand_id"] for row in rows}))
        self.assertEqual(sum(row["candidate_id"] == "IC05" for row in rows), 6)
        self.assertEqual(phase.select(rows, estimand_id="G-H01-RE24")["unit"], "runs / 1 SD")

    def test_known_clocks_are_separate(self):
        clocks = phase.design_tables()["Pre4_Time_Clock_Definitions"]
        self.assertEqual(len(clocks), 9)
        self.assertNotEqual(phase.select(clocks, clock="T01")["stop"],
                            phase.select(clocks, clock="T06")["stop"])

    def test_protected_partitions_have_no_content_access(self):
        rules = phase.design_tables()["Pre3_Data_Access_Policy"]
        self.assertIn("内容ハッシュ", phase.select(rules, partition="2026最終評価")["allowed_now"])
        self.assertIn("のみ", phase.select(rules, partition="2022〜2025候補")["allowed_now"])

    def test_unique_audit_issue_ids(self):
        self.assertEqual(set(phase.Q_CLASS), {f"Q{i:02}" for i in range(1, 22)})
        self.assertEqual({row[0] for row in phase.Q_ADD}, {f"Q{i:02}" for i in range(22, 27)})


if __name__ == "__main__":
    unittest.main()
