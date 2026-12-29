"""Run only with this phase's synthetic/design outputs."""
from pathlib import Path
import sys, unittest
import numpy as np
import pandas as pd
sys.path.insert(0,'scripts')
from pre2227_audit import read,mde,factor
from pre2227_sim import generate,contrasts,H
ROOT=Path('output/phase_k_n0_pre_22_27_run01')
def table(name):
    return pd.read_csv(ROOT/name,keep_default_na=False)
class AuditTests(unittest.TestCase):
    def test_allowlist(self):
        for name in ['fake/final360.csv','../tables/support.csv','INVALID_boolean_summary/simulation.csv']:
            with self.assertRaises(PermissionError):read(name)
        with self.assertRaises(PermissionError):read('tables/support.csv',['release_speed'])
    def test_evidence(self):
        a=table('audit_verified/replication_audit.csv')
        self.assertEqual(a['count'].tolist(),[24,5,425,49,57,493])
        self.assertEqual(table('replay_check.csv').duplicates.item(),0)
    def test_equations(self):
        self.assertAlmostEqual(mde(1051,268,.35,True),15.08462458,6)
        a=table('audit_verified/mde_audit.csv')
        self.assertLess(max(abs(a.computed-a.prior)),1e-7)
    def test_ess(self):
        d=table('audit_verified/ess_audit.csv')
        self.assertTrue((d[d.n==0].kish_ess=='').all())
        self.assertTrue(np.allclose(d[d.n>0].n,d[d.n>0].kish_ess.astype(float)))
    def test_truth_time(self):
        d=generate(np.random.default_rng(1),'A06_hidden')
        self.assertTrue(np.allclose(d[5],(.9/(.9+.3)-.3/(.3+.9))*.1))
        self.assertEqual(H.tolist(),[1,3,5])
        imp=generate(np.random.default_rng(2),'immediate')[5]
        self.assertTrue(np.all(imp[:,1:]==0))
    def test_support(self):
        d=list(generate(np.random.default_rng(7),'A05'))
        self.assertFalse(d[2][d[1]==0].any())
        d[3][:]=False
        self.assertIsNone(contrasts(d))
    def test_reproducibility(self):
        for a,b in zip(generate(np.random.default_rng(8),'decay'),generate(np.random.default_rng(8),'decay')):
            np.testing.assert_array_equal(a,b)
    def test_registry(self):
        d=table('review39.csv')
        self.assertEqual(d.id.nunique(),39)
        self.assertEqual(d.id.str[0].value_counts().to_dict(),dict(A=12,B=9,C=8,D=10))
        self.assertEqual(set(d[d.shared.duplicated(False)].id),{'A01','D01'})
    def test_replications(self):
        d=table('simulation_summary.csv')
        self.assertTrue((d.success+d.hold+d.failure==d.total).all())
        self.assertEqual(d.query("stage=='evaluation' and method=='wild_additive' and h=='1' and case=='A01_rare'").fwer_count.item(),147)
    def test_report(self):
        report=Path('docs/phase_k_n0_pre_22_27_results.md').read_text()
        d=table('audit_verified/confirmation.csv')
        for spec in ('A01-01','A05-03','A06-04'):
            n=d.query("design==@spec and delta_pp==3 and years==1 and scenario=='base'").needed.item()
            self.assertIn(f'{n:,}',report)
        self.assertEqual(len(d),1050)
if __name__=='__main__':unittest.main()
