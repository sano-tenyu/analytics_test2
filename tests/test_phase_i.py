"""Phase I paired comparisons, M units, temporal alignment and protection tests."""
from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from model_comparison.analysis import validate_predictions,read_selected,check_paired_cache,provisional_m,formal_comparison,m_descriptions,benchmark_frame,event_pairs
from model_comparison.design import ZERO_ATOL,AUXILIARY,sign_category,decision
from model_comparison.hypotheses import LINKS


def predictions(y="Y2"):
    return pd.DataFrame(dict(game_pk=[1,1,2,2],at_bat_number=[1,2,1,2],game_date="2026-08-05",y_name=y,y_definition_version="D2_E2_interval_v1",cv_fold=-2,dataset_split="validation",prediction_reference_time="before_first_observation_current_PA",comparison_sample_flag="common",y_true=[0.,1.,0.,1.],trials=1,model_name="H",prediction_s_only=.5,prediction_s_plus_h=[.2,.8,.2,.8]))


def state():
    return pd.DataFrame(dict(game_pk=[1,1],at_bat_number=[1,2],dataset_split="validation",batting_team="A",half_inning_index=1,
        re_end_key="1_000",re_terminal=False,re_allowed=True,runs_in_pa=0,re_before=.5,
        wpa_batting=[.1,.9],we_after_confirmed_flag=True,batting_we_before=[.5,.6],li_before=[1.,2.],
        h_wpa_1=[np.nan,.1],h_re24_1=[np.nan,-.2],ptr_team_1=[np.nan,0]))


class ComparisonTests(unittest.TestCase):
    def test_paired_bootstrap_matches_known_loss_and_identical_games(self):
        p=predictions();spec=dict(s="S0",h="H4",family="hist",model_id="H")
        rows,metrics,cal=formal_comparison(p,"Y2",spec,20)
        r=rows[0];self.assertAlmostEqual(r["difference"],np.log(.5/.8))
        self.assertAlmostEqual(r["ci_low"],r["difference"]);self.assertEqual(r["n_train"],20)
        self.assertTrue(metrics and cal)
    def test_cache_pair_checks_targets_and_order(self):
        p=predictions();b=p.assign(prediction_s_plus_h=.5,model_name="B")
        self.assertTrue(check_paired_cache(p,b))
        for bad in [b.assign(y_true=1.),b.iloc[::-1],b.assign(cv_fold=2)]:
            with self.assertRaises(ValueError):check_paired_cache(p,bad)
    def test_existing_output_rejected_before_model_access(self):
        from model_comparison.run import run
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"phase_i_existing_model_comparison_test";out.mkdir()
            with patch("model_comparison.run.validate_h2",side_effect=AssertionError("No prior artifacts may be opened")):
                with self.assertRaises(ValueError):run(Path(d),Path(d)/"old",Path(d)/"safe",out)
    def test_only_four_fixed_auxiliary_specs(self):
        self.assertEqual(len(AUXILIARY),4)
        self.assertEqual({(r["y_name"],r["s"]) for r in AUXILIARY},{(y,s) for y in ["Y2","Y4"] for s in ["S2","S3"]})
        self.assertTrue(all(r["h"]=="H4" and r["param"]==7 for r in AUXILIARY))
    def test_CI_zero_is_not_evidence_of_improvement(self):
        self.assertEqual(decision(-.1,.1),"stable_improvement_not_confirmed")
        self.assertEqual(decision(-.2,-.1),"lower_loss_interval_below_zero")


class PredictionProtectionTests(unittest.TestCase):
    def test_test_partition_refused(self):
        with self.assertRaises(ValueError):validate_predictions(predictions(),"test",{1,2})
    def test_unapproved_game_refused(self):
        with self.assertRaises(ValueError):validate_predictions(predictions(),"validation",{1})
    def test_duplicate_PA_refused(self):
        p=predictions();p.loc[1,"at_bat_number"]=1
        with self.assertRaises(ValueError):validate_predictions(p,"validation",{1,2})
    def test_wrong_fold_and_definition_refused(self):
        for p in [predictions().assign(cv_fold=1),predictions().assign(y_definition_version="future_v2")]:
            with self.assertRaises(ValueError):validate_predictions(p,"validation",{1,2})
    def test_preflight_blocks_unknown_payload_before_pandas(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"unsafe.csv";p.write_bytes(b"game_pk,Y\n1,0\n999,DO_NOT_PARSE_\xff\n")
            with patch("pandas.read_csv",side_effect=AssertionError("Y parser forbidden")):
                with self.assertRaises(ValueError):read_selected(p,{},"validation",{1})


class MTests(unittest.TestCase):
    def test_M_uses_predictions_not_realized_Y(self):
        p=predictions();a=provisional_m(p);b=provisional_m(p.assign(y_true=1.))
        np.testing.assert_allclose(a.M_hat,[-.3,.3,-.3,.3]);np.testing.assert_array_equal(a.M_hat,b.M_hat)
    def test_units_probability_pp_and_expected_runs(self):
        a=provisional_m(predictions());b=provisional_m(predictions("Y3"))
        np.testing.assert_allclose(a.M_display,100*a.M_hat);np.testing.assert_allclose(b.M_display,b.M_hat)
        self.assertTrue(b.M_unit.eq("expected_runs").all())
    def test_nonzero_M_can_worsen_predictions(self):
        p=predictions().assign(y_true=0.,prediction_s_only=.1,prediction_s_plus_h=.2)
        q=provisional_m(p);self.assertTrue(q.M_hat.gt(0).all() and q.row_loss_difference.gt(0).all())
    def test_numeric_zero_tolerance_is_explicit(self):
        self.assertEqual(sign_category([0.,ZERO_ATOL/2,2*ZERO_ATOL,-2*ZERO_ATOL]).tolist(),["numerically_zero","numerically_zero","positive","negative"])
    def test_signed_counts_and_loss_mean(self):
        p=provisional_m(predictions());q,d=m_descriptions(p)
        self.assertEqual(q.negative_n.iloc[0],2);self.assertEqual(q.positive_n.iloc[0],2)
        self.assertAlmostEqual(p.row_loss_difference.mean(),np.log(.5/.8));self.assertTrue(len(d)>0)


class TimingTests(unittest.TestCase):
    def mapper(self):return type("Map",(),dict(re_=pd.Series({"1_000":.3})))()
    def test_current_outcome_changes_only_post_indicator(self):
        p=state();a=benchmark_frame(p,self.mapper());p.loc[1,"wpa_batting"]=-.8;p.loc[1,"runs_in_pa"]=5
        b=benchmark_frame(p,self.mapper())
        self.assertEqual(a.WPA_prior.iloc[1],b.WPA_prior.iloc[1]);self.assertEqual(a.RE24_prior.iloc[1],b.RE24_prior.iloc[1])
        self.assertNotEqual(a.WPA_post.iloc[1],b.WPA_post.iloc[1]);self.assertNotEqual(a.RE24_post.iloc[1],b.RE24_post.iloc[1])
    def test_RE24_terminal_formula(self):
        p=state();p.loc[0,"re_terminal"]=True;p.loc[0,"runs_in_pa"]=2
        q=benchmark_frame(p,self.mapper());self.assertAlmostEqual(q.RE24_post.iloc[0],1.5)
    def test_no_full_train_reference_for_OOF_comparison(self):
        with self.assertRaises(ValueError):benchmark_frame(state().assign(dataset_split="train"),self.mapper())
    def events(self):
        return pd.DataFrame(dict(game_pk=[1,1],at_bat_number=[1,2],y_name="Y2",batting_team="A",half_inning_index=1,events=["home_run","field_out"],M_hat=[.1,.2],WPA_post=[.1,-.1],RE24_post=[1.,-.5],prior_completed_at_bat_number=[np.nan,1],prior_observed_at_bat_number=[np.nan,1]))
    def test_event_pair_is_same_half_and_immediately_observed(self):
        p=self.events();q=event_pairs(p);self.assertEqual(len(q),1);self.assertEqual(q.event_group.iloc[0],"home_run")
        p.loc[1,"half_inning_index"]=3;self.assertTrue(event_pairs(p).empty)
        p=self.events();p.loc[1,"prior_observed_at_bat_number"]=99;self.assertTrue(event_pairs(p).empty)
    def test_all_36_hypotheses_and_J_reservation(self):
        self.assertEqual(set(LINKS),set(range(1,37)))
        self.assertIn("J",LINKS[31][1]);self.assertIn("J",LINKS[32][1]);self.assertEqual(LINKS[12][0],[])


class PrecisionTests(unittest.TestCase):
    def test_CSV_roundtrip_preserves_distinct_rank_values(self):
        from model_comparison.io import write_csv,read_csv
        with tempfile.TemporaryDirectory() as tmp:
            p=pd.DataFrame(dict(x=[1.,np.nextafter(1.,2.),1.,1.000000000012345]))
            write_csv(p,Path(tmp),"roundtrip")
            q=read_csv(Path(tmp)/"roundtrip.csv")
            np.testing.assert_array_equal(q.x,p.x)
            np.testing.assert_array_equal(q.x.rank(),p.x.rank())
    def test_CSV_predictions_preserve_small_differences(self):
        from model_comparison.io import write_csv,read_csv
        with tempfile.TemporaryDirectory() as tmp:
            p=pd.DataFrame(dict(prediction_s_only=[.5234567890123],prediction_s_plus_h=[.5234567890129]))
            p["M_hat"]=p.prediction_s_plus_h-p.prediction_s_only
            write_csv(p,Path(tmp),"M")
            q=read_csv(Path(tmp)/"M.csv")
            np.testing.assert_array_equal(q.M_hat,q.prediction_s_plus_h-q.prediction_s_only)


if __name__=="__main__":unittest.main()
