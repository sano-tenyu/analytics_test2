import json
import unittest
from pathlib import Path
import pandas as pd

R=Path(__file__).resolve().parents[1]/'output/phase_k_r3_2_r_reconstruction_20261219'
D=R/'05_reconstructed_datasets_v2'

@unittest.skipUnless(D.exists(),'reconstruction output unavailable')
class ReconstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.appearances=pd.read_csv(D/'pitcher_appearances.csv.gz')
        cls.bf=pd.read_csv(D/'batters_faced_definitions.csv.gz')
        cls.comp=pd.read_csv(D/'official_boxscore_comparison.csv.gz')
        cls.venue=pd.read_csv(R/'02_venue_repair/venue_reconstructed.csv')
        cls.events=pd.read_csv(D/'pitcher_appearance_events.csv.gz',usecols=['game_pk','appearance_id','event_id','event_order','play_terminal','play_result','pa_terminal','pa_result','is_physical_pitch','outs_before','outs_after'])
    def test_fixed_split(self):
        self.assertEqual(self.venue.dataset_split.value_counts().to_dict(),{'train':1705,'validation':364})
    def test_complete_venue(self):
        self.assertTrue(self.venue.game_pk.is_unique)
        self.assertFalse(self.venue.venue_id.isna().any())
        self.assertFalse(self.venue.conflict.any())
    def test_event_key_uniqueness(self):
        self.assertTrue(self.events.event_id.is_unique)
        self.assertFalse(self.events.duplicated(['game_pk','event_order']).any())
    def test_event_count(self):
        self.assertEqual(len(self.events),703144)
    def test_runner_only_play_retained(self):
        runner=self.events[self.events.play_terminal&~self.events.pa_terminal]
        self.assertGreater(len(runner),0)
        self.assertEqual(int(runner.play_result.eq('other_out').sum()),13)
    def test_runner_only_not_pa(self):
        self.assertFalse(self.events.loc[self.events.pa_terminal,'pa_result'].eq('other_out').any())
    def test_official_bf(self):
        self.assertEqual(len(self.bf),17577)
        self.assertTrue(self.bf.scoring_rule_difference.eq(0).all())
    def test_actual_vs_attributed_bf(self):
        self.assertEqual(int(self.bf.terminal_difference.ne(0).sum()),20)
        self.assertTrue(self.bf.scoring_rule_difference.eq(0).all())
    def test_official_outs_and_pitches(self):
        for m in ['outs','numberOfPitches']:
            self.assertTrue(self.comp.loc[self.comp.metric.eq(m),'status'].eq('match').all())
    def test_out_monotonic(self):
        self.assertTrue(self.events.outs_after.ge(self.events.outs_before).all())
    def test_nonappearances(self):
        rows=pd.read_csv(D/'official_nonappearance_registry.csv.gz')
        self.assertEqual(len(rows),2)
        self.assertTrue(rows.gamesPitched.eq(0).all())
        self.assertFalse(self.appearances.appearance_id.isin(rows.appearance_id).any())
        admin=self.events.loc[~self.events.appearance_id.isin(self.appearances.appearance_id)]
        self.assertFalse(admin.is_physical_pitch.any())
        self.assertFalse(admin.pa_terminal.any())
    def test_PA_complete_matches_legacy(self):
        v=pd.read_csv(R/'07_shy_reconstruction/v2/completion_comparison.csv')
        self.assertTrue(v.old_only.eq(0).all() and v.new_only.eq(0).all())
        self.assertEqual(v.new_event_completed.sum(),156555)
    def test_independent_metrics(self):
        v=pd.read_csv(R/'06_metric_recalculation/v2/metric_comparison.csv')
        self.assertTrue(v.mismatch.eq(0).all())
        w=pd.read_csv(R/'06_metric_recalculation/v2/RE24_PA_independent_comparison.csv')
        self.assertEqual(w.both.iloc[0],156542)
        self.assertEqual(w.mismatch.iloc[0],0)
    def test_P06_denominator(self):
        q=pd.read_csv(R/'09_pitcher_hypotheses/P06_cohorts.csv.gz',usecols=['P06_A','P06_B','P06_C'])
        self.assertEqual(int(q.P06_A.sum()),1674)
        self.assertEqual(int(q.P06_B.sum()),4244)
    def test_shy_reconstruction(self):
        for split in ['train','validation']:
            for name in ['history','future']:
                q=pd.read_csv(R/'07_shy_reconstruction/v2'/f'{split}_{name}_rebuild_comparison.csv')
                self.assertTrue(q.different.eq(0).all())
    def test_corrected_pitch_runner_and_outs(self):
        import hashlib,joblib
        for split,game,pa,pitch,outs,base in [('train',823854,16,2,2,'001'),('validation',823263,73,7,1,'000')]:
            path=R/'07_shy_reconstruction/v3'/f'{split}_reconstructed.joblib'
            with path.open('rb') as f:
                self.assertEqual(hashlib.file_digest(f,'sha256').hexdigest(),path.with_suffix('.joblib.sha256').read_text())
            _,raw,now=joblib.load(path)
            a=raw.loc[raw.game_pk.eq(game)&raw.at_bat_number.eq(pa)&raw.pitch_number.eq(pitch)].iloc[0]
            b=now.loc[now.game_pk.eq(game)&now.at_bat_number.eq(pa)&now.pitch_number.eq(pitch)].iloc[0]
            self.assertEqual(int(a.outs_when_up),outs)
            self.assertEqual(int(b.outs_before),outs)
            self.assertEqual(b.runner_state,base)
            self.assertEqual(''.join(str(int(pd.notna(a[f'on_{i}b']))) for i in [1,2,3]),base)
if __name__=='__main__':unittest.main()
