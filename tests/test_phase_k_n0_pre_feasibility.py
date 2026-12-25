"""Synthetic tests for the outcome-free feasibility audit."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import pandas as pd

staging = Path(__file__).with_name("preflight_feasibility.py")
source = staging if staging.is_file() else Path(__file__).resolve().parents[1] / "scripts/phase_k_n0_pre_feasibility.py"
spec = importlib.util.spec_from_file_location("n0_pre_feasibility", source)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class InputProtection(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / "probe.csv"
        self.games = pd.DataFrame({"game_pk":[1,2,3], "dataset_split":["train","validation","test"]})

    def project(self, text, columns="game_pk event", partitions=frozenset({"train","validation"}), seal=None):
        self.file.write_bytes(text)
        return audit.project(self.file, seal or audit.sha(self.file), columns, self.games, partitions)

    def test_quoted_record_and_column_order(self):
        projected, _ = self.project(b'event,game_pk,release_speed\n"double, ""call""",1,ignored\n')
        self.assertEqual(projected.event.iloc[0], 'double, "call"')
        self.assertEqual(list(projected), ["game_pk","event"])

    def test_validation_payload_is_never_decoded(self):
        projected, counts = self.project(b"game_pk,event\n1,out\n2,\xff\xff\n")
        self.assertEqual(projected.event.tolist(), ["out"])
        self.assertEqual(counts["validation"], 1)

    def test_final_key_before_payload(self):
        with self.assertRaisesRegex(ValueError, "Partition contract"):
            self.project(b"game_pk,event\n3,\xff\xff\n")

    def test_unknown_key(self):
        with self.assertRaisesRegex(ValueError, "Partition contract"):
            self.project(b"game_pk,event\n9,out\n")

    def test_wrong_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "Unverified"):
            self.project(b"game_pk,event\n1,out\n", seal="invalid")

    def test_column_blacklist(self):
        for name in ("release_speed", "velocity_h1", "Y_future", "pitcher_days_until_next_game"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "allowlist"):
                self.project(f"game_pk,{name}\n1,out\n".encode(), columns=f"game_pk {name}")

    def test_train_only_seal(self):
        with self.assertRaisesRegex(ValueError, "Partition contract"):
            self.project(b"game_pk,event\n1,out\n2,ignore\n", partitions={"train"})


class Computation(unittest.TestCase):
    def test_support_drops_one_sided_and_missing_strata(self):
        data=pd.DataFrame({"match":[1,1,2,2,None],"group":["E","C","E","E","C"]})
        kept,strata,_=audit.support(data,["match"])
        self.assertEqual(strata,1)
        self.assertEqual(kept.group.tolist(),["E","C"])
        self.assertEqual(audit.support(data,["match"],minimum=2)[1],0)

    def test_power_moves_with_design_effect(self):
        independent=audit.power_probability(1000,1000,.35,.08,.05,1)
        dependent=audit.power_probability(1000,1000,.35,.08,.05,2)
        self.assertGreater(independent,dependent)
        self.assertIsNone(audit.power_probability(0,1000,.35,.08,.05,1))


if __name__ == "__main__":
    unittest.main()
