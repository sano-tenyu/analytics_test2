"""Clock semantics and checks against the published training-only products."""
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from phase_kn3_data import add_clocks,history,lookup,target_index
from phase_kn3_relationships import next_on_opposite_side

output=Path(sys.argv.pop(1)) if len(sys.argv)>1 else None


def example():
    frame=pd.DataFrame(dict(game_pk=[7]*6+[8],at_bat_number=[1,2,3,4,5,7,1],
                       half_id=[0,0,1,2,2,2,3],half_inning_index=[1,1,2,3,3,3,1],
                       half_inning_pa_index=[1,2,1,1,2,4,1],is_completed=[1]*7,
                       batting_team=['A','A','B','A','A','A','A'],fielding_team=['B','B','A','B','B','B','B'],
                       pitcher_start=[11,11,12,11,13,13,11],pitcher_end=[11,11,12,11,13,13,11],
                       batter_start=[1,2,6,1,3,4,1],reach=[1.,0.,1.,1.,0.,1.,.5],
                       U=[.6,-.2,.8,.5,-.3,.7,.1]))
    add_clocks(frame)
    return frame


class ClockRules(unittest.TestCase):
    def test_half_and_team_target_differ_at_switch(self):
        f=example()
        self.assertTrue(np.isnan(target_index(f,'T01',1).iloc[1]))
        self.assertEqual(target_index(f,'T03',1).iloc[1],3)
        self.assertEqual(target_index(f,'T02',1).iloc[1],2)
        self.assertEqual(next_on_opposite_side(f).iloc[1],2)

    def test_no_crossing_game_or_unknown_edge(self):
        f=example()
        self.assertTrue(np.isnan(target_index(f,'T03',1).iloc[4]))
        self.assertTrue(np.isnan(target_index(f,'T05',1).iloc[3]))
        self.assertTrue(np.isnan(target_index(f,'T02',1).iloc[5]))

    def test_pitcher_continues_across_halves_but_split_at_change(self):
        f=example()
        self.assertEqual(target_index(f,'T06',1).iloc[1],3)
        self.assertTrue(np.isnan(target_index(f,'T06',1).iloc[3]))

    def test_partial_history_has_no_zero_imputation(self):
        f=example()
        h=history(f,'T03')
        self.assertEqual(h['length'].iloc[1],2)
        self.assertAlmostEqual(h['partial'].iloc[1],.2)
        self.assertTrue(np.isnan(h['means'][5].iloc[1]))
        self.assertEqual(h['length'].iloc[5],1)

    def test_whole_game_sign_uses_origin_batting_team(self):
        f=example()
        h=history(f,'T02')
        self.assertEqual(h['lags'][1].iloc[2],.2)
        self.assertEqual(h['lags'][1].iloc[3],-.8)


@unittest.skipIf(output is None,'pass a completed K-N3 directory')
class Artifacts(unittest.TestCase):
    def load(self,name):
        return pd.read_csv(output/(name+'.csv'))

    def test_input_scope_and_block_dates(self):
        inputs=self.load('inputs')
        self.assertEqual(len(inputs),9)
        self.assertTrue(inputs.partition.eq('train').all())
        self.assertTrue(inputs.path.str.endswith('/train.csv').all())
        self.assertEqual(self.load('folds').games.sum(),1705)
        for name in ('fixed_training_timing','prediction_training_timing','calibration_models'):
            a=self.load(name)
            self.assertTrue((a.latest_fit<a.earliest_eval).all())
            cal=a.latest_calibration.notna()
            self.assertTrue(((a.latest_fit<a.latest_calibration)&(a.latest_calibration<a.earliest_eval))[cal].all())

    def test_kn2_exact_reproduction(self):
        a=self.load('kn2_reproduction').set_index('metric')
        expected={'sequence_PA':129289,'physical_pitches':500792,'outcome_eligible':103808,'baseline_reach':63008,
                  'legacy_h1':3655,'legacy_h3':532,'legacy_h5':47,'patch_only':24185,'D01_low_p_followup':9}
        for k,value in expected.items():
            self.assertEqual(a.loc[k,'n'],value)
        a=self.load('kn2_recomputed_baseline').iloc[0]
        self.assertAlmostEqual(a.log_loss,.620129,places=6)

    def test_opportunity_and_changes_accounting(self):
        a=self.load('clock_opportunities')
        self.assertTrue((a.eligible_future<=a.origins).all())
        self.assertTrue((a.complete_five+a.partial_one_to_four<=a.eligible_future).all())
        self.assertEqual(a.query("clock=='T03'").complete_five.tolist(),a.query("clock=='T04'").complete_five.tolist())
        changed=self.load('pitcher_change_counts')
        self.assertTrue((changed.usable<=changed.confirmed).all())
        self.assertEqual(changed.n.sum(),11064)

    def test_models_and_registered_family(self):
        a=self.load('prediction_performance')
        for _,sub in a.groupby(['scope','clock','endpoint','h','block']):
            self.assertEqual(sub.n.nunique(),1)
            self.assertIn('M2',sub.model.tolist())
        b=self.load('all_comparisons')
        self.assertEqual(b.family.eq('main').sum(),4)
        self.assertTrue(b.spec.is_unique)
        self.assertTrue(b.q.dropna().between(0,1).all())

    def test_link_file_uses_strict_future_and_same_game(self):
        x=pd.read_csv(output/'opportunity_links.csv.gz',usecols=['game_pk','at_bat_number','T02_h5_pa','T03_h1_pa','T08_next_half_pa'])
        inventory=pd.MultiIndex.from_frame(x[['game_pk','at_bat_number']])
        for field in ('T02_h5_pa','T03_h1_pa','T08_next_half_pa'):
            y=x[x[field].notna()]
            self.assertTrue(y[field].gt(y.at_bat_number).all())
            self.assertTrue(pd.MultiIndex.from_arrays([y.game_pk,y[field]]).isin(inventory).all())


if __name__=='__main__':
    unittest.main(verbosity=2)
