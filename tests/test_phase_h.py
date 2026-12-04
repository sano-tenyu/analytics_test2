"""Temporal leakage and paired-comparison regressions for Phase H."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from history_models.data import HistorySource, calculate, shift_completed, take_cohort, apply_re_history
from history_models.design import HSETS, grid, paired_base, features, FAMILIES
from history_models.modeling import attach_pair, paired_summary, pipeline


def pa_fixture():
    n = 12
    return pd.DataFrame(dict(game_pk=1,at_bat_number=np.arange(1,n+1),is_completed=1,
        batting_team=["A"]*6+["B"]*3+["A"]*3,fielding_team=["B"]*6+["A"]*3+["B"]*3,
        pitcher_start=[1]*3+[3]*3+[2]*3+[3]*3,pitcher_end=[1]*3+[3]*3+[2]*3+[3]*3,
        batter_start=[1,2,3,4,5,1,9,8,7,2,3,1],multi_pitcher_pa=0,multi_batter_pa=0,
        Y_current_pa_reached=[1,1,0,1,0,0,1,0,1,1,0,0],Y_current_pa_hit=0,
        Y_current_pa_strikeout=[1,1,0,1,1,0,1,0,1,1,0,0],Y_current_pa_out=[0,0,1,0,1,1,0,1,0,0,1,1],
        Y_current_pa_runs_attached=0,Y_actual_pitches=4,Y_avg_velocity=93.,Y_zone_pct=.5,
        wpa_batting=.02,we_after_confirmed_flag=True,batting_we_before=.5,half_inning_index=[1]*6+[2]*3+[3]*3,
        events=["home_run"]+["strikeout"]*(n-1),bat_score_before=0,fld_score_before=0,runner_state="000",
        inning_topbot=["Top"]*6+["Bot"]*3+["Top"]*3,event_cs=0.,event_wp=0.,prev_offensive_inning_3up3down=np.nan))


class HistoryTests(unittest.TestCase):
    def test_strict_team_lags_skip_unfinished(self):
        p = pa_fixture(); p.loc[1,"is_completed"] = 0
        lag = shift_completed(p,["game_pk","batting_team"],p.is_completed.eq(1))
        self.assertEqual(lag.iloc[2],0)
        self.assertEqual(lag.iloc[9],5)
        self.assertTrue(np.isnan(lag.iloc[6]))

    def test_current_and_later_outcomes_cannot_change_history(self):
        p = pa_fixture(); baseline = calculate(p)
        t = 2
        p.loc[t:,["Y_current_pa_reached","Y_current_pa_strikeout","Y_current_pa_out","wpa_batting","event_cs","event_wp"]] = 1
        p.loc[t:,"events"] = "field_error"
        p.loc[t:,"multi_pitcher_pa"] = 1
        p.loc[t:,"pitcher_end"] = 404
        p.loc[t:,"is_completed"] = 0
        # A PA's resolution/participants after the anchor cannot alter its input.
        changed = calculate(p)
        cols = [c for c in changed if c.startswith("h_")]
        pd.testing.assert_series_equal(baseline.loc[t,cols],changed.loc[t,cols])

    def test_pitcher_switch_breaks_streak_and_attribution(self):
        p = calculate(pa_fixture())
        self.assertEqual(p.h_pitcher_k_streak.iloc[2],2)
        self.assertEqual(p.h_pitcher_k_streak.iloc[3],0)
        self.assertTrue(np.isnan(p.ptr_pitcher_1.iloc[3]))
        self.assertEqual(p.h_pitcher_k_streak.iloc[5],2)

    def test_numeric_and_string_pitcher_ids_match(self):
        p=pa_fixture();p["pitcher_start"]=p.pitcher_start.astype(str)
        h=calculate(p)
        self.assertEqual(h.h_pitcher_k_streak.iloc[2],2)
        self.assertEqual(h.ptr_pitcher_1.iloc[2],1)

    def test_current_runner_event_only_available_later(self):
        p = pa_fixture(); p.loc[1,"event_cs"]=1.
        h = calculate(p)
        self.assertEqual(h.h_cs_prior_interval.iloc[1],0.)
        self.assertEqual(h.h_cs_prior_interval.iloc[2],1.)
        self.assertTrue(np.isnan(h.h_cs_prior_interval.iloc[0]))

    def test_age_zero_is_not_unknown(self):
        h = calculate(pa_fixture())
        self.assertTrue(np.isnan(h.h_age_hr.iloc[0]))
        self.assertEqual(h.h_age_hr.iloc[1],0)
        self.assertEqual(h.h_age_hr.iloc[2],1)

    def test_re24_uses_previous_PA_only(self):
        p=calculate(pa_fixture())
        p["re_end_key"]="1_000";p["re_terminal"]=False;p["re_before"]=.5
        p["re_allowed"]=True;p["runs_in_pa"]=0
        m=type("Map",(),{"re_": pd.Series({"1_000":.25})})()
        a=apply_re_history(p,{None:m})
        p.loc[1,"runs_in_pa"]=20
        b=apply_re_history(p,{None:m})
        self.assertEqual(a.h_re24_1.iloc[1],-.25)
        self.assertEqual(b.h_re24_1.iloc[1],-.25)
        self.assertEqual(b.h_re24_1.iloc[2],19.75)

    def test_paired_bootstrap_difference(self):
        p = pd.DataFrame(dict(game_pk=[1,1,2,2],y_true=[0,1,0,1],prediction_s_only=[.5]*4,prediction_s_plus_h=[.2,.8,.2,.8],trials=1))
        r = paired_summary(p,"binary")[0]
        self.assertAlmostEqual(r["difference"],np.log(.5/.8))
        self.assertAlmostEqual(r["ci_high"],r["difference"])

    def test_equal_keys_and_targets_are_required(self):
        a = pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],y_name=["Y2"],y_definition_version=["v"],cv_fold=[1],dataset_split=["train_oof"],comparison_sample_flag=["common"],y_true=[1.],trials=[1],model_name=["m"],prediction_s_plus_h=[.5]))
        self.assertEqual(attach_pair(a,a).prediction_s_only.iloc[0],.5)
        for b in [a.assign(y_true=0.),a.assign(at_bat_number=2),a.assign(cv_fold=2)]:
            with self.assertRaises(ValueError):
                attach_pair(a,b)

    def test_complete_cohort_does_not_modify_common(self):
        cols=HSETS["complete_probe"]
        p=pd.DataFrame({c:[1.,np.nan] for c in cols});p["common_Y2"]=True
        self.assertEqual(len(take_cohort(p,"Y2",{"cohort":"complete"})),1)
        self.assertTrue(p.common_Y2.all())

    def test_same_family_parameters_for_all_pairs(self):
        for y in ("Y2","Y4","Y3","F27_Chase"):
            specs=grid(y)
            for s in specs:
                if s["family"]=="dummy":continue
                base=paired_base(s,specs)
                self.assertEqual(pipeline(s,"binary")["estimator"].get_params(),pipeline(base,"binary")["estimator"].get_params())
                self.assertTrue(set(features(base)).issubset(features(s)))

    def test_validation_cannot_open_before_freeze(self):
        with tempfile.TemporaryDirectory() as t:
            folder=Path(t)/"research_pa_2026_build/metric_build_20261127"
            folder.mkdir(parents=True)
            pd.DataFrame(dict(game_pk=[1,2,3],dataset_split=["train","validation","test"])).to_csv(folder/"game_split_2026.csv",index=False)
            s=HistorySource(t)
            with self.assertRaises(ValueError):s.read(folder/"unused.csv",[],"validation",True)
            with self.assertRaises(ValueError):s.read(folder/"unused.csv",[],"test",True)


if __name__=="__main__":
    unittest.main()
