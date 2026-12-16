"""K expectation units, weighted scores, sealed inputs and temporal boundaries."""
from pathlib import Path
import sys,unittest,tempfile,json
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from phase_k.design import SPEED,definition
from phase_k.evaluation import losses,scores,paired,calibration,multiplicity
from phase_k.temporal import correlation,lagged,sign_runs,control_series,candidates
from phase_k.analysis import full_axis,compare_series,read_pair
from phase_k.modeling import pipeline,columns
from model_comparison.io import write_csv
from baseline_models.data import digest


def meta(axis='team',domain='reach'):
    return dict(axis=axis,domain=domain,y='reach',h=1,unit='probability',kind='binary',primary_metric='log_loss',canonical=True,scope='J_individual_PA')


def sequence():
    return pd.DataFrame(dict(game_pk=[1,1,1,1,2,2],at_bat_number=[1,2,3,4,1,2],pitch_number=0,batting_team='A',half_inning_index=[1,1,3,3,1,1],pitcher_start=['p','p','q','q','r','r'],J_stint=['1p','1p','1q','1q','2r','2r'],M=[.1,np.nan,.2,-.1,-.2,-.3]))


class WeightedScoreTests(unittest.TestCase):
    def test_fractional_logloss_matches_bernoulli_expansion(self):
        r=scores([.2,.8],[.3,.7],[10,5],'ratio')['log_loss']
        expanded=np.r_[np.repeat(1,2),np.repeat(0,8),np.repeat(1,4),np.repeat(0,1)]
        probs=np.r_[np.repeat(.3,10),np.repeat(.7,5)]
        self.assertAlmostEqual(r,losses(expanded,probs,'log_loss').mean())
    def test_brier_uses_opportunity_expectation(self):
        self.assertAlmostEqual(losses([.2],[.5],'brier')[0],.25)
    def test_calibration_is_weighted_by_opportunities(self):
        q=pd.DataFrame(dict(game_pk=[1,2],y_true=[0.,1.],p_s=[.2,.2],den=[1.,9.]))
        c=calibration(q,'p_s');self.assertAlmostEqual(c.observed.iloc[0],.9)
    def test_paired_negative_sign_means_lower_loss(self):
        q=pd.DataFrame(dict(game_pk=[1,2,3],y_true=[0.,1.,0.],den=1.,p_s=.5,p_h=[.1,.9,.1]))
        r=paired(q,'log_loss');self.assertLess(r['difference'],0);self.assertLess(r['ci_high'],0)
    def test_RMSE_difference_is_not_mean_of_per_row_absolute_differences(self):
        q=pd.DataFrame(dict(game_pk=[1,2],y_true=[0.,10.],den=[1.,3.],p_s=[1.,5.],p_h=[0.,9.]))
        r=paired(q,'rmse');expected=np.sqrt(.75)-np.sqrt(19.)
        self.assertAlmostEqual(r['difference'],expected)
    def test_perfect_RMSE_model_does_not_divide_by_zero(self):
        q=pd.DataFrame(dict(game_pk=[1,2],y_true=[0.,1.],den=1.,p_s=[.2,.7],p_h=[0.,1.]))
        r=paired(q,'rmse');self.assertTrue(np.isfinite(r['difference']));self.assertEqual(r['h_loss'],0)
    def test_multifamily_BH_does_not_pool_independent_families(self):
        q=pd.DataFrame(dict(comparison_family=['a','a','b'],p_value=[.01,.04,.03],ci_low=-.3,ci_high=-.1))
        d=multiplicity(q);self.assertAlmostEqual(d.q_value.iloc[0],.02);self.assertAlmostEqual(d.q_value.iloc[2],.03)
    def test_seed_repeatability(self):
        q=pd.DataFrame(dict(game_pk=[1,2,3],y_true=[0.,1.,1.],den=[1.,2.,4.],p_s=.5,p_h=[.1,.7,.8]))
        self.assertEqual(paired(q,'log_loss'),paired(q,'log_loss'))


class TemporalTests(unittest.TestCase):
    def test_lag_never_crosses_game(self):
        q=sequence();self.assertTrue(np.isnan(lagged(q,meta(),1).iloc[4]))
    def test_missing_M_is_not_compressed(self):
        q=sequence();self.assertTrue(np.isnan(lagged(q,meta(),1).iloc[2]));self.assertEqual(lagged(q,meta(),2).iloc[2],.1)
    def test_pitcher_stint_boundary_is_not_bridged(self):
        self.assertTrue(np.isnan(lagged(sequence(),meta('pitcher','pitcher_behavior'),1).iloc[2]))
    def test_runs_are_censored_at_unknown_and_half_end(self):
        r=sign_runs(sequence(),meta());first=r[0];self.assertEqual(first['length'],1);self.assertTrue(first['right_censored']);self.assertEqual(first['end_reason'],'missing')
    def test_change_candidates_not_formal_flow_boundaries(self):
        r=candidates(sequence(),meta(),np.linspace(-.1,.1,50));self.assertTrue(all(not x['formal_flow_boundary'] for x in r))
    def test_missing_training_reference_does_not_create_CUSUM_threshold(self):
        r=candidates(sequence(),meta(),None);self.assertTrue(all(x['method']=='difference_rank' for x in r))
    def test_control_keeps_original_missing_mask(self):
        q=control_series(sequence(),meta());self.assertTrue(q.loc[1,['innovation_roll3','innovation_roll5','block5_permutation']].isna().all())
    def test_full_axis_restores_missing_anchor(self):
        q=sequence().drop(columns='M');q['inning']=1;q['inning_topbot']='Top';q['score_diff']=0;q['outs_before']=0;q['runner_state']='000';q['fielding_team']='B';q['batter_start']='x';q['game_date']='2026-08-05';q['is_completed']=1
        a=q.iloc[[0,2]][['game_pk','at_bat_number','pitch_number','game_date']].assign(M=[.1,.2],y_true=0.,den=1.,p_s=.2,p_h=[.3,.4])
        full=full_axis(meta(),q,None,a);self.assertEqual(len(full),6);self.assertTrue(np.isnan(full.M.iloc[1]))
    def test_constant_series_correlation_not_invented(self):
        r=correlation([1,1,1],[1,2,3],[1,2,3]);self.assertTrue(np.isnan(r['effect']))
    def test_game_cluster_pearson_matches_direct_calculation(self):
        x=np.arange(30);y=x*x;r=correlation(x,y,np.repeat(np.arange(10),3));self.assertAlmostEqual(r['effect'],np.corrcoef(x,y)[0,1]);self.assertEqual(r['games'],10)


class ModelAndIntegrityTests(unittest.TestCase):
    def test_velocity_conversion_is_explicit_kmh(self):
        self.assertAlmostEqual(100*SPEED,160.9344);self.assertEqual(definition('FF_velocity')['unit'],'km/h')
    def test_negative_locations_use_gaussian_regression(self):
        from sklearn.linear_model import Ridge
        self.assertIsInstance(pipeline('S0','H7','linear','continuous')['estimator'],Ridge)
    def test_NOW_features_exclude_current_pitch_outcomes(self):
        c=columns('NOW','H7');self.assertIn('previous_pitch_type',c)
        for name in ['pitch_type','events','launch_speed','plate_x','plate_z','release_speed','zone','y_true']:self.assertNotIn(name,c)
    def test_history_does_not_change_estimator_hyperparameters(self):
        a=pipeline('S0','none','hist','ratio')['estimator'].get_params();b=pipeline('S0','H7','hist','ratio')['estimator'].get_params();self.assertEqual(a,b)
    def test_M_is_H_minus_S_and_not_residual(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],pitch_number=0,y_true=1.,den=1.,p_s=.2,p_h=.3,M=.1))
            # Save the exact subtraction, not a rounded decimal approximation.
            d.M=d.p_h-d.p_s;write_csv(d,tmp,'p');path=Path(tmp)/'p.csv'
            r=read_pair(dict(path=str(path),pair_sha256=digest(path)),{1});self.assertAlmostEqual(r.M.iloc[0],.1)
    def test_unknown_game_rejected_before_Y_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'p.csv';path.write_bytes(b'game_pk,y_true\n999,unparseable_Y\n')
            with self.assertRaises(ValueError):read_pair(dict(path=str(path),pair_sha256=digest(path)),{1})
    def test_pair_change_detected_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'p.csv';path.write_bytes(b'game_pk,y_true\n999,do_not_parse\n')
            with self.assertRaises(ValueError):read_pair(dict(path=str(path),pair_sha256='wrong'),{1})
    def test_stability_requires_identical_Y(self):
        a=pd.DataFrame(dict(game_pk=[1,2,3],at_bat_number=1,pitch_number=0,y_true=[0.,1.,0.],den=1.,M=[.1,-.1,.2]));b=a.copy();b.y_true=1.
        with self.assertRaises(ValueError):compare_series(a,b)
    def test_sign_agreement_respects_numerical_zero(self):
        a=pd.DataFrame(dict(game_pk=[1,2,3],at_bat_number=1,pitch_number=0,y_true=[0.,1.,0.],den=1.,M=[1e-14,-.1,.2]));b=a.copy();b.M=[-1e-14,-.2,.1]
        self.assertEqual(compare_series(a,b)['sign_agreement'],1.)

class CurrentInformationTests(unittest.TestCase):
    def fixture(self):
        from phase_k.design import HISTORY
        from baseline_models.design import SETS
        from phase_j.behavior import pitch_indicators
        p=pd.DataFrame({c:[0.,0.] for c in set(SETS['S3']+HISTORY['H4']+HISTORY['H7'])})
        p['game_pk']=1;p['at_bat_number']=[1,2];p['inning']=1;p['inning_topbot']='Top';p['runner_state']='000';p['fielding_team']='B';p['batting_team']='A';p['stand']='R';p['p_throws']='R';p['pitcher_start']='11';p['batter_start']=['20','21'];p['venue_id']='v';p['J_anchor']=True;p['J_stint']='s';p['multi_pitcher_pa']=0;p['multi_batter_pa']=0;p['game_date']='2026-07-01';p['J_partition']='train';p['half_inning_index']=1
        r=pd.DataFrame(dict(game_pk=1,at_bat_number=[1,1,2,2],pitch_number=[1,2,1,2],type=['B','S','B','S'],description=['ball','called_strike','ball','called_strike'],zone=[11,5,11,5],pitch_type=['FF','SL','FF','CH'],release_speed=90.,plate_x=0.,plate_z=2.5,balls=[0,1,0,1],strikes=0,pitcher=11,batter=[20,20,21,21],stand='R',p_throws='R',outs_when_up=0,on_1b=np.nan,on_2b=np.nan,on_3b=np.nan,home_score=0,away_score=0))
        return p,pitch_indicators(r)
    def test_future_pitch_does_not_change_earlier_NOW_features(self):
        from phase_k.data import now_frame
        p,r=self.fixture();a=now_frame(p,r);changed=r.copy();changed.loc[3,'pitch_type']='CU';changed.loc[3,'release_speed']=12.;changed.loc[3,'balls']=3
        b=now_frame(p,changed);c=columns('NOW','H7');pd.testing.assert_frame_equal(a.iloc[:3][c],b.iloc[:3][c])
    def test_pitch_load_is_strict_prefix_not_full_game_total(self):
        from phase_k.data import now_frame
        p,r=self.fixture();q=now_frame(p,r);self.assertEqual(q.pitcher_pitch_count_before.tolist(),[0,1,2,3]);self.assertTrue(pd.isna(q.previous_pitch_type.iloc[0]));self.assertEqual(q.previous_pitch_type.iloc[1],'FF')
    def test_prepare_refuses_existing_output_before_any_Git_action(self):
        from phase_k.setup import initialize
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);marker=root/'keep.txt';marker.write_text('protected')
            with patch('subprocess.check_output') as git:
                with self.assertRaises(ValueError):initialize(root,root,root)
                git.assert_not_called()
            self.assertEqual(marker.read_text(),'protected')


if __name__=='__main__':unittest.main()
