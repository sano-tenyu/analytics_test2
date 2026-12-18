"""Regression audit for the versioned review outputs (only sealed train/validation)."""
import unittest
from pathlib import Path
import pandas as pd

OUTPUT = Path(__file__).resolve().parents[1] / "output/phase_k_r3_2_comprehensive_review_20261218"

@unittest.skipUnless(OUTPUT.is_dir(), "K-R3-2 review output unavailable")
class ReviewTests(unittest.TestCase):
    def test_exact_venue_corrections(self):
        venue = pd.read_csv(OUTPUT / "before_after_data_comparison.csv")
        self.assertTrue(venue.conflicts.eq(0).all())
        self.assertTrue((venue.missing_before - venue.missing_after).eq(venue.new_values).all())
    def test_outs_correction_matches_official(self):
        patch = pd.read_csv(OUTPUT / "outs_verified_event_patch.csv")
        self.assertEqual(len(patch), 2)
        self.assertTrue(patch.corrected_appearance_outs.eq(patch.official_outs).all())
        self.assertTrue(patch.outs_before_corrected.eq(patch.outs_before_original + 1).all())
    def test_zero_games_pitched_not_eligible(self):
        patch = pd.read_csv(OUTPUT / "appearance_eligibility_patch.csv")
        self.assertTrue(patch.gamesPitched.eq(0).all())
        self.assertFalse(patch.eligible_for_appearance_analysis.any())
    def test_p06_denominator(self):
        flow = pd.read_csv(OUTPUT / "p06_cohort_flow.csv")
        self.assertEqual(flow.n.sum(), 17579)
        self.assertEqual(flow.loc[flow.P06_analysis_status.eq("OUTCOME_AND_ATTACK_OBSERVED"), "n"].sum(), 1674)
    def test_bf_missing_is_preserved(self):
        patch = pd.read_csv(OUTPUT / "pitcher_bf_definition_patch.csv")
        unknown = patch.original_terminal_play_count.isna()
        self.assertTrue(patch.loc[unknown,"terminal_nonrunner_play_count"].isna().all())
