"""Event-time invariants, exact-estimator check, and output evidence."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from phase_kn4_data import runner_risp, transitions
from phase_kn4_stats import exact, CELLS, COVARIATES

folder=Path(sys.argv.pop(1)) if len(sys.argv)>1 else None


class Contract(unittest.TestCase):
    def test_runner_encoding(self):
        states=pd.Series([0,100,10,1,101,111,np.nan])
        self.assertEqual(runner_risp(states).tolist(),[False,False,True,True,True,True,False])

    def test_boundary_uses_only_next_half_same_game(self):
        f=pd.DataFrame(dict(game_pk=[1,1,1,2,2],half_id=[0,0,1,2,3],half_inning_index=[1,1,2,1,3]))
        start,last,link=transitions(f)
        self.assertEqual(start.index.tolist(),[0,2,3,4])
        self.assertEqual(last.index.tolist(),[1,2,3,4])
        self.assertEqual(link.loc[1],2)
        self.assertTrue(pd.isna(link.loc[2]) and pd.isna(link.loc[3]))

    def test_exact_known_shift_and_excludes_structural_nonoverlap(self):
        n=400
        a=pd.DataFrame({name:0 for name in CELLS+COVARIATES},index=range(n))
        a['inning']=np.repeat([1,2],n//2)
        a['exposure']=np.r_[np.tile([0,1],100),np.zeros(200)]
        a['game_pk']=np.tile(np.arange(40),10)
        a['pitcher_id']=np.tile(np.arange(32),13)[:n]
        a['batter_id']=np.tile(np.arange(36),12)[:n]
        treatment=a.exposure.to_numpy()
        a['y']=.25+.10*treatment+np.sin(np.arange(n))*.02
        result,_,_=exact(a)
        within=a[a.inning.eq(1)]
        independently=(within.y[within.exposure.eq(1)].mean()-within.y[within.exposure.eq(0)].mean())*100
        self.assertAlmostEqual(result['effect'],independently)
        self.assertEqual(result['n'],200)
        self.assertAlmostEqual(result['ess_E'],100)

    def test_no_support_is_not_zero_estimate(self):
        data=pd.DataFrame({name:0 for name in CELLS+COVARIATES+['game_pk','pitcher_id','batter_id','y','exposure']},index=[0])
        r,_,_=exact(data)
        self.assertEqual(r['status'],'hold_no_support')
        self.assertNotIn('effect',r)


@unittest.skipIf(folder is None,'provide study output directory')
class Artifacts(unittest.TestCase):
    def table(self,s):
        return pd.read_csv(folder/(s+'.csv'))

    def test_physical_sealed_partition_and_no_velocity_features(self):
        a=self.table('inputs')
        self.assertEqual(len(a),9)
        self.assertTrue(a.path.str.endswith('/train.csv').all())
        self.assertTrue(a.partition.eq('train').all())
        self.assertFalse(a.columns[a.columns.str.contains('speed|velocity',case=False)].any())
        self.assertFalse(a['columns'].str.contains('speed|velocity',case=False).any())
        self.assertEqual(self.table('folds').games.sum(),1705)

    def test_kn3_replay_and_role_sign(self):
        a=self.table('kn3_direction_replay').set_index('spec')
        self.assertEqual(a.loc['defense_to_offense-first_swing','n'],11132)
        self.assertAlmostEqual(a.loc['defense_to_offense-first_swing','effect_pp'],1.6132003,places=6)
        self.assertEqual(int(a.family_size.iloc[0]),22)

    def test_pre_registered_family_exact_and_bands(self):
        a=self.table('all_comparisons')
        family=a[a.family.eq('primary')]
        self.assertEqual(len(family),6)
        self.assertTrue(family.correction.eq('Holm').all())
        self.assertTrue(family.family_size.eq(6).all())
        self.assertTrue((family.ci_low<family.effect).all() and (family.ci_high>family.effect).all())
        np.testing.assert_allclose(family.effect,100*(family.mean_E-family.mean_C),atol=1e-10)

    def test_origins_and_subjects(self):
        for kind in ('escape','concede','support'):
            a=pd.read_csv(folder/(kind+'_episode_ledger.csv.gz'))
            self.assertTrue(a.completed_origin.all())
            self.assertTrue((a.target_index>a.origin_index).all())
            self.assertTrue(a.target_index.notna().all())
            self.assertFalse(a.duplicated(['game_pk','origin_index']).any())
            if kind in ('support','concede'):
                self.assertTrue((a.loc[a.same_pitcher,'origin_pitcher']==a.loc[a.same_pitcher,'pitcher_id']).all())
        a=pd.read_csv(folder/'escape_episode_ledger.csv.gz')
        self.assertTrue(a.loc[a.exposure.eq(1),'risp'].all())
        self.assertTrue(a.loc[a.exposure.eq(0),'clean_three'].all())

    def test_match_timing_and_identical_prediction_rows(self):
        a=self.table('prediction_timing')
        self.assertTrue((a.latest_fit<a.earliest_eval).all())
        cal=a.latest_calibration.notna()
        self.assertTrue(((a.latest_fit<a.latest_calibration)&(a.latest_calibration<a.earliest_eval))[cal].all())
        m=self.table('prediction_metrics')
        self.assertTrue(m.groupby(['event','endpoint']).n.nunique().eq(1).all())
        self.assertTrue(np.isfinite(m.log_loss).all())

    def test_ledger_separates_historical_ids_and_preserves_variants(self):
        integrated=self.table('integrated_hypotheses')
        self.assertEqual(integrated.registry.value_counts().to_dict(),{'old73':73,'latest55':55,'historical sensitivity':11,'KN4 new':3})
        self.assertEqual(len(self.table('legacy_specifications')),87)
        self.assertFalse(integrated.duplicated(['registry','hypothesis_id']).any())

    def test_frozen_set_corresponds_to_internal_assessment(self):
        fixed=self.table('frozen_conditions')
        internal=self.table('internal_evaluation')
        self.assertEqual(set(zip(fixed.event,fixed.condition)),set(zip(internal.event,internal.condition)))
        self.assertTrue(fixed.can_rank.all())

    def test_outputs_hold_censored_cases(self):
        a=self.table('all_comparisons')
        for name in ('concede-COMMON-h5-minus-h1-zone_rate','A01-derived-HR-following-first-swing'):
            s=a[a.spec.eq(name)].iloc[0]
            self.assertTrue(s.status.startswith('hold'))
            self.assertTrue(np.isnan(s.effect))


if __name__=='__main__':
    unittest.main(verbosity=2)
