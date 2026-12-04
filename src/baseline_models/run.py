"""Run training-only selection, freeze it, then open independent validation Y."""
from pathlib import Path
import json, platform, time, warnings
import joblib
import numpy as np
import pandas as pd
import sklearn, scipy
from threadpoolctl import threadpool_limits
from sklearn.exceptions import ConvergenceWarning
from .design import KEY, SETS, OUTCOMES, VERSION, SEED, SELECTION_RULE, candidates, assert_features
from .data import Source, digest, write_csv, eligible, forward_folds
from .metrics import nested_metrics
from .models import make_model, model_frame, predict
from .evaluation import scores, bootstrap, calibration


def select_models(cv):
    choices = {}
    summaries = []
    for y, d in OUTCOMES.items():
        metric = 'log_loss' if d['kind'] == 'binary' else 'mae'
        rows = cv[(cv.y_name == y) & (cv.metric_mode == 'nested')]
        stats = rows.groupby(['model_id', 'feature_set', 'family'], as_index=False)[metric].agg(['mean', 'std']).reset_index()
        stats['y_name'] = y
        stats['primary_metric'] = metric
        summaries.append(stats)
        def choose(family=None):
            s = stats[stats.feature_set.isin(['S0', 'S1', 'S2', 'S3'])].copy()
            if family:
                s = s[s.family.eq(family)]
            tolerance = .001 if d['kind'] == 'binary' else .005
            s = s[s['mean'].le(s['mean'].min() + tolerance)]
            s['complexity'] = s.feature_set.map({'S0': 0, 'S1': 1, 'S2': 2, 'S3': 3})
            s['family_rank'] = s.family.map({'linear': 0, 'hist': 1})
            return s.sort_values(['complexity', 'family_rank', 'mean', 'model_id']).iloc[0].model_id
        choices[y] = dict(selected=choose(), linear=choose('linear'), nonlinear=choose('hist'))
    return choices, pd.concat(summaries, ignore_index=True)


def prediction_rows(raw, y, spec, pred, dummy, fold, split):
    column = OUTCOMES[y]['column']
    q = raw[KEY + ['game_date']].copy()
    q['analysis_anchor_id'] = q.game_pk.astype(str) + '/' + q.at_bat_number.astype(str)
    q['prediction_id'] = y + '/' + spec['model_id'] + '/' + q.analysis_anchor_id
    q['dataset_split'], q['fold_id'], q['y_name'] = split, fold, y
    q['y_definition_version'] = 'D2_E2_interval_v1'
    q['y_true'] = raw[column].to_numpy()
    q['prediction_baseline'], q['prediction_model'] = dummy, pred
    q['model_name'], q['model_version'], q['feature_set'] = spec['model_id'], VERSION, spec['feature_set']
    q['prediction_reference_time'] = 'before_first_observation_current_PA'
    q['eligible_flag'], q['quality_flag'] = True, 'E2_core_and_Y_available'
    return q


def run(root, output, resume=False, stage='all'):
    output = Path(output)
    if not output.name.startswith('baseline_model_build_'):
        raise ValueError('Use a dedicated baseline_model_build_ output folder')
    output.mkdir(parents=True, exist_ok=True)
    cache = output / 'cache'; cache.mkdir(exist_ok=True)
    models = output / 'models'; models.mkdir(exist_ok=True)
    source = Source(root)
    train = source.load('train')
    folds = forward_folds(source.split)
    train = train.merge(folds[KEY[:1] + ['g_fold']], on='game_pk', validate='many_to_one')
    write_csv(folds, output, 'g_cv_folds')
    code_hash = {p.name: digest(p) for p in Path(__file__).parent.glob('*.py')}
    fingerprint = digest_config(dict(inputs=source.hashes, code=code_hash))
    marker = cache / 'run_fingerprint.json'
    if resume and marker.exists() and json.loads(marker.read_text())['fingerprint'] != fingerprint:
        raise ValueError('Inputs/code changed: use a new output folder or a non-resume rebuild')
    marker.write_text(json.dumps(dict(fingerprint=fingerprint, hashes=source.hashes, code=code_hash), indent=2))
    settings = dict(version=VERSION, seed=SEED, selection_rule=SELECTION_RULE, cv='3 expanding chronological outer folds, initial 40% dates; existing game folds cross-fit RE/LI strictly inside each outer training set', bootstrap_repetitions=300, binary_primary='log_loss', count_primary='mae', test_Y_used=False, threads=4, software=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, sklearn=sklearn.__version__, scipy=scipy.__version__, joblib=joblib.__version__))
    (output / 'g_run_settings.json').write_text(json.dumps(settings, indent=2))
    cv_records, provenance, training_warnings = [], [], []
    for fold in [1, 2, 3]:
        target = train[train.g_fold.eq(fold)].copy()
        reference = train[train.game_date.lt(target.game_date.min())].copy()
        assert reference.game_date.max() < target.game_date.min()
        assert not set(reference.game_pk) & set(target.game_pk)
        tx, vx, _, prov = nested_metrics(reference, target)
        provenance += [dict(outer_fold=fold, **r) for r in prov]
        for y, definition in OUTCOMES.items():
            tr = tx[eligible(tx, y)]; va = vx[eligible(vx, y)]
            yy = tr[definition['column']].to_numpy(dtype=float)
            baseline = float(yy.mean())
            for spec in candidates(definition['kind']):
                tag = f'{y}_{spec["model_id"]}_fold{fold}'
                file = cache / (tag + '.pkl')
                if resume and file.exists():
                    q, result = joblib.load(file)
                else:
                    t = time.monotonic()
                    model = make_model(spec, definition['kind'])
                    with threadpool_limits(limits=4), warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter('always', ConvergenceWarning)
                        model.fit(model_frame(tr, spec), yy)
                        pred = predict(model, model_frame(va, spec), definition['kind'])
                    for w in caught:
                        training_warnings.append(dict(stage='CV', y_name=y, model_id=spec['model_id'], fold=fold, warning=str(w.message)))
                    q = prediction_rows(va, y, spec, pred, baseline, fold, 'train_oof')
                    result = dict(y_name=y, **spec, fold_id=fold, n_train=len(tr), n=len(va), games=va.game_pk.nunique(), train_last_date=tr.game_date.max(), target_first_date=va.game_date.min(), seconds=time.monotonic() - t, convergence_warnings=len(caught), **scores(q.y_true, pred, definition['kind']))
                    joblib.dump((q, result), file)
                cv_records.append(result)
                print('CV', tag, round(result.get('log_loss', result.get('mae')), 5), flush=True)
    cv = pd.DataFrame(cv_records)
    choices, summary = select_models(cv)
    write_csv(cv, output, 'g_cv_results')
    write_csv(summary, output, 'g_cv_model_summary')
    frozen = dict(choices=choices, rule=SELECTION_RULE, input_hashes=source.hashes.copy(), code_hashes=code_hash, validation_Y_accessed=False)
    frozen_path = output / 'g_selection_frozen.json'
    if resume and frozen_path.exists():
        if json.loads(frozen_path.read_text()) != frozen:
            raise ValueError('Frozen selection differs; validation cannot be used to revise selection')
    frozen_path.write_text(json.dumps(frozen, indent=2))
    print('SELECTION FROZEN', choices, flush=True)
    if stage == 'cv':
        return
    # Validation labels are first loaded only after the above frozen selection exists.
    validation = source.load('validation')
    tx, vx, mapper, prov = nested_metrics(train, validation)
    provenance += [dict(outer_fold='validation', **r) for r in prov]
    write_csv(pd.DataFrame(provenance), output, 'g_metric_provenance')
    eligibility = []
    for partition, frame in [('train', train), ('validation', validation)]:
        for y, d in OUTCOMES.items():
            q = frame[KEY + ['game_date', 'core_analysis_eligible', 'core_exclusion_reasons', 'is_completed', 'history_window_complete_3pa', 'history_window_complete_5pa']].copy()
            q['y_name'], q['dataset_split'] = y, partition
            q['eligible_S'] = eligible(frame, y)
            q['missing_Y'] = frame[d['column']].isna()
            q['g_fold'] = frame.g_fold if partition == 'train' else -2
            q['provisional_H_common'] = q.eligible_S & frame.history_window_complete_5pa.eq(True)
            q['reason'] = np.select([~frame.core_analysis_eligible.eq(True), ~frame.is_completed.eq(1), frame[d['column']].isna()], ['outside_E2_core', 'incomplete_PA', 'missing_or_censored_Y'], 'included')
            q['missing_fixed_window'] = ~frame['future_window_complete_' + ('3pa' if y == 'Y2' else '5pa')].eq(True) if y in ['Y2', 'Y3'] else False
            eligibility.append(q)
    eligibility = pd.concat(eligibility, ignore_index=True)
    write_csv(eligibility, output, 'g_analysis_eligibility')
    checks, registry, validation_results, calibration_rows, subgroups, importances, category_audits = [], [], [], [], [], [], []
    def check(name, actual, expected=True):
        checks.append(dict(check=name, actual=actual, expected=expected, passed=bool(actual == expected)))
    final_prediction_files = []
    for y, definition in OUTCOMES.items():
        tr = tx[eligible(tx, y)]; va = vx[eligible(vx, y)]
        baseline = float(tr[definition['column']].mean())
        for spec in candidates(definition['kind']):
            model_id = spec['model_id']; tag = y + '_' + model_id
            final_cache = cache / (tag + '_validation.pkl')
            model_path = models / (tag + '.joblib')
            if resume and final_cache.exists() and model_path.exists():
                q, result, model_info, extra = joblib.load(final_cache)
                bundle = joblib.load(model_path)
                model = bundle['pipeline']
            else:
                t = time.monotonic()
                model = make_model(spec, definition['kind'])
                with threadpool_limits(limits=4), warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always', ConvergenceWarning)
                    model.fit(model_frame(tr, spec), tr[definition['column']].astype(float))
                    pred = predict(model, model_frame(va, spec), definition['kind'])
                for w in caught:
                    training_warnings.append(dict(stage='final_train', y_name=y, model_id=model_id, warning=str(w.message)))
                q = prediction_rows(va, y, spec, pred, baseline, -2, 'validation')
                result = dict(y_name=y, **spec, partition='validation', selected=model_id == choices[y]['selected'], n=len(q), games=q.game_pk.nunique(), n_train=len(tr), seconds=time.monotonic() - t, **scores(q.y_true, pred, definition['kind']))
                if model_id in [choices[y]['selected'], 'dummy']:
                    result.update(bootstrap(q, definition['kind']))
                model_info = dict(y_name=y, **spec, version=VERSION, feature_columns=';'.join(SETS[spec['feature_set']]), n_train=len(tr), fit_games=tr.game_pk.nunique(), train_min_date=tr.game_date.min(), train_max_date=tr.game_date.max(), model_path=str(model_path.relative_to(output)), hyperparameters=json.dumps(model.get_params()['estimator'].get_params(), default=str, sort_keys=True), preprocessing='fold median + missing indicators; scale; rare OHE min20/max64; unknown pooled or all-zero', selection_source='training forward CV only', convergence_warnings=len(caught))
                bundle = dict(pipeline=model, metric_mapper=mapper, spec=spec, outcome=definition, version=VERSION, feature_columns=SETS[spec['feature_set']], source_hashes=frozen['input_hashes'])
                joblib.dump(bundle, model_path, compress=3)
                extra = dict()
                joblib.dump((q, result, model_info, extra), final_cache)
            check('probability_or_nonnegative_' + tag, bool(np.isfinite(q.prediction_model).all() and q.prediction_model.ge(0).all() and (definition['kind'] != 'binary' or q.prediction_model.le(1).all())))
            loaded = joblib.load(model_path)
            with threadpool_limits(limits=4):
                reproduced = predict(loaded['pipeline'], model_frame(loaded['metric_mapper'].transform(va.head(50)), spec), definition['kind'])
            check('model_reload_' + tag, bool(np.allclose(reproduced, q.prediction_model.head(50), rtol=0, atol=1e-12)))
            registry.append(model_info); validation_results.append(result)
            final_prediction_files.append(final_cache)
            if definition['kind'] == 'binary':
                cal = calibration(q.y_true.to_numpy(), q.prediction_model.to_numpy())
                cal['y_name'], cal['model_id'], cal['partition'] = y, model_id, 'validation'
                calibration_rows.append(cal)
            for c in ['batter_start', 'pitcher_start']:
                known = set(tr[c].dropna())
                category_audits.append(dict(y_name=y, model_id=model_id, variable=c, validation_n=len(va), unknown_n=int((~va[c].isin(known)).sum()), train_categories=len(known), encoding_cap=64, min_frequency=20))
            if model_id == choices[y]['selected']:
                subgroup_analysis(va, q, y, definition['kind'], subgroups)
            if spec['family'] == 'linear' and spec['metric_mode'] == 'nested':
                coef = np.asarray(getattr(model['estimator'], 'coef_', [])).ravel()
                names = model['preprocessing'].get_feature_names_out()
                importances += [dict(y_name=y, model_id=model_id, feature=str(c), method='standardized_logit_or_log_count_coefficient', importance=float(v)) for c, v in zip(names, coef)]
            if model_id in [choices[y]['selected'], choices[y]['nonlinear']] and spec['family'] == 'hist':
                with threadpool_limits(limits=4):
                    importances += permutation_importance_train_oof(cache, source, train, folds, y, spec)
            print('VALIDATION', tag, round(result.get('log_loss', result.get('mae')), 5), flush=True)
    write_csv(pd.DataFrame(registry), output, 'g_model_registry')
    write_csv(pd.DataFrame(validation_results), output, 'g_validation_results')
    write_csv(pd.concat(calibration_rows, ignore_index=True), output, 'g_calibration_results')
    write_csv(pd.DataFrame(subgroups), output, 'g_subgroup_results')
    write_csv(pd.DataFrame(importances), output, 'g_feature_importance')
    write_csv(pd.DataFrame(category_audits), output, 'g_player_category_audit')
    write_csv(pd.DataFrame(training_warnings, columns=['stage', 'y_name', 'model_id', 'fold', 'warning']), output, 'g_training_warnings')
    # Stream large outputs; no full-season multi-model prediction matrix in memory.
    assemble_predictions(cache, output, 'g_predictions_train_oof', cv=True)
    assemble_predictions(cache, output, 'g_predictions_validation', cv=False)
    from .reporting import finalize_reports
    finalize_reports(source, output, train, validation, eligibility, folds, cv, pd.DataFrame(validation_results), choices, checks, registry, pd.DataFrame(subgroups), settings)
    check('source_files_unchanged', all(digest(path) == h for path, h in source.hashes.items()))
    check('test_outcomes_excluded', not bool(source.outcome_games & set(source.split.loc[source.split.dataset_split.eq('test'), 'game_pk'])))
    write_csv(pd.DataFrame(checks), output, 'g_validation_checks')
    if not all(c['passed'] for c in checks):
        raise ValueError('Phase G validation failed')
    print('PHASE G COMPLETE', len(checks), 'checks', flush=True)


def digest_config(data):
    import hashlib
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def assemble_predictions(cache, output, name, cv):
    files = sorted(cache.glob('*_fold*.pkl' if cv else '*_validation.pkl'))
    path = output / (name + '.csv'); tmp = path.with_suffix('.tmp')
    with tmp.open('w') as stream:
        for i, file in enumerate(files):
            q = joblib.load(file)[0]
            q.to_csv(stream, index=False, header=i == 0, float_format='%.12g')
    tmp.replace(path)


def subgroup_analysis(raw, predictions, y, kind, records):
    groups = {
        'inning': raw.inning, 'phase': pd.cut(raw.inning, [0, 3, 6, 9], labels=['early', 'middle', 'late']),
        'side': raw.inning_topbot, 'margin': raw.score_diff, 'score_state': np.sign(raw.score_diff),
        'WE': pd.cut(raw.batting_we_before, [0, .2, .4, .6, .8, 1], include_lowest=True),
        'LI': pd.cut(raw.li_before, [0, .85, 2, np.inf], include_lowest=True),
        'outs': raw.outs_before, 'base': raw.runner_state, 'home': raw.is_home_batting,
        'batter_hand': raw.stand, 'pitcher_hand': raw.p_throws,
        'low_sample_LI': raw.li_nested_low_sample, 'legacy_low_sample_LI': raw.li_low_sample_flag,
    }
    for label, values in groups.items():
        series = pd.Series(np.asarray(values), index=np.arange(len(raw))).astype(str)
        for value in sorted(series.unique()):
            ix = np.flatnonzero(series.eq(value))
            q = predictions.iloc[ix]
            records.append(dict(y_name=y, group=label, level=value, n=len(ix), games=q.game_pk.nunique(), small_sample=len(ix) < 200 or q.game_pk.nunique() < 20, **scores(q.y_true, q.prediction_model, kind)))


def permutation_importance_train_oof(cache, source, train, folds, y, spec):
    """Interpret frozen nonlinear candidate on last training OOF fold, never retune."""
    file = cache / (y + '_' + spec['model_id'] + '_permutation.json')
    if file.exists():
        return json.loads(file.read_text())
    target = train[train.g_fold.eq(3)]
    reference = train[train.game_date.lt(target.game_date.min())]
    tx, vx, _, _ = nested_metrics(reference, target)
    tr, va = tx[eligible(tx, y)], vx[eligible(vx, y)]
    d = OUTCOMES[y]
    model = make_model(spec, d['kind'])
    model.fit(model_frame(tr, spec), tr[d['column']])
    # Deterministic cap on interpretation cost; all predictive scores use all rows.
    va = va.sample(n=min(4000, len(va)), random_state=SEED)
    x = model_frame(va, spec); yy = va[d['column']]
    key = 'log_loss' if d['kind'] == 'binary' else 'mae'
    base = scores(yy, predict(model, x, d['kind']), d['kind'])[key]
    rng = np.random.default_rng(SEED)
    rows = []
    for c in x:
        differences = []
        for _ in range(3):
            shuffled = x.copy(); shuffled[c] = rng.permutation(shuffled[c].to_numpy())
            differences.append(scores(yy, predict(model, shuffled, d['kind']), d['kind'])[key] - base)
        rows.append(dict(y_name=y, model_id=spec['model_id'], feature=c, method='training_fold3_permutation_loss_increase', importance=float(np.mean(differences)), sd=float(np.std(differences)), n=len(x)))
    file.write_text(json.dumps(rows, indent=2))
    return rows
