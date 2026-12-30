"""Independent known solutions and on-disk study contracts for Q01-Q21."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd
from scipy.linalg import lstsq

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from phase_kn4c_input import Access
from phase_kn4c_measure import half_class,physical,reconstructed_swing,retrosheet_first_swing,zone
from phase_kn4c_stats import CELLS,COVARIATES,wfe,fit_logit,dot

OUT=Path(sys.argv.pop(1)) if len(sys.argv)>1 else None


class Contracts(unittest.TestCase):
    def test_Q02_protected_alias_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            p=root/'s.csv'
            body=b'game_pk,x\n1,9\n'
            p.write_bytes(body)
            alias=root/'train.csv'
            alias.symlink_to(p)
            allowed={'actual':(p,p,'v',['game_pk','x'],hashlib.sha256(body).hexdigest(),1),
                     'bad':(alias,alias,'v',['game_pk','x'],hashlib.sha256(body).hexdigest(),1)}
            a=Access(allowed,root/'access.csv',{1})
            with self.assertRaises(PermissionError):
                a.read('final360')
            with self.assertRaises(PermissionError):
                a.read('bad')
            self.assertEqual(list(a.read('actual').game_pk),[1])
            self.assertEqual(pd.read_csv(root/'access.csv').decision.tolist(),['denied','denied','read'])

    def test_Q05_and_17_swing_and_zone(self):
        a=pd.DataFrame(dict(type=['S','X','B','S','S'],description=['automatic_strike','hit_into_play','ball','missed_bunt','unmapped']))
        self.assertEqual(physical(a).tolist(),[False,True,True,True,True])
        np.testing.assert_allclose(reconstructed_swing(a.description),[np.nan,1,0,1,np.nan],equal_nan=True)
        np.testing.assert_allclose(zone(pd.Series([1,9,13,10,np.nan])),[1,1,0,np.nan,np.nan],equal_nan=True)

    def test_Q05_retrosheet_candidate_on_synthetic_codes(self):
        self.assertEqual(retrosheet_first_swing('1AN>MX'),1.0)
        self.assertEqual(retrosheet_first_swing('VCF'),0.0)
        self.assertTrue(np.isnan(retrosheet_first_swing('UX')))
        self.assertTrue(np.isnan(retrosheet_first_swing('KX')))
        self.assertTrue(np.isnan(retrosheet_first_swing('CF',actor_changed=True)))

    def test_Q06_never_promote_unknown_to_clean(self):
        t=np.array([True]*3+[False])
        result=half_class(t,t,np.array([False,False,True,False]),
                          np.array([False,True,False,False]),np.ones(4,dtype=bool))
        self.assertEqual(result.tolist(),['unknown_no_RISP_status','verified_three','verified_RISP','incomplete'])

    def test_Q07_independent_wls_known_answer(self):
        rng=np.random.default_rng(11); n=200
        a=pd.DataFrame({k:0 for k in CELLS},index=range(n))
        a['inning']=np.repeat([1,2],100)
        a['exposure']=rng.integers(0,2,n);a['weight']=rng.uniform(.01,4,n)
        for c in COVARIATES:
            a[c]=rng.normal(size=n)
        a['y']=.4*a.exposure+.7*a.batter_prior-.3*a.bf_load+5*a.inning
        ours,_,_=wfe(a)
        z=np.column_stack([a.exposure,a[COVARIATES],pd.get_dummies(a.inning,dtype=float)])
        w=np.sqrt(a.weight.to_numpy())
        reference=lstsq(z*w[:,None],a.y*w)[0][0]
        self.assertAlmostEqual(ours,.4,places=10)
        self.assertAlmostEqual(ours,reference,places=10)

    def test_Q10_logit_constant_model_known_answer(self):
        y=np.r_[np.ones(30),np.zeros(70)]
        a,info=fit_logit(np.empty((len(y),0)),y)
        self.assertAlmostEqual(a[0],np.log(.3/.7),places=6)
        self.assertTrue(np.isfinite(info['objective']))


@unittest.skipIf(OUT is None,'provide completed study directory')
class Evidence(unittest.TestCase):
    def read(self,name):
        return pd.read_csv(OUT/(name+'.csv'))

    def test_all_issues_and_audit_sources(self):
        q=self.read('audit_issue_resolution')
        self.assertEqual(set(q.id),{f'Q{i:02d}' for i in range(1,22)})
        self.assertEqual(q.source_text.notna().sum(),21)
        self.assertEqual(len(self.read('audit_source_documents')),7)

    def test_preserved_ids_results_links_and_gemini(self):
        h=self.read('hypothesis_master')
        self.assertEqual(len(h),142)
        self.assertEqual(len(self.read('legacy_specifications')),87)
        self.assertEqual(len(self.read('old_new_links')),189)
        a=self.read('analysis_result_master'); l=self.read('hypothesis_result_links')
        self.assertEqual(set(a.result_id),set(l.result_id))
        self.assertFalse(l.result_id.isna().any())
        self.assertFalse(self.read('evidence_registry').independent_replication.any())
        self.assertFalse(self.read('gemini_codex_comparison').independent_replication.any())

    def test_Q03_overlap_two_analyses_share_same_rows_and_units(self):
        x=self.read('corrected_comparisons')
        q=x[x.spec.str.startswith('same_rows')&x.inference.eq('additive')]
        self.assertEqual(len(q),4)
        self.assertTrue(q.groupby('endpoint').n.nunique().eq(1).all())
        self.assertTrue(q.step.eq(.10).all())
        self.assertEqual(len(self.read('surprise_overlap')),5)

    def test_Q06_empty_certification_keeps_measurement_hold(self):
        a=self.read('corrected_comparisons')
        s=a[a.variant.eq('full_official_strict')]
        self.assertEqual(len(s),2)
        self.assertTrue(s.n.eq(0).all() and s.effect.isna().all())

    def test_Q13_temporal_training_and_registered_primary_family(self):
        a=self.read('strict_forward_timing')
        self.assertTrue((a.train_end<a.evaluation_start).all())
        c=a.cal_end.notna()
        self.assertTrue(((a.train_end<a.cal_end)&(a.cal_end<a.evaluation_start))[c].all())
        r=self.read('corrected_comparisons').query("family=='primary'")
        self.assertEqual(len(r),6)
        self.assertTrue(r.family_size.eq(6).all())
        self.assertTrue(r.correction.eq('Holm').all())

    def test_Q19_non_pp_ratios_na(self):
        a=self.read('minimum_detectable_difference_corrected')
        ratio=a.filter(like='ratio_needed')
        self.assertEqual(len(ratio.columns),4)
        self.assertTrue(ratio[~a.units.eq('pp')].isna().all(axis=None))

    def test_Q21_fixed_clocks(self):
        x=self.read('persistence_by_clock')
        self.assertTrue(x[x.clock.eq('T01')].h.le(5).all())
        self.assertTrue(x[x.h.eq(10)].clock.isin(['T03','T06']).all())
        self.assertTrue(x[x.clock.eq('T06')].same_stint.all())
        self.assertTrue(x[x.spec.eq('concede-T01-h5-zone_rate')].effect.isna().all())

    def test_Q04_failed_replicates_retained(self):
        d=self.read('synthetic_calibration_corrected')
        self.assertTrue(d.reps.eq(2000).all())
        self.assertTrue((d.estimable<=d.reps).all())
        self.assertTrue((d.rejected_holm<=d.estimable).all())
        self.assertGreaterEqual(d.scenario.nunique(),13)

    def test_Q14_inputs_and_Q10_numeric_trace(self):
        a=self.read('input_access_log')
        self.assertTrue(a.decision.eq('read').all())
        self.assertTrue(a.games.eq(1705).all())
        self.assertFalse(a['columns'].str.contains('speed|velocity',case=False).any())
        self.assertTrue(self.read('numerical_audit_corrected').passed.all())


if __name__=='__main__':
    unittest.main(verbosity=2)
