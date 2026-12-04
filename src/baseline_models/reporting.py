"""Persist audit, H comparison contract, plots and Japanese research reports."""
from pathlib import Path
import json, os, tempfile
import numpy as np
import pandas as pd
from .design import SETS, ALLOWED, CATEGORICAL, OUTCOMES, VERSION, SELECTION_RULE, assert_features
from .data import write_csv
from .evaluation import bootstrap


def md_table(frame):
    q = frame.copy().head(100)
    for c in q.select_dtypes(include='number'):
        q[c] = q[c].map(lambda v: f'{v:.6g}' if pd.notna(v) else '')
    return '| ' + ' | '.join(q.columns) + ' |\n|' + '|'.join(['---'] * len(q.columns)) + '|\n' + '\n'.join('| ' + ' | '.join(str(v).replace('|', '/') for v in row) + ' |' for row in q.fillna('').itertuples(index=False, name=None))


def finalize_reports(source, output, train, validation, eligibility, folds, cv, results, choices, checks, registry, subgroups, settings):
    def check(name, actual, expected=True):
        checks.append(dict(check=name, actual=actual, expected=expected, passed=bool(actual == expected)))
    # Structural checks inspect only keys / eligibility on all partitions.
    global_keys = pd.read_csv(source.base / 'sequence_build_20261127/research_pa_2026_sequence.csv', usecols=['game_pk', 'at_bat_number', 'is_completed'])
    global_eligible = pd.read_csv(source.e2 / 'analysis_eligibility_2026.csv', usecols=['core_analysis_eligible'])
    check('all_games', global_keys.game_pk.nunique(), 2429)
    check('all_observed_PA', len(global_keys), 184288)
    check('completed_PA', int(global_keys.is_completed.sum()), 183849)
    check('global_core_PA', int(global_eligible.core_analysis_eligible.eq(True).sum()), 148738)
    check('all_PA_keys_unique', not global_keys.duplicated(['game_pk', 'at_bat_number']).any())
    check('split_game_unique', source.split.game_pk.is_unique)
    for split, n in [('train', 1705), ('validation', 364), ('test', 360)]:
        check('split_' + split, int(source.split.dataset_split.eq(split).sum()), n)
    check('train_observed', len(train), 129289)
    check('train_core', int(train.core_analysis_eligible.eq(True).sum()), 103808)
    check('train_validation_disjoint', not bool(set(train.game_pk) & set(validation.game_pk)))
    check('all_first_pitch_observed', bool(train.state_reference_pitch_number.eq(1).all() and validation.state_reference_pitch_number.eq(1).all()))
    check('all_start_count_zero', not bool(train.nonzero_start_count_flag.eq(True).any() or validation.nonzero_start_count_flag.eq(True).any()))
    for f in [1, 2, 3]:
        ev = train[train.g_fold.eq(f)]; fit = train[train.game_date.lt(ev.game_date.min())]
        check(f'forward_fold_{f}_time', bool(fit.game_date.max() < ev.game_date.min()))
        check(f'forward_fold_{f}_game_disjoint', not bool(set(fit.game_pk) & set(ev.game_pk)))
    for c in ALLOWED:
        assert_features([c])
    check('features_explicit_whitelist', all(set(SETS[s]) <= ALLOWED for s in SETS))
    for y, d in OUTCOMES.items():
        for partition, frame in [('train', train), ('validation', validation)]:
            if y in ['Y2', 'Y3']:
                n = '3pa' if y == 'Y2' else '5pa'
                incomplete = ~frame['future_window_complete_' + n].eq(True)
                check(y + '_' + partition + '_incomplete_window_not_zero', bool(frame.loc[incomplete, d['column']].isna().all()))
            vals = frame[d['column']].dropna()
            check(y + '_' + partition + '_valid_outcome', bool(vals.isin([0, 1]).all()) if d['kind'] == 'binary' else bool(vals.ge(0).all() and vals.eq(np.floor(vals)).all()))
    # Read saved prediction streams, checking model-specific counts and keys in each shard.
    total_rows = {}
    for name, split in [('g_predictions_train_oof', 'train_oof'), ('g_predictions_validation', 'validation')]:
        counts = {}; total = 0; columns = pd.read_csv(output / (name + '.csv'), nrows=0).columns
        for chunk in pd.read_csv(output / (name + '.csv'), chunksize=100000):
            check(name + f'_chunk_{total}_split', bool(chunk.dataset_split.eq(split).all()))
            check(name + f'_chunk_{total}_no_test_games', not bool(set(chunk.game_pk) & set(source.split.loc[source.split.dataset_split.eq('test'), 'game_pk'])))
            total += len(chunk)
            for key, n in chunk.groupby(['y_name', 'model_name']).size().items():
                counts[key] = counts.get(key, 0) + n
        expected = cv.groupby(['y_name', 'model_id']).n.sum().to_dict() if split == 'train_oof' else results.set_index(['y_name', 'model_id']).n.to_dict()
        check(name + '_saved_counts', counts == expected)
        total_rows[name] = total
    # Uniqueness / same comparison population are checked on cached complete model shards.
    for y in OUTCOMES:
        target_keys = None
        for file in sorted((output / 'cache').glob(y + '_*_validation.pkl')):
            import joblib
            q = joblib.load(file)[0]
            keys = list(zip(q.game_pk, q.at_bat_number))
            check('unique_' + file.stem, q.prediction_id.is_unique)
            if target_keys is None:
                target_keys = keys
            check('same_population_' + file.stem, keys == target_keys)
    definitions, summaries = [], []
    for y, d in OUTCOMES.items():
        definitions.append(dict(y_name=y, **d, definition_version='D2_E2_interval_v1', anchor='before_first_observation_current_PA', missing='censoring/absence remains NaN; no zero fill', fixed_window='same offensive team across halves within same game' if y in ['Y2', 'Y3'] else 'actual PA/half boundary', primary_metric='log_loss' if d['kind'] == 'binary' else 'mae'))
        for partition, f in [('train', train), ('validation', validation)]:
            e = eligibility[(eligibility.y_name == y) & eligibility.dataset_split.eq(partition)]
            values = f.loc[e.eligible_S.to_numpy(), d['column']]
            summaries.append(dict(y_name=y, partition=partition, observed_PA=len(f), core_PA=int(f.core_analysis_eligible.eq(True).sum()), eligible_S=int(e.eligible_S.sum()), Y_missing_in_core=int((e.core_analysis_eligible.eq(True) & e.missing_Y).sum()), excluded_quality=int((e.core_analysis_eligible.eq(True) & ~e.is_completed.eq(1)).sum()), missing_fixed_window=int((e.core_analysis_eligible.eq(True) & e.missing_fixed_window).sum()), provisional_H_common=int(e.provisional_H_common.sum()), mean=float(values.mean()), variance=float(values.var()), zero_rate=float(values.eq(0).mean()), oof_warmup_excluded=int((e.eligible_S & e.g_fold.eq(-1)).sum()) if partition == 'train' else 0))
    summary = pd.DataFrame(summaries)
    write_csv(summary, output, 'g_summary')
    write_csv(pd.DataFrame(definitions), output, 'g_outcome_definition')
    inventory = []
    for c in sorted(ALLOWED):
        for label, frame in [('train', train), ('validation', validation)]:
            inventory.append(dict(column=c, available=True, role='S', reference_time='before first observation', partition=label, missing_rate=frame[c].isna().mean(), source='nested-fold training state table' if c in ['re_before', 'li_before'] else 'E2 rebuilt current_state_S', note='estimated from training labels only; no current outcome input' if c in ['re_before', 'li_before'] else 'explicit current-state whitelist'))
    for c in ['batting_order_position', 'current_batter_lineup_position', 'batter_ability', 'pitcher_ability', 'game_date', 'game_pk', 'at_bat_number', 'past_history_H_*', 'current_PA_WPA', 'current_PA_RE24']:
        inventory.append(dict(column=c, available=c in train, role='not_used', reference_time='not a predictor', note='lineup unavailable; ability not constructed; date/identifiers administrative; H/outcomes prohibited'))
    write_csv(pd.DataFrame(inventory), output, 'g_feature_inventory')
    write_csv(pd.DataFrame([dict(feature_set=s, column=c, categorical=c in CATEGORICAL, allowed=True) for s in ['S0', 'S1', 'S2', 'S3'] for c in SETS[s]]), output, 'g_feature_sets')
    write_csv(pd.DataFrame([dict(variable=c, preprocessing='constant __missing__; OHE min_frequency20 max_categories64; unknown infrequent if exists else allzero' if c in CATEGORICAL else 'training-fold median + missing indicator; StandardScaler', fit_scope='training fold only', source='nested RE/LI; existing E2 first-observation S') for c in sorted(ALLOWED)]), output, 'g_preprocessing_spec')
    contract = []
    for y, d in OUTCOMES.items():
        selected = next(r for r in registry if r['y_name'] == y and r['model_id'] == choices[y]['selected'])
        contract.append(dict(y_name=y, priority=d['priority'], y_column=d['column'], definition='D2_E2_interval_v1', model_id=choices[y]['selected'], feature_set=selected['feature_set'], S_columns=selected['feature_columns'], linear_comparator=choices[y]['linear'], nonlinear_comparator=choices[y]['nonlinear'], hyperparameters=selected['hyperparameters'], anchor='before_first_observation_current_PA', training_games=1705, validation_games=364, test_games_untouched=360, cv_file='g_cv_folds.csv', cv_initial_dates='first40percent_noOOF', population_file='g_analysis_eligibility.csv', H_common='eligible_S AND history_window_complete_5pa; provisional only; no H values fed to G; H missing indicators may allow broader fair cohort', uncertainty='game cluster bootstrap 300 repetitions seed20261204; paired same sampled games for G/H metric differences', evaluation='LogLoss+Brier binary; MAE+RMSE count; same rows per pair', metric_reference='nested within outer train; inner existing E folds crossfit; fulltrain frozen mapping for validation', H_budget='same candidate grid, preprocessing policy, forward folds; add H only; tune only train; reevaluate G on exact H target IDs'))
    contract = pd.DataFrame(contract)
    write_csv(contract, output, 'g_comparison_contract')
    write_csv(contract, output, 'g_handoff_to_h')
    write_csv(pd.DataFrame(source.manifest), output, 'g_dataset_manifest')
    errors = subgroups.sort_values(['y_name', 'log_loss' if 'log_loss' in subgroups else 'mae'], ascending=[True, False])
    write_csv(errors, output, 'g_error_analysis')
    # Add uncertainty for selected training OOF and selected/dummy validation comparisons.
    oof_ci = []
    import joblib
    for y, d in OUTCOMES.items():
        for mid in [choices[y]['selected'], 'dummy']:
            q = pd.concat([joblib.load(output / 'cache' / f'{y}_{mid}_fold{f}.pkl')[0] for f in [1, 2, 3]], ignore_index=True)
            from .evaluation import scores
            oof_ci.append(dict(y_name=y, model_id=mid, partition='train_forward_oof', n=len(q), games=q.game_pk.nunique(), **scores(q.y_true, q.prediction_model, d['kind']), **bootstrap(q, d['kind'])))
    write_csv(pd.DataFrame(oof_ci), output, 'g_oof_uncertainty')
    make_figures(output, train, results, cv, summary, choices, subgroups)
    chosen = results[results.selected.eq(True)].copy()
    dummy = results[results.model_id.eq('dummy')].copy()
    display = chosen[['y_name', 'model_id', 'feature_set', 'n', 'games', 'log_loss', 'brier', 'roc_auc', 'pr_auc', 'ece_10_equal_width', 'mae', 'rmse']]
    baseline_text = md_table(dummy[['y_name', 'log_loss', 'brier', 'mae', 'rmse']])
    limitations = '未来3/5PAは同一攻撃チームの窓で半回をまたぐ。窓不足は欠損のままで、終了間際のPAが選択から落ちる。次回攻撃なしも0としない。主分析はE2 core条件に依存し、未確認/対象外へ一般化しない。打順は現在Sに存在せず不使用。IDは最大63通常カテゴリ＋希少プールで、高次元の全選手を個別推定していない。選手変更を伴うPAは開始選手IDによる予測で、最終帰属の能力推定ではない。WEはStatcastの既存推定で学習原資料をこちらで再検証できない。LIは独自の平滑化経験指標。CV前半40%は初期学習にのみ使用しOOF予測なし。期間が短い前方3foldの選択不確実性が残る。条件別の小標本は参考値。'
    methods = f'''# 作業Gの方法\n\n{SELECTION_RULE}\n\nS0: {', '.join(SETS['S0'])}\n\nS1: S0 + WE・RE・LI。S2: 左右、ホーム、既知の先行投球数、球場、両軍現在得点。S3: S2 + 開始打者/投手ID。ID・投球数は指示にある現在情報として採用し、連続成功や介入履歴は一切入れない。\n\n学習期間の日付の前40%を初期学習、その後20%ずつ3回で前方評価。同日全試合をまとめ、学習最終日<評価初日。RE・LIは各外側学習集合の中で既存Eの試合foldを除外して内部cross-fitし、外側評価は外側学習全体の表を適用する。内部cross-fitはランダムな既存試合foldであり、各学習行に対する純粋な過去限定推定とは異なるが、外側評価の試合/未来Yは入らない。最終検証へは全学習固定表を使用する。\n\nREは規定回・三アウト終了の残り得点をbase-out別平均。LIは確定完了PAの絶対WPAを回・表裏・点差・base-outで集計し、親（序中終盤・点差・アウト）30件相当に縮約、同じ学習集合の平均絶対WPAで割る。既存Eの固定OOF RE/LIを使うlinear_S1_fixed_metricsも感度比較として残すが、外側fold由来情報の混入余地があるため主選択から除外。\n\n分類: Dummy prior、LogisticRegression C=1、S2でC=.1も比較。計数: Dummy mean、PoissonRegressor alpha=1、S2でalpha10。非線形: HistGradientBoosting80反復、lr .08、leaf7、S2でleaf15、minleaf50、L2=10、maxbins64。計数のlossはPoisson。データ分割を壊す内部ランダムearly stoppingは使用しない。\n\n前処理はPipeline内でfold学習のみ。数値中央値/欠損指示/標準化、カテゴリ欠損文字・OHE(min20/max64)。未知カテゴリは既存希少プールまたは全0。選手能力スコア、目的変数エンコーディングは作らない。\n\n95%区間は試合を復元抽出する300回のクラスターbootstrap、seed20261204。PAを独立再標本化しない。モデルは固定し再学習しないため区間は評価標本変動を表し、選択/学習の全不確実性を含まない。分類LogLoss/Brier、計数MAE/RMSEは低い方が良い。PR-AUCはaverage precision。ECEは等幅10区分。補正モデルは追加していない。\n\n{limitations}\n'''
    outcome_report = '# Y定義と対象\n\n主Y-A=Y2、主Y-B=Y4。Y1/Y3/Y5は副次。D2/E2の既存定義を変更しない。\n\n' + md_table(pd.DataFrame(definitions)) + '\n\n' + md_table(summary) + '\n\n研究出塁は安打・非敬遠四球・死球。敬遠や失策出塁は公式OBPや実到達と区別する。Y2/Y3は開始時のチーム得点から最終対象PA後までの差を使用し、途中走塁得点を含む。半回限定窓の有効フラグも品質資料に保持し、今回の主Yとは混同しない。\n'
    feature_report = '# Sの設計\n\n' + md_table(pd.DataFrame([dict(feature_set=s, columns=', '.join(SETS[s])) for s in ['S0', 'S1', 'S2', 'S3']])) + '\n\n特徴量はホワイトリストで制限。game_pk/PA連番/日付はキー・期間管理のみ。Hのファイルから読み取るのは暫定共通対象の3/5PA窓存在フラグだけでありモデル入力へ渡さない。欠損率/利用可否はg_feature_inventory、未知IDはg_player_category_audit。\n'
    frozen_text = json.dumps(choices, ensure_ascii=False, indent=2)
    handoff_report = '# Hへの引継ぎ\n\n' + md_table(contract[['y_name', 'priority', 'model_id', 'feature_set', 'linear_comparator', 'nonlinear_comparator']]) + '\n\nS/モデル/グリッド/対象ID/未来窓/CV/seedを固定。g_analysis_eligibilityのeligible_Sとprovisional_H_commonを利用。Hの欠損処理が決まったら同じ行でGを再集計し、必要なら同じ行で再学習する。主性能はY2、次にY4。HでSの定義を変更した別モデルは独立に区別する。検証結果によるGモデル変更は行っていない。最終360試合はLまで使用しない。\n'
    cal = results[results.selected.eq(True) & results.y_name.ne('Y3')][['y_name', 'model_id', 'mean_prediction', 'mean_observed', 'brier', 'ece_10_equal_width']]
    audit = f'# G監査\n\n全2429試合/184288PAをキーで再確認。学習1705試合 {len(train):,}PA、検証364試合 {len(validation):,}PA。最終360試合Yは学習・評価・選択へ一切使用しない。g_selection_frozen.jsonを保存するまで検証Yを読み込まない。\n\n保存モデル全{len(registry)}件で再ロード予測一致。予測CSV全件を読み直しモデル別件数・分割を確認。保存予測行数: {total_rows}。元入力ハッシュを実行末尾で照合。各チェックはg_validation_checks.csv。\n\nソフトウェア/シード/計算設定はg_run_settings.json、入力はg_dataset_manifest.csv。計算途中は候補/fold単位のキャッシュ。--resumeは入力とコードのSHA256が一致する場合のみ許可。\n\n検証性能に合わせた再選択/再調整なし。性能差・キャリブレーション・条件別誤差が悪くてもそのまま報告する。判定B: モデル比較基準は完成したが、対象選択・時期変動・Sの観測範囲などの制約がある。\n'
    report = '# 作業Gの基準モデル\n\n判定B。Sのみの5目的モデルを構築し、学習内前方CVで選定後、固定したモデルを検証364試合で独立評価。流れM、S+H、追加予測価値は今回算出しない。\n\n' + md_table(display) + '\n\n## Dummy\n\n' + baseline_text + '\n\n## 対象\n\n' + md_table(summary) + '\n\n## 制約\n\n' + limitations + '\n\n次工程はg_comparison_contract.csv、g_handoff_to_h.mdを参照。\n'
    comparison = '# Gモデル比較\n\nモデル候補13個/目的。学習3foldのLogLoss/MAE平均で候補を絞り、小差なら単純な特徴量セット・線形モデルを優先。選定は検証ラベルを見る前に固定。\n\n' + md_table(display) + '\n\n' + baseline_text + '\n\n全65候補のCVと独立検証はg_cv_results/g_validation_results。linear_S1_fixed_metricsは推定指標の検証構造が異なる感度比較で選択対象外。OOFは初期学習期間を除いた共通期間。学習全期間へのin-sample性能を汎化性能として提示しない。過分散・ゼロ多数のためPoissonは条件付き平均の基準として扱い、分布の正しさを保証しない。\n'
    error_report = '# 条件別誤差\n\n選択モデルの回・序中終盤・表裏・点差・WE/LI・アウト・走者・左右・ホーム・低標本LI別の件数と性能を保存。小標本はn<200または20試合未満で表示。良い条件だけを選ばない。\n\n' + md_table(errors.head(40)) + '\n\n誤差分析は検証を消費する記述であり、今回はこれを用いてモデルを変更していない。\n'
    dictionary = '# Gデータ辞書\n\n予測: prediction_id=目的/モデル/PA、analysis_anchor_id=game_pk/at_bat_number、y_true=観測Y、prediction_baseline=対応学習集合の平均、prediction_model=候補予測。fold_id=1/2/3は前方OOF、-2は独立検証。初期40%日期はOOFなし。eligible_flagはE2 core/完了/Y観測、quality_flagは固定文字。\n\n対象: eligible_S=目的別分析対象、provisional_H_common=eligible_Sかつ先行5PA窓あり。missing_Yとmissing_fixed_windowは監査用、モデル入力禁止。g_foldは同じ試合の全PAで固定。\n\n性能: log_loss/brier/mae/rmse/poisson_devianceは小さいほど良い。ROC/PRは大きいほど良い。biasは予測−実測。_ci_low/highは試合bootstrap95%区間。Sのre_before/li_beforeは主版で各学習foldにネストして再推定。re_fixed/li_fixedは元E2/E値で感度比較専用。\n\nモデル: joblibのpipelineとmetric_mapperを組み合わせて予測。生の現在状態へmetric_mapper.transformを適用後、feature_columnsのみをpipelineへ渡す。モデル定義/期間/保存先はg_model_registry。\n'
    texts = {'g_baseline_model_report': report, 'g_outcome_design_report': outcome_report, 'g_feature_design_report': feature_report, 'g_model_comparison_report': comparison, 'g_calibration_report': '# キャリブレーション\n\n' + md_table(cal) + '\n\n等幅10階級の平均予測・実測・件数はg_calibration_results。予測確率補正は追加していない。平均の一致だけで校正良好と判断せず、曲線とBrier/ECEを併記する。\n', 'g_error_analysis_report': error_report, 'g_handoff_to_h': handoff_report, 'g_audit_report': audit, 'data_dictionary': dictionary, 'g_methodology_report': methods}
    for name, text in texts.items():
        (output / (name + '.md')).write_text(text)


def make_figures(output, train, results, cv, summary, choices, subgroups):
    os.environ.setdefault('MPLCONFIGDIR', tempfile.mkdtemp(prefix='phase_g_mpl_'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'figure.dpi': 120, 'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10})
    folder = output / 'figures'; folder.mkdir(exist_ok=True)
    def save(fig, name):
        fig.tight_layout()
        fig.savefig(folder / (name + '.png'), bbox_inches='tight')
        fig.savefig(folder / (name + '.svg'), bbox_inches='tight')
        plt.close(fig)
    import joblib
    for y, d in OUTCOMES.items():
        q = train.loc[train.core_analysis_eligible.eq(True), d['column']].dropna()
        fig, ax = plt.subplots(figsize=(6, 3)); ax.hist(q, bins=15, color='#26756c'); ax.set(title=y + ' | training outcome distribution', xlabel='Observed outcome', ylabel='PA count'); save(fig, y + '_outcome')
        metric = 'log_loss' if d['kind'] == 'binary' else 'mae'
        fig, axes = plt.subplots(1, 2, figsize=(13, 5))
        for ax, frame, title in [(axes[0], cv[cv.y_name.eq(y)].groupby('model_id')[metric].mean(), 'Forward CV'), (axes[1], results[results.y_name.eq(y)].set_index('model_id')[metric], 'Independent validation')]:
            frame.sort_values().plot.barh(ax=ax, color='#287e8b'); ax.set(title=title, xlabel=metric + ' (lower is better)')
        fig.suptitle(y); save(fig, y + '_performance')
        mid = choices[y]['selected']; pred = joblib.load(output / 'cache' / (y + '_' + mid + '_validation.pkl'))[0]
        fig, axes = plt.subplots(1, 2, figsize=(10, 3)); axes[0].hist(pred.prediction_model, bins=25, color='#287e8b'); axes[0].set(title='Validation predictions', xlabel='Prediction', ylabel='PA count'); axes[1].hist(pred.prediction_model - pred.y_true, bins=30, color='#c98045'); axes[1].set(title='Prediction - observation', xlabel='Error'); fig.suptitle(y + ' | ' + mid); save(fig, y + '_prediction_error')
        if d['kind'] == 'binary':
            from .evaluation import calibration
            cal = calibration(pred.y_true, pred.prediction_model)
            fig, axes = plt.subplots(1, 2, figsize=(9, 3)); axes[0].plot([0, 1], [0, 1], '--', color='#999999'); axes[0].plot(cal.predicted, cal.observed, 'o-', color='#287e8b'); axes[0].set(xlim=(0, 1), ylim=(0, 1), xlabel='Mean prediction', ylabel='Observed rate', title='Calibration'); axes[1].bar(cal.bin, cal.n, color='#287e8b'); axes[1].set(xlabel='Probability bin (width .1)', ylabel='PA count', title='Bin support'); fig.suptitle(y + ' | validation'); save(fig, y + '_calibration')
        for group in ['inning', 'WE', 'LI']:
            frame = subgroups[subgroups.y_name.eq(y) & subgroups.group.eq(group)]
            fig, ax = plt.subplots(figsize=(7, 3)); ax.bar(frame.level, frame[metric], color='#287e8b'); ax.set(title=y + ' | validation by ' + group, ylabel=metric); ax.tick_params(axis='x', rotation=25)
            for i, (_, row) in enumerate(frame.iterrows()):
                ax.text(i, row[metric], 'n=' + str(int(row.n)), ha='center', va='bottom', fontsize=8)
            save(fig, y + '_by_' + group)
    for c in ['inning', 'score_diff', 'batting_we_before', 'pitcher_pitch_count_before']:
        fig, ax = plt.subplots(figsize=(6, 3)); ax.hist(train.loc[train.core_analysis_eligible.eq(True), c].dropna(), bins=25, color='#287e8b'); ax.set(title='Training state | ' + c, ylabel='PA count'); save(fig, 'state_' + c)
    importance = pd.read_csv(output / 'g_feature_importance.csv')
    for y, mid in [(y, choices[y]['nonlinear']) for y in OUTCOMES]:
        imp = importance[importance.y_name.eq(y) & importance.model_id.eq(mid)].sort_values('importance').tail(12)
        fig, ax = plt.subplots(figsize=(8, 4)); ax.barh(imp.feature, imp.importance, color='#287e8b'); ax.set(title=y + ' | nonlinear training OOF permutation', xlabel='Loss increase after shuffling'); save(fig, y + '_importance')
