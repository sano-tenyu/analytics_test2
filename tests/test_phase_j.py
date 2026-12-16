"""Temporal semantics, decision timing, denominators and paired evaluation."""
from pathlib import Path
import sys,unittest,tempfile
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from phase_j.temporal import add_axes,future_pointers,labels
from phase_j.behavior import pitch_indicators,aggregates
from phase_j.evaluation import standardized,correct
from phase_j.modeling import comparison,estimator
from phase_j.interventions import classify_change
from model_comparison.io import write_csv,read_csv
from baseline_models.safe_input import game_id


def sample():
    return pd.DataFrame(dict(game_pk=[1]*7+[2],at_bat_number=[1,2,3,4,5,6,7,1],batting_team=['A','A','B','A','B','A','A','A'],fielding_team=['B','B','A','B','A','B','B','B'],is_completed=[1,0,1,1,1,1,1,1],pitcher_start=['11','11','22','11','22','33','33','11'],pitcher_end=['11','11','22','11','22','33','33','11'],batter_start=['1','1','9','2','8','1','2','1'],multi_pitcher_pa=0,half_inning_index=[1,1,2,3,4,5,5,1],game_date='2026-07-01',J_partition='train',J_anchor=True,Y_current_pa_reached=[1,np.nan,0,0,1,1,0,1],Y_current_pa_strikeout=[0,np.nan,1,1,0,0,1,0],J_runs=[0,np.nan,0,1,2,0,0,0]))


class TemporalTests(unittest.TestCase):
    def test_h1_is_current_and_h2_skips_unfinished(self):
        p=add_axes(sample());q=future_pointers(p)
        self.assertEqual(q.at[0,1],0);self.assertEqual(q.at[0,2],3);self.assertTrue(np.isnan(q.at[1,1]))
    def test_team_axis_crosses_half_but_never_game(self):
        p=add_axes(sample());q=future_pointers(p)
        self.assertEqual(q.at[0,3],5);self.assertTrue(np.isnan(q.at[6,2]));self.assertTrue(np.isnan(q.at[7,2]))
    def test_individual_target_is_not_cumulative(self):
        p=add_axes(sample());y=labels(p,future_pointers(p));self.assertEqual(y[2].at[0,'runs'],1);self.assertEqual(y[3].at[0,'runs'],0)
    def test_absent_future_is_nan_not_zero(self):
        p=add_axes(sample());y=labels(p,future_pointers(p));self.assertTrue(np.isnan(y[5].at[0,'score']));self.assertFalse(y[5].at[0,'observed'])
    def test_actor_axis_differs_from_team_axis(self):
        p=add_axes(sample());self.assertEqual(future_pointers(p,'batter').at[0,2],5);self.assertEqual(future_pointers(p,'team').at[0,2],3)
    def test_pitcher_axis_stops_at_change(self):
        p=add_axes(sample());q=future_pointers(p,'pitcher');self.assertEqual(q.at[0,2],3);self.assertTrue(np.isnan(q.at[0,3]))
    def test_mixed_pitcher_breaks_stint(self):
        p=sample();p.loc[3,'multi_pitcher_pa']=1;p.loc[3,'pitcher_end']='44';p=add_axes(p)
        self.assertFalse(p.J_pitcher_pure.iloc[3]);self.assertNotEqual(p.J_stint.iloc[0],p.J_stint.iloc[3])
    def test_future_y_mutation_does_not_change_pointer(self):
        p=add_axes(sample());a=future_pointers(p);p.J_runs=999;pd.testing.assert_frame_equal(a,future_pointers(p))


class PitchTests(unittest.TestCase):
    def raw(self):
        return pd.DataFrame(dict(game_pk=1,at_bat_number=[1,1,1,1,2,2],pitch_number=[1,2,3,4,1,2],type=['B','B','S','X','S','S'],description=['automatic_ball','ball','swinging_strike','hit_into_play','foul','called_strike'],zone=[np.nan,11,5,6,12,np.nan],pitch_type=['FF']*6,release_speed=[np.nan,90,91,92,93,np.nan],plate_x=0.,plate_z=2.5,balls=[0,1,2,2,0,0],strikes=[0,0,0,1,0,1],pitcher=11,batter=1,stand='L',p_throws='R'))
    def test_automatic_call_is_not_physical_pitch(self):
        r=pitch_indicators(self.raw());self.assertEqual(len(r),5);self.assertEqual(r.swing_trials.sum(),5)
    def test_swing_and_chase_denominators(self):
        r=pitch_indicators(self.raw());a=aggregates(r).loc[(1,1)];self.assertEqual(a.swings,2);self.assertEqual(a.out_zone,1);self.assertEqual(a.chases,0);self.assertEqual(a.whiffs,1)
    def test_unknown_zone_excluded_not_outside(self):
        r=pitch_indicators(self.raw());a=aggregates(r).loc[(1,2)];self.assertEqual(a.zone_known,1);self.assertEqual(a.out_zone,1);self.assertEqual(a.in_zone,0)
    def test_first_physical_pitch_can_have_number_two(self):
        r=pitch_indicators(self.raw());self.assertEqual(r.loc[r.first_trials.eq(1)].pitch_number.iloc[0],2);self.assertEqual(r.first_trials.sum(),2)
    def test_speed_missing_excluded_from_speed_denominator(self):
        r=pitch_indicators(self.raw());self.assertEqual(r.speed_n.sum(),4);self.assertEqual(r.typed_n.sum(),5)
    def test_zero_opportunities_are_not_zero_rate(self):
        a=aggregates(pitch_indicators(self.raw()));ratio=a.in_zone/a.in_zone;self.assertTrue(np.isnan(ratio.loc[(1,2)]))


class EvaluationTests(unittest.TestCase):
    def data(self):
        rows=[]
        for game in range(30):
            rows.extend([dict(game_pk=game,exposure=0,num=0.,den=1.,actor='a'),dict(game_pk=game,exposure=0,num=2.,den=10.,actor='b'),dict(game_pk=game,exposure=1,num=1.,den=1.,actor='c'),dict(game_pk=game,exposure=1,num=0.,den=10.,actor='d')])
        return pd.DataFrame(rows)
    def test_opportunity_weighted_diff_not_PA_average(self):
        r,_=standardized(self.data(),[]);self.assertAlmostEqual(r['effect'],-1/11);self.assertEqual(r['status'],'estimated')
    def test_support_rejects_no_control(self):
        d=self.data();r,_=standardized(d[d.exposure.eq(1)],[]);self.assertEqual(r['status'],'insufficient_overlap')
    def test_zero_denominator_removed(self):
        d=self.data();d.loc[d.exposure.eq(1),'den']=0;r,_=standardized(d,[]);self.assertEqual(r['n_A_before'],0)
    def test_BH_separates_comparison_families(self):
        d=pd.DataFrame(dict(family=['A','A','B'],p_value=[.01,.04,.03],status='estimated'));r=correct(d);self.assertAlmostEqual(r.q_value.iloc[0],.02);self.assertAlmostEqual(r.q_value.iloc[2],.03)
    def test_insufficient_data_does_not_get_significance(self):
        d=pd.DataFrame(dict(family=['A'],p_value=[.0001],status=['insufficient_data']));self.assertTrue(np.isnan(correct(d).q_value.iloc[0]))
    def test_paired_prediction_reset_index_and_sign(self):
        a=pd.DataFrame(dict(game_pk=[1,2,3],at_bat_number=1,y_true=[0.,1.,0.],prediction_s_plus_h=[.1,.9,.1],J_target_10=4,J_samehalf_1=True,J_samepitcher_1=True),index=[3,7,9]);b=a.reset_index(drop=True).assign(prediction_s_plus_h=.5)
        r=comparison(a,b,'reach',1,'S0','H4','linear');self.assertLess(r[0]['difference'],0);self.assertLess(r[0]['ci_high'],0)
    def test_pair_mismatch_fails(self):
        a=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],y_true=[0.]));b=a.assign(y_true=1.)
        with self.assertRaises(ValueError):comparison(a,b,'reach',1,'S0','H4','linear')
    def test_csv_precision_round_trip(self):
        d=pd.DataFrame(dict(x=[np.nextafter(.5,1),.5]))
        with tempfile.TemporaryDirectory() as f:write_csv(d,f,'p');pd.testing.assert_frame_equal(d,read_csv(Path(f)/'p.csv'))
    def test_classifier_has_same_estimator_parameters_with_history(self):
        a=estimator('S0','none','linear','binary');b=estimator('S0','H4','linear','binary');self.assertEqual(a['estimator'].get_params(),b['estimator'].get_params())
    def test_event_position_does_not_use_outs_as_half_start(self):
        self.assertEqual(classify_change(False,0),'between_PA');self.assertEqual(classify_change(True,0),'half_start');self.assertEqual(classify_change(False,2),'mid_PA')
    def test_test_record_game_id_can_route_without_parsing_y(self):
        self.assertEqual(game_id(b'123,"do not parse this Y",garbage\n',0),123)

class CacheSafetyTests(unittest.TestCase):
    def test_changed_cache_is_rejected_before_pickle_parsing(self):
        from unittest.mock import patch
        from phase_j.data import save_cache,load_cache
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"safe.joblib";save_cache({"train":1},path);path.write_bytes(b"tampered Y payload")
            with patch("joblib.load") as parse:
                with self.assertRaises(ValueError):load_cache(path)
                parse.assert_not_called()
    def test_missing_cache_seal_is_rejected(self):
        from phase_j.data import load_cache
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"unsafe.joblib";path.write_bytes(b"not a trusted input")
            with self.assertRaises(ValueError):load_cache(path)


if __name__=='__main__':unittest.main()
