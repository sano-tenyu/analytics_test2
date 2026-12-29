"""Verify the registration and dummy contracts without opening game data."""
from collections import Counter
import csv
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "output/phase_k_n0_formal_run01"
if not TABLES.exists():
    TABLES = ROOT / "tables"

def read_table(name):
    with (TABLES / (name + ".csv")).open(newline="") as file:
        return list(csv.DictReader(file))

def admissible_variable(layer, available_order, origin_order):
    """Reference contract for dummy event positions. Production checks are a K-N1 task."""
    if layer in {"S", "X", "H"}:
        return available_order <= origin_order
    if layer == "Y":
        return available_order > origin_order
    return False

class RegistrationTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((ROOT / "config/phase_kn0.json").read_text())

    def test_hypotheses(self):
        table = read_table("hypotheses")
        self.assertEqual(len({row["id"] for row in table}), len(table))
        self.assertEqual(Counter(row["id"][0] for row in table), dict(A=12,B=9,C=8,D=10))
        self.assertEqual({row["id"] for row in table if row["formal_status"]=="主要"}, {"A05","A06"})

    def test_shared_comparison(self):
        table = read_table("comparison_ids")
        shared = [row["id"] for row in table if row["comparison_id"] == "KN0-HR-SWING"]
        self.assertEqual(set(shared), {"A01","D01"})
        self.assertEqual(len(shared), 2)
        self.assertEqual(len({row["branch"] for row in table}), len(table))

    def test_splits_and_authorization(self):
        self.assertEqual(self.config["split_2026"], dict(development=1705,validation_reused=364,final_locked=360))
        self.assertEqual(set(self.config["years"]), {"2022","2023","2024","2025"})
        self.assertEqual(set(self.config["years"].values()), {"candidate_unverified"})
        self.assertIs(self.config["execution_authorized"], False)

    def test_source_values_and_families(self):
        sample = read_table("sample_size")
        lookup = {row["design"]:int(row["needed"]) for row in sample if row["scenario"]=="base" and row["years"]=="1" and row["delta_pp"]=="3"}
        for hypothesis, design in [("A01","A01-01"),("A05","A05-03"),("A06","A06-04")]:
            self.assertEqual(lookup[design], self.config["power"]["prior_games"][hypothesis])
        self.assertEqual(len(self.config["primary"]), 2)
        self.assertEqual(self.config["families"]["F-PRIMARY"]["slots"], 2)
        self.assertEqual(self.config["families"]["F-TIME"]["slots"], 2*(len(self.config["time"]["persistence"])+1))
        self.assertIsNone(self.config["power"]["practical_delta_pp"])

    def test_timing_contract(self):
        self.assertEqual(self.config["time"]["late_average"], [3,5])
        for layer in ["S","X","H"]:
            self.assertTrue(admissible_variable(layer, 10, 10))
            self.assertFalse(admissible_variable(layer, 11, 10))
        self.assertFalse(admissible_variable("Y", 10, 10))
        self.assertTrue(admissible_variable("Y", 11, 10))
        self.assertFalse(admissible_variable("中間", 12, 10))

    def test_exclusion_contract(self):
        table = read_table("velocity_exclusions")
        self.assertEqual({row["usage"] for row in table}, set(self.config["exclude_velocity"]))
        self.assertTrue(all(row["policy"]=="除外" for row in table))
        self.assertEqual(len(table), 12)

    def test_prior_manifest(self):
        self.assertTrue(all(row["match"]=="True" for row in read_table("prior_manifest_check")))

    def test_reporting_documents_and_key_numbers(self):
        self.assertEqual(len(list((ROOT/"docs").glob("phase_k_n0_*.md"))) if TABLES==ROOT/"tables" else
                         len([p for p in (ROOT/"docs").glob("phase_k_n0_*.md") if not p.name.startswith("phase_k_n0_pre_")]), 14)
        power = (ROOT/"docs/phase_k_n0_power.md").read_text()
        for value in self.config["power"]["prior_games"].values():
            self.assertIn(f"{value:,}", power)
        definition = (ROOT/"docs/phase_k_n0_definition.md").read_text()
        self.assertIn("現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響", definition)

if __name__ == "__main__":
    unittest.main(verbosity=2)
