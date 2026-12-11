"""H2 protection and official-event regression tests, synthetic inputs only."""
import csv,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.safe_input import prepare, game_id, sha
from baseline_models.data import Source
from history_models.official import inspect_pbp, interval_events
from history_models.missingness import reasons


class SafeInputTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        folder=self.root/"research_pa_2026_build/metric_build_20261127";folder.mkdir(parents=True)
        self.split=folder/"game_split_2026.csv"
        self.split.write_text("game_pk,dataset_split\n1,train\n2,validation\n3,test\n")
        self.mixed=self.root/"mixed.csv"
        # Test payload deliberately isn't a numeric Y. The byte router must not decode it.
        self.mixed.write_bytes(b"game_pk,Y\n1,1\n2,2\n3,DO_NOT_PARSE_TEST_Y_\xff\n")
        self.safe=self.root/"safe"
        prepare([self.mixed],self.split,self.safe)
        self.env=patch.dict(os.environ,{"MLB_SAFE_INPUTS_ROOT":str(self.safe)});self.env.start()
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def test_no_mixed_payload_parser_and_exact_values(self):
        source=Source(self.root)
        real=pd.read_csv
        def guarded(path,*a,**kw):
            self.assertNotEqual(Path(path).resolve(),self.mixed.resolve())
            return real(path,*a,**kw)
        with patch("pandas.read_csv",side_effect=guarded):
            self.assertEqual(source.read(self.mixed,["Y"],"train",True).Y.tolist(),[1])
            self.assertEqual(source.read(self.mixed,["Y"],"validation",True).Y.tolist(),[2])
        self.assertEqual(source.outcome_games,{1,2})
    def test_test_partition_stops_before_pandas(self):
        source=Source(self.root)
        with patch("pandas.read_csv",side_effect=AssertionError("payload parser must not run")):
            with self.assertRaises(ValueError):source.read(self.mixed,["Y"],"test",True)
    def test_missing_seal_has_no_fallback(self):
        with patch.dict(os.environ,{"MLB_SAFE_INPUTS_ROOT":""}):source=Source(self.root)
        with self.assertRaises(ValueError):source.read(self.mixed,["Y"],"train",True)
    def test_unknown_game_stops_routing(self):
        self.mixed.write_text("game_pk,Y\n999,secret\n")
        with self.assertRaises(ValueError):prepare([self.mixed],self.split,self.root/"other")
    def test_missing_split_stops(self):
        self.split.unlink()
        with self.assertRaises(FileNotFoundError):Source(self.root)
    def test_tampered_partition_stops_before_payload_parser(self):
        index=json.loads((self.safe/"index.json").read_text())
        info=next(iter(index["tables"].values()))["files"]["train"]
        Path(info["path"]).write_text("game_pk,Y\n3,999\n")
        # Even a recomputed file hash cannot bypass the ID preflight.
        info["sha256"]=sha(info["path"])
        (self.safe/"index.json").write_text(json.dumps(index))
        source=Source(self.root)
        with patch("pandas.read_csv",side_effect=AssertionError("Y parsing forbidden")):
            with self.assertRaises(ValueError):source.read(self.mixed,["Y"],"train",True)
    def test_split_change_stops(self):
        self.split.write_text("game_pk,dataset_split\n1,validation\n2,train\n3,test\n")
        source=Source(self.root)
        with self.assertRaises(ValueError):source.read(self.mixed,["Y"],"train",True)
    def test_csv_quoted_prefix_only_key_decoded(self):
        self.assertEqual(game_id(b'"a,b","c""d",3,secret\n',2),3)
    def test_source_not_modified_and_no_test_output(self):
        index=json.loads((self.safe/"index.json").read_text())
        table=next(iter(index["tables"].values()))
        self.assertEqual(sha(self.mixed),table["source_sha256"])
        self.assertEqual(table["counts"],dict(train=1,validation=1,test=1))
        self.assertFalse(any(p.name=="test.csv" for p in self.safe.rglob("*")))
    def test_mutation_after_successful_read_is_blocked(self):
        source=Source(self.root);source.read(self.mixed,["Y"],"train",True)
        info=next(iter(source.safe_inputs.index["tables"].values()))["files"]["train"]
        Path(info["path"]).write_text("game_pk,Y\n3,999999\n")
        with self.assertRaises(ValueError):source.read(self.mixed,["Y"],"train",True)
    def test_unregistered_source_rejected(self):
        with self.assertRaises(ValueError):Source(self.root).read(self.root/"other.csv",["Y"],"train",True)


class OfficialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"pbp.json"
        self.play=dict(atBatIndex=0,playEvents=[],matchup=dict(batter=dict(id=10),pitcher=dict(id=20)),about=dict(inning=1,isTopInning=True))
        self.save()
    def save(self):self.path.write_text(json.dumps(dict(gamePk=1,allPlays=[self.play])))
    def tearDown(self):self.tmp.cleanup()
    def inputs(self,kind="feed",hit=False,confirmed=True):
        p=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],batter_end=[10],pitcher_end=[20],inning=[1],inning_topbot=["Top"]))
        m=pd.DataFrame([dict(game_pk=1,kind=kind,status="cached",pbp_path=str(self.path))])
        match=pd.DataFrame(dict(game_pk=[1],at_bat_number=[1],confirmed=[True]))
        events=pd.DataFrame(columns=["game_pk","at_bat_number","event_id","advance_method","official_event_type","confirmed_flag"])
        states=pd.DataFrame(columns=["game_pk","at_bat_number","event_id","event_order","confirmed_flag"])
        if hit:
            events=pd.DataFrame([dict(game_pk=1,at_bat_number=1,event_id="mlb/1/1/0",advance_method="wild_pitch",official_event_type="wild_pitch",confirmed_flag=confirmed)])
            states=pd.DataFrame([dict(game_pk=1,at_bat_number=1,event_id="mlb/1/1/0",event_order=0,confirmed_flag=confirmed)])
        return p,m,match,events,states
    def test_feed_and_reused_pbp_have_equal_no_event_values(self):
        a,c=interval_events(*self.inputs("feed"));b,d=interval_events(*self.inputs("boxscore"))
        self.assertEqual(a.event_wp.iloc[0],0);self.assertEqual(a.event_wp.iloc[0],b.event_wp.iloc[0]);self.assertTrue(c.available.all() and d.available.all())
    def test_interval_shorter_than_observed_pitches_is_unknown(self):
        args=list(self.inputs());args[0]["Y_actual_pitches"]=3
        q,_=interval_events(*args);self.assertTrue(q.event_wp.isna().all());self.assertEqual(q.event_wp_reason.iloc[0],"interval_incomplete")
    def test_hash_mismatch_unknown(self):
        args=list(self.inputs());args[1]["sha256"]="0"*64
        q,_=interval_events(*args);self.assertTrue(q.event_wp.isna().all())
    def test_missing_file_unknown(self):
        self.path.unlink();q,_=interval_events(*self.inputs());self.assertTrue(q.event_wp.isna().all())
    def test_corrupt_file_unknown(self):
        self.path.write_text("bad");q,_=interval_events(*self.inputs());self.assertTrue(q.event_wp.isna().all())
    def test_confirmed_event(self):
        self.play["playEvents"]=[dict(index=0,details=dict(eventType="wild_pitch"))];self.save()
        q,_=interval_events(*self.inputs(hit=True));self.assertEqual(q.event_wp.iloc[0],1)
    def test_unconfirmed_event_time_is_unknown(self):
        self.play["playEvents"]=[dict(index=0,details=dict(eventType="wild_pitch"))];self.save()
        q,_=interval_events(*self.inputs(hit=True,confirmed=False));self.assertTrue(q.event_wp.isna().all())
    def test_confirmed_caught_stealing(self):
        self.play["playEvents"]=[dict(index=0,details=dict(eventType="caught_stealing_2b"))];self.save()
        args=list(self.inputs(hit=True));args[3]["advance_method"]="caught_stealing";args[3]["official_event_type"]="caught_stealing_2b"
        q,_=interval_events(*args);self.assertEqual(q.event_cs.iloc[0],1);self.assertEqual(q.event_wp.iloc[0],0)
    def test_missing_event_mapping_is_unknown(self):
        self.play["playEvents"]=[dict(index=0,details=dict(eventType="wild_pitch"))];self.save()
        q,_=interval_events(*self.inputs());self.assertTrue(q.event_wp.isna().all())
    def test_ID_mismatch_is_unknown(self):
        args=list(self.inputs());args[2]["confirmed"]=False
        q,_=interval_events(*args);self.assertTrue(q.event_wp.isna().all())
    def test_actual_pbp_identity_mismatch(self):
        self.play["matchup"]["batter"]["id"]=99;self.save()
        q,_=interval_events(*self.inputs());self.assertTrue(q.event_wp.isna().all())
    def test_future_or_wrong_event_order_not_mapped(self):
        args=list(self.inputs(hit=True));args[3]["event_id"]="mlb/1/2/0"
        q,_=interval_events(*args);self.assertTrue(q.event_wp.isna().all())


class ReasonTests(unittest.TestCase):
    def fixture(self):
        return pd.DataFrame(dict(feed_known=[False,True],ptr_team_1=[np.nan,0],ptr_team_3=[np.nan,0],ptr_team_5=[np.nan,0],half_inning_index=[1,3],ptr_pitcher_1=[np.nan,0],h_cs_reason=["no_prior_interval","confirmed_no_event"],h_wp_reason=["no_prior_interval","event_mapping_unknown"]))
    def test_WPA_RE24_WE_do_not_use_runner_reasons(self):
        p=self.fixture()
        for prefix in ["wpa","re24","we_change"]:
            for n in [1,3,5]:self.assertEqual(reasons(p,f"h_{prefix}_{n}").tolist(),["insufficient_window","unconfirmed_metric_in_window"])
    def test_runner_reason_exact(self):
        p=self.fixture();self.assertEqual(reasons(p,"h_cs_prior_interval").iloc[1],"confirmed_no_event")
        self.assertEqual(reasons(p,"h_wp_prior_interval").iloc[1],"event_mapping_unknown")
    def test_unknown_feature_stays_unknown(self):self.assertTrue(reasons(self.fixture(),"h_surprise").eq("unknown_feature").all())
    def test_reason_counts_equal_missing_count(self):
        p=self.fixture();p["h_wp_prior_interval"]=[np.nan,np.nan]
        self.assertEqual(reasons(p,"h_wp_prior_interval")[p.h_wp_prior_interval.isna()].value_counts().sum(),2)


class FinalizationTests(unittest.TestCase):
    def test_fixed_spec_comparison_reads_serialized_predictions_without_fitting(self):
        import joblib
        from history_models.repair import compare_saved_H
        with tempfile.TemporaryDirectory() as tmp:
            before,after=Path(tmp)/"before",Path(tmp)/"after"
            for d in [before,after]:(d/"cache").mkdir(parents=True)
            choices={"Y2":dict(selected=dict(model_id="m"))}
            (before/"h_selection_frozen.json").write_text(json.dumps(dict(selected=choices)))
            p=pd.DataFrame(dict(game_pk=[1,1,2,2],at_bat_number=[1,2,1,2],y_name="Y2",y_definition_version="v",cv_fold=-2,dataset_split="validation",comparison_sample_flag="common",y_true=[0,1,0,1],trials=1,model_name="m",prediction_s_plus_h=[.4,.6,.4,.6]))
            joblib.dump((p,{}),before/"cache/Y2_m_-2.pkl")
            joblib.dump((p.assign(prediction_s_plus_h=[.2,.8,.2,.8]),{}),after/"cache/Y2_m_-2.pkl")
            with patch("history_models.repair.train_and_predict",side_effect=AssertionError("No fit in report finalization")):
                q=compare_saved_H(before,after,choices)
            self.assertLess(q.loc[q.metric.eq("log_loss"),"difference"].iloc[0],0)
            self.assertTrue((after/"h2_H_before_after_fixed_spec.csv").is_file())


if __name__=="__main__":unittest.main()
