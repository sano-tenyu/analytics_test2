"""Leakage, time ordering, score and serialization regression tests."""
from pathlib import Path
import sys, tempfile, unittest
import joblib
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from baseline_models.design import assert_features, candidates, SETS
from baseline_models.data import forward_folds, eligible
from baseline_models.metrics import StateMetrics, nested_metrics
from baseline_models.models import make_model, predict
from baseline_models.evaluation import scores, bootstrap
from baseline_models.run import select_models


def sample(n=80):
    return pd.DataFrame(dict(game_pk=np.repeat(np.arange(n // 4), 4), game_date=np.repeat(pd.date_range('2026-04-01', periods=n // 4).astype(str), 4), at_bat_number=np.tile([1, 2, 3, 4], n // 4), inning=1, inning_topbot='Top', score_diff=0, outs_before=0, runner_state='000', base_out_state='0_000', is_completed=1, half_inning_end_reason='three_outs', Y_current_half_inning_remaining_runs=np.arange(n) % 3, wpa_batting=.01 + .01 * (np.arange(n) % 2), we_after_confirmed_flag=True, fold_id=np.repeat(np.arange(n // 4) % 5, 4), core_analysis_eligible=True, Y_next_3pa_score_flag=np.arange(n) % 2))


class PhaseGTests(unittest.TestCase):
    def test_feature_whitelist_blocks_outcomes_history_and_ids(self):
        for c in ['Y_win', 're24', 'wpa_batting', 'hits_last_3pa', 'game_pk', 'at_bat_number', 'future_window_complete_3pa']:
            with self.assertRaises(ValueError):
                assert_features([c])
        for s in SETS.values():
            assert_features(s)

    def test_forward_folds_never_share_game_or_date(self):
        p = sample().drop_duplicates('game_pk'); p['dataset_split'] = 'train'
        f = forward_folds(p)
        for i in [1, 2, 3]:
            valid = f[f.g_fold.eq(i)]; train = f[f.game_date.lt(valid.game_date.min())]
            self.assertLess(train.game_date.max(), valid.game_date.min())
            self.assertFalse(set(train.game_pk) & set(valid.game_pk))
        self.assertTrue(f.game_pk.is_unique)

    def test_missing_y_not_zero(self):
        p = sample(); p.loc[0, 'Y_next_3pa_score_flag'] = np.nan
        self.assertFalse(eligible(p, 'Y2').iloc[0])
        self.assertTrue(eligible(p, 'Y2').iloc[1])

    def test_metric_target_labels_cannot_change_features(self):
        p = sample(); train, target = p.iloc[:60], p.iloc[60:].copy()
        tx, a, _, _ = nested_metrics(train, target)
        target['wpa_batting'] = 999; target['Y_current_half_inning_remaining_runs'] = 999
        _, b, _, _ = nested_metrics(train, target)
        np.testing.assert_allclose(a[['re_before', 'li_before']], b[['re_before', 'li_before']])

    def test_own_inner_fold_labels_cannot_change_own_metric(self):
        p = sample(); train, target = p.iloc[:60].copy(), p.iloc[60:]
        a, _, _, _ = nested_metrics(train, target)
        p2 = train.copy(); mask = p2.fold_id.eq(0)
        p2.loc[mask, 'Y_current_half_inning_remaining_runs'] = 999
        p2.loc[mask, 'wpa_batting'] = 999
        b, _, _, _ = nested_metrics(p2, target)
        np.testing.assert_allclose(a.loc[mask, ['re_before', 'li_before']], b.loc[mask, ['re_before', 'li_before']])

    def test_metric_overlap_rejected(self):
        p = sample()
        with self.assertRaises(ValueError):
            nested_metrics(p, p)

    def test_scores_known_values(self):
        r = scores([0, 1], [.5, .5], 'binary')
        self.assertAlmostEqual(r['log_loss'], np.log(2))
        self.assertAlmostEqual(r['brier'], .25)
        r = scores([0, 2], [1, 1], 'count')
        self.assertAlmostEqual(r['mae'], 1)
        self.assertAlmostEqual(r['rmse'], 1)

    def test_bootstrap_reproducible(self):
        p = pd.DataFrame(dict(game_pk=[1, 1, 2, 2, 3, 3], y_true=[0, 1, 0, 1, 1, 0], prediction_model=[.2, .6, .3, .7, .4, .1]))
        self.assertEqual(bootstrap(p, 'binary', 10), bootstrap(p, 'binary', 10))

    def test_pipeline_unknown_categories_and_reload(self):
        p = sample(); p.loc[0, 'score_diff'] = np.nan
        spec = candidates('binary')[1]
        m = make_model(spec, 'binary'); cols = SETS[spec['feature_set']]
        m.fit(p[cols], np.arange(len(p)) % 2)
        val = p.iloc[:3].copy(); val['runner_state'] = 'unknown'
        pred = predict(m, val[cols], 'binary')
        self.assertTrue(((pred >= 0) & (pred <= 1)).all())
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'model.joblib'; joblib.dump(m, file)
            np.testing.assert_array_equal(pred, predict(joblib.load(file), val[cols], 'binary'))
        self.assertLess(m['preprocessing'].named_transformers_['numeric']['impute'].statistics_[0], 999)

    def test_validation_predict_does_not_refit_preprocessing(self):
        p = sample(); spec = candidates('binary')[1]; cols = SETS['S0']
        model = make_model(spec, 'binary').fit(p[cols], np.arange(len(p)) % 2)
        imputer = model['preprocessing'].named_transformers_['numeric']['impute']
        before = imputer.statistics_.copy()
        changed = p[cols].copy(); changed['score_diff'] = 100000
        predict(model, changed, 'binary')
        np.testing.assert_array_equal(before, imputer.statistics_)

    def test_loader_rejects_final_test_outcomes(self):
        from baseline_models.data import Source
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'research_pa_2026_build/metric_build_20261127'
            folder.mkdir(parents=True)
            pd.DataFrame(dict(game_pk=[1, 2, 3], dataset_split=['train', 'validation', 'test'])).to_csv(folder / 'game_split_2026.csv', index=False)
            file = Path(d) / 'outcomes.csv'
            pd.DataFrame(dict(game_pk=[1, 2, 3], Y=[1, 888, 999])).to_csv(file, index=False)
            from baseline_models.safe_input import prepare
            import os
            from unittest.mock import patch
            safe = Path(d) / 'safe'
            prepare([file], folder/'game_split_2026.csv', safe)
            with patch.dict(os.environ, {'MLB_SAFE_INPUTS_ROOT': str(safe)}):
                source = Source(d)
            self.assertEqual(source.read(file, ['Y'], 'train', True).Y.tolist(), [1])
            with self.assertRaises(ValueError):
                source.read(file, ['Y'], 'test', True)

    def test_entrypoint_protects_prior_stages_and_frozen_output(self):
        import json, subprocess
        parent = Path(__file__).resolve().parents[1]
        entry = parent / 'run_phase_g.py' if (parent / 'run_phase_g.py').exists() else parent / 'scripts/run_phase_g.py'
        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / 'paths.json'; config.write_text(json.dumps({'data_root': d}))
            frozen = Path(d) / 'baseline_model_build_test'; frozen.mkdir()
            marker = frozen / 'g_selection_frozen.json'; marker.write_text('protected')
            for output in [Path(d) / 'state_build_20261127', frozen]:
                result = subprocess.run([sys.executable, str(entry), '--config', str(config), '--output', str(output)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
            self.assertEqual(marker.read_text(), 'protected')

    def test_selection_excludes_fixed_metric_sensitivity(self):
        rows = []
        from baseline_models.design import OUTCOMES
        for y in OUTCOMES:
            for spec in [dict(model_id='linear_S0', feature_set='S0', family='linear', metric_mode='nested'), dict(model_id='hist_S1', feature_set='S1', family='hist', metric_mode='nested'), dict(model_id='fixed', feature_set='S1', family='linear', metric_mode='fixed_sensitivity')]:
                for f in [1, 2, 3]:
                    rows.append(dict(y_name=y, fold_id=f, log_loss=.1 if spec['model_id'] == 'fixed' else .5, mae=.1 if spec['model_id'] == 'fixed' else .5, **spec))
        choices, _ = select_models(pd.DataFrame(rows))
        self.assertTrue(all(v['selected'] == 'linear_S0' for v in choices.values()))


if __name__ == '__main__':
    unittest.main()
