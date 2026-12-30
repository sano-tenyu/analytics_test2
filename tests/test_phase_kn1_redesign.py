"""Test aggregate audit outputs and synthetic estimates without game data."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from statistics import NormalDist
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE/'scripts'))
from phase_kn1_redesign_audit import safe
from phase_kn1_redesign_sim import simulate_once

RESULT=Path(sys.argv.pop(1)) if __name__=='__main__' and len(sys.argv)>1 else None

class Safety(unittest.TestCase):
    def test_disallowed_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ['raw/2022csvs.zip','build_restricted/2025/completed_pa.csv.gz','final360.csv','design/../raw/2025eve.zip','design/future_y.csv']:
                with self.assertRaises(PermissionError):safe(Path(tmp),name)

    def test_rng_reproducibility(self):
        a=list(simulate_once(np.random.default_rng(44),.04))
        b=list(simulate_once(np.random.default_rng(44),.04))
        self.assertEqual(a,b)
        self.assertEqual(len(a),5)

@unittest.skipIf(RESULT is None,'pass the K-N1 design-only output path')
class Evidence(unittest.TestCase):
    def test_official(self):
        x=pd.read_csv(RESULT/'official_crosscheck.csv')
        self.assertEqual(x.wins.tolist(),[2430,2430,2429,2430])
        self.assertTrue(x.official_aggregate_delta.eq(0).all())

    def test_ess_arithmetic_and_support(self):
        t=pd.read_csv(RESULT/'retention_and_weights.csv')
        valid=t.ess.notna()
        self.assertTrue(np.allclose(t.loc[valid,'squared_weight_sum_implied']*t.loc[valid,'ess'],1))
        self.assertTrue((t.loc[valid,'ess']<=t.loc[valid,'supported']+1e-6).all())
        self.assertTrue(t.query("hypothesis=='A05_proxy' and endpoint=='h5'").supported.eq(0).all())

    def test_approximate_requirements(self):
        nd=NormalDist()
        for r in pd.read_csv(RESULT/'power_reference.csv').itertuples():
            p=.32; d=.03; power=.8
            v0=2*p*(1-p)*(1/r.ess_E+1/r.ess_C)
            v1=max(2*((p+s*d)*(1-p-s*d)/r.ess_E+p*(1-p)/r.ess_C) for s in [-1,1])
            mult=((nd.inv_cdf(1-.05/4)*math.sqrt(v0)+nd.inv_cdf(power)*math.sqrt(v1))/d)**2
            self.assertEqual(math.ceil(9719*mult),r.needed_proxy_games)

    def test_counts_and_markdown(self):
        t=pd.read_csv(RESULT/'hypotheses39_crosswalk.csv')
        self.assertEqual(t.id.value_counts().sum(),39)
        self.assertEqual(t.id.nunique(),39)
        shared=pd.read_csv(RESULT/'specifications.csv')
        self.assertEqual(shared.id.value_counts()['KN0-HR-SWING'],1)
        md=(HERE/'docs/phase_k_n1_11_16_ess.md').read_text()
        self.assertIn('27,944/16,920',md)
        self.assertIn('2,012/15,507',md)

    def test_development_contract(self):
        c=json.loads((RESULT/'design_contract.json').read_text())
        self.assertEqual(c['development_only']['expected_games'],1705)
        self.assertFalse(c['real_model_fit'])
        self.assertEqual(c['horizons'],[1,3,5])
        self.assertIn('speed_derived',c['feature_exclusions'])

    def test_experiment_denominators(self):
        t=pd.read_csv(RESULT/'synthetic_methods.csv')
        self.assertTrue(t.reps.eq(800).all())
        self.assertTrue(t.successful.le(t.reps).all())
        self.assertEqual(len(t),10)

if __name__=='__main__':
    unittest.main(verbosity=2)
