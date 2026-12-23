import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3')

class PitcherHypothesisTests(unittest.TestCase):
    def test_independent_audit(self):
        audit = json.loads((ROOT / 'audit_base.json').read_text())
        self.assertEqual(audit['failures'], 0)
        self.assertEqual(audit['final360_read'], 0)
        self.assertEqual(audit['unmatched'], 293)
        self.assertEqual(audit['old_protected_hashes'], 540)

    def test_primary_family(self):
        r = pd.read_csv(ROOT / 'hypothesis_final_status.csv')
        primary = r[r.family.eq('primary_13')]
        self.assertEqual(len(primary), 13)
        self.assertEqual(set(primary.loc[primary.status.ne('estimated'), 'id']), {'P09', 'P11'})
        self.assertTrue(primary.q_value.between(0, 1).all())

    def test_paired_loss(self):
        r = pd.read_csv(ROOT / 'prediction_loss_comparison_final.csv')
        np.testing.assert_allclose(r.difference, r.h_loss-r.s_loss, atol=1e-10)
        self.assertTrue(r.loc[r.decision.eq('improved'), 'ci_high'].lt(0).all())

    def test_p09_excluded(self):
        r = pd.read_csv(ROOT / 'pending_support_audit.csv')
        self.assertEqual(r.loc[r.id.eq('P09'), 'support'].sum(), 0)

    def test_training_bootstrap(self):
        r = pd.read_csv(ROOT / 'training_bootstrap_P06_B.csv')
        self.assertEqual(len(r), 100)
        self.assertEqual(r.rep.nunique(), 100)

    def test_horizons(self):
        r = pd.read_csv(ROOT / 'horizon_specific_results.csv')
        self.assertEqual(set(r.h), set(range(1, 11)))
        self.assertTrue(r.validation.gt(0).all())

    def test_p10_alignment(self):
        r = pd.read_csv(ROOT / 'hypothesis_final_status.csv').set_index('id')
        self.assertEqual(r.loc['P10-A', 'n'], 376)
        self.assertEqual(r.loc['P10-B', 'n'], 144)
        self.assertTrue(r.loc[['P10-A', 'P10-B'], 'method'].str.contains('retrospective').all())
