"""Independent saved-output audit and paired selected-vs-Dummy intervals."""
from pathlib import Path
import argparse, json, sys
import numpy as np
import pandas as pd
import joblib
from threadpoolctl import threadpool_limits
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here if (here / 'baseline_models').exists() else here.parent / 'src'))
from baseline_models.data import Source, digest, write_csv
from baseline_models.design import OUTCOMES, ALLOWED, SETS, SEED
from baseline_models.models import predict, model_frame


def audit(root, output):
    source = Source(root)
    frozen = json.loads((output / 'g_selection_frozen.json').read_text())
    registry = pd.read_csv(output / 'g_model_registry.csv')
    performance = pd.read_csv(output / 'g_validation_results.csv')
    validation = source.load('validation')
    records = []
    def check(name, passed):
        records.append(dict(check=name, passed=bool(passed)))
    train_games = set(source.split.loc[source.split.dataset_split.eq('train'), 'game_pk'])
    raw_rows = sum(len(chunk) for chunk in pd.read_csv(source.root / 'statcast_2026_regular_season_raw.csv', usecols=['game_pk'], chunksize=100000))
    check('raw_rows_716792', raw_rows == 716792)
    check('input_hashes_match_frozen_training_selection', all(digest(p) == h for p, h in frozen['input_hashes'].items()))
    check('selection_not_based_on_validation_Y', frozen['validation_Y_accessed'] is False)
    # Independently reconstruct target PA numbers from completed offensive sequence.
    seq = pd.read_csv(source.base / 'sequence_build_20261127/research_pa_2026_sequence.csv', usecols=['game_pk', 'at_bat_number', 'batting_team', 'is_completed'])
    allowed_games = set(source.split.loc[source.split.dataset_split.isin(['train', 'validation']), 'game_pk'])
    seq = seq[seq.game_pk.isin(allowed_games) & seq.is_completed.eq(1)].sort_values(['game_pk', 'at_bat_number'])
    group = seq.groupby(['game_pk', 'batting_team'])
    for h in [1, 3, 5]:
        seq['expected_h' + str(h)] = group.at_bat_number.shift(-(h - 1))
    for partition in ['train', 'validation']:
        anchors = source.read(source.rebuilt / 'future_outcome_build_20261127/future_outcome_Y_2026.csv', ['at_bat_number', 'target_h1_at_bat_number', 'target_h3_at_bat_number', 'target_h5_at_bat_number', 'Y_current_pa_reached', 'Y_h1_reached'], partition, True)
        anchors = anchors.merge(seq, on=['game_pk', 'at_bat_number'], how='inner', validate='one_to_one')
        for h in [1, 3, 5]:
            a, b = anchors['target_h' + str(h) + '_at_bat_number'], anchors['expected_h' + str(h)]
            check(partition + '_target_PA_h' + str(h), ((a.eq(b)) | (a.isna() & b.isna())).all())
        observed = anchors[['Y_current_pa_reached', 'Y_h1_reached']].dropna()
        check(partition + '_current_PA_equals_first_future_PA', observed.iloc[:, 0].eq(observed.iloc[:, 1]).all())
    for row in registry.itertuples():
        bundle = joblib.load(output / row.model_path)
        spec = bundle['spec']; definition = bundle['outcome']
        q = joblib.load(output / 'cache' / f'{row.y_name}_{row.model_id}_validation.pkl')[0]
        raw = validation.set_index(['game_pk', 'at_bat_number']).loc[list(zip(q.game_pk, q.at_bat_number))].reset_index()
        x = model_frame(bundle['metric_mapper'].transform(raw), spec)
        with threadpool_limits(limits=4):
            pred = predict(bundle['pipeline'], x, definition['kind'])
        check('full_model_reload_' + row.y_name + '_' + row.model_id, np.allclose(pred, q.prediction_model, rtol=0, atol=1e-12))
        check('whitelist_' + row.y_name + '_' + row.model_id, set(bundle['pipeline'].feature_names_in_) <= ALLOWED)
        check('metric_fit_only_training_' + row.y_name + '_' + row.model_id, set(bundle['metric_mapper'].fit_games_) == train_games)
    paired = []
    for y, d in OUTCOMES.items():
        mid = frozen['choices'][y]['selected']
        q = joblib.load(output / 'cache' / f'{y}_{mid}_validation.pkl')[0]
        ref = joblib.load(output / 'cache' / f'{y}_dummy_validation.pkl')[0]
        check(y + '_selected_dummy_same_keys', q[['game_pk', 'at_bat_number']].equals(ref[['game_pk', 'at_bat_number']]))
        yy = q.y_true.to_numpy(); p = q.prediction_model.to_numpy(); base = ref.prediction_model.to_numpy()
        if d['kind'] == 'binary':
            loss = -(yy * np.log(np.clip(p, 1e-12, 1)) + (1 - yy) * np.log(np.clip(1 - p, 1e-12, 1)))
            base_loss = -(yy * np.log(base) + (1 - yy) * np.log(1 - base))
            metric = 'log_loss'
            independent = [loss.mean(), np.mean((p - yy) ** 2)]
            saved = performance[(performance.y_name == y) & (performance.model_id == mid)].iloc[0]
            check(y + '_independent_metric_calculation', np.allclose(independent, [saved.log_loss, saved.brier], atol=1e-11))
        else:
            loss, base_loss = abs(p - yy), abs(base - yy)
            metric = 'mae'
            saved = performance[(performance.y_name == y) & (performance.model_id == mid)].iloc[0]
            check(y + '_independent_metric_calculation', np.allclose([loss.mean(), np.sqrt(np.mean((p - yy) ** 2))], [saved.mae, saved.rmse], atol=1e-11))
        games, ix = np.unique(q.game_pk, return_inverse=True)
        counts = np.bincount(ix)
        totals = np.bincount(ix, weights=loss - base_loss)
        rng = np.random.default_rng(SEED)
        differences = []
        for _ in range(300):
            draw = rng.integers(0, len(games), len(games))
            differences.append(totals[draw].sum() / counts[draw].sum())
        paired.append(dict(y_name=y, selected_model=mid, metric=metric, n=len(q), games=len(games), selected=loss.mean(), dummy=base_loss.mean(), difference_selected_minus_dummy=(loss - base_loss).mean(), ci_low=np.quantile(differences, .025), ci_high=np.quantile(differences, .975), interpretation='negative = improvement; fixed models, paired game bootstrap300'))
    write_csv(pd.DataFrame(paired), output, 'g_paired_dummy_comparison')
    check('all_requested_20_csv_exist', all((output / (n + '.csv')).exists() for n in ['g_dataset_manifest', 'g_outcome_definition', 'g_feature_inventory', 'g_feature_sets', 'g_analysis_eligibility', 'g_cv_folds', 'g_preprocessing_spec', 'g_model_registry', 'g_cv_results', 'g_validation_results', 'g_predictions_train_oof', 'g_predictions_validation', 'g_calibration_results', 'g_subgroup_results', 'g_feature_importance', 'g_error_analysis', 'g_comparison_contract', 'g_handoff_to_h', 'g_validation_checks', 'g_summary']))
    original = pd.read_csv(output / 'g_validation_checks.csv')
    check('all_pipeline_checks_pass', original.passed.eq(True).all())
    write_csv(pd.DataFrame(records), output, 'g_independent_validation')
    print(pd.DataFrame(paired).to_string(index=False))
    print('Independent checks', len(records), 'failed', sum(not r['passed'] for r in records))
    if not all(r['passed'] for r in records):
        raise ValueError('Independent G audit failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--config', type=Path, required=True)
    args = parser.parse_args()
    root = Path(json.loads(args.config.read_text())['data_root'])
    audit(root, root / 'research_pa_2026_build/baseline_model_build_20261204')
