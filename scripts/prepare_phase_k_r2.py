from pathlib import Path
import sys,json,hashlib,subprocess
import pandas as pd
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r/'src'));from baseline_models.data import digest
assert subprocess.check_output(['git','branch','--show-current'],cwd=r,text=True).strip()=='development_10'
assert subprocess.check_output(['git','show','HEAD:docs/phase_k_r1_results.md'],cwd=r)==(r/'docs/phase_k_r1_results.md').read_bytes()
k=(r/'output/phase_k_m_indicator_validation_20261216').resolve();kr=(r/'output/phase_k_r1_diagnostic_review_20261216').resolve();import argparse
ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();out=args.output.resolve();assert out.name.startswith('phase_k_r2_')
assert not out.exists(), 'Use an unused directory'
# Actual files, including all specified K-R1 diagnostic records.
required=['specifications_391.csv','facts_causes_missing_tests_redesign.csv','prioritized_missing_tests.csv','criterion_coverage_391.csv','adoption_gate_reconciliation_391.csv','directional_lookup_measured_passes.csv','state_common_cohort_diagnostics.csv','H1_H7_existing_definitions.csv','H_feature_overlap.csv','H_existing_missingness_frequency.csv','H_train_correlations.csv','existing_CV_H7_loss_contrasts.csv','batter_two_improvements.csv','FF_same_pitch_summary.json','FF_same_pitch_sign_audit.csv','H_permutation_effective_coverage.csv','future_behavior_observation_rates.csv','observed_runs_censoring.csv','legacy_indicator_correlations.csv','multiplicity_families.csv','cohort_overlap.csv','evidence_ledger.csv','read_sources.json','final_audit.json']
inputs={};sizes=[]
for name in required:
 p=kr/name;assert p.is_file();inputs[str(p)]=digest(p)
 if p.suffix=='.csv':d=pd.read_csv(p,float_precision='round_trip',low_memory=False);sizes.append(dict(file=str(p),rows=len(d),columns=len(d.columns)))
 else:json.loads(p.read_text())
f=pd.read_csv(kr/'specifications_391.csv',float_precision='round_trip');assert len(f)==391 and f.verdict.value_counts().to_dict()=={'B':373,'C':18}
reg=pd.read_csv(k/'K_series_registry.csv',float_precision='round_trip');selected=[]
def add(scope,y,h,s,H,role):
 q=reg[reg.scope.eq(scope)&reg.y.eq(y)&reg.h.astype(str).eq(str(h))&reg.s.eq(s)&reg.history.eq(H)]
 assert len(q), (scope,y,h,s,H)
 d=q.iloc[0].to_dict();d['id']=f'{scope}_{y}_h{h}_{s}_{H}';d['role']=role;selected.append(d)
for scope,y,H in [('J_individual_PA','score','H4'),('J_individual_PA','reach','H4'),('J_individual_PA','strikeout','H4'),('PA','swing','H7'),('PA','zone','H7')]:
 for h in [1,3,5]:add(scope,y,h,'S0',H,'primary balanced five-domain h1/3/5')
for args in [('J_individual_PA','runs',1,'S0','H4'),('PA','whiff',1,'S0','H7'),('PA','chase',1,'S0','H7'),('PA','FF_share',1,'S0','H7'),('PA','plate_x',1,'S0','H7'),('NOW','FF_velocity',1,'NOW','H7'),('J_individual_PA','score',1,'S2','H4'),('J_individual_PA','reach',1,'S3','H4'),('NOW','zone',1,'NOW','H7')]:add(*args,'prespecified sensitivity: outcome/type/state/context coverage')
assert len(selected)==24
out.mkdir(exist_ok=True)
if not (r/'output'/out.name).is_symlink():(r/'output'/out.name).symlink_to(out,target_is_directory=True)
refs=subprocess.check_output(['git','for-each-ref','--format=%(refname) %(objectname)','refs/heads'],cwd=r,text=True)
protected=json.loads((kr/'protected_before.json').read_text());paths=list(protected)+[str(p) for root in [k,kr] for p in root.rglob('*') if p.is_file()]+[str(r/p) for p in subprocess.check_output(['git','ls-files','-z'],cwd=r).decode().rstrip('\0').split('\0') if p!='README.md']
# Byte fingerprints of mixed inputs allowed; never parse their Y.
protected={p:digest(Path(p)) for p in dict.fromkeys(paths)}
(out/'protected_before.json').write_text(json.dumps(protected,ensure_ascii=False))
(out/'initial_environment.json').write_text(json.dumps(dict(cwd=str(r),branch='development_10',head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=r,text=True).strip(),main=subprocess.check_output(['git','rev-parse','main'],cwd=r,text=True).strip(),development_9=subprocess.check_output(['git','rev-parse','development_9'],cwd=r,text=True).strip(),refs=refs,clean=True,K_R1_committed=True),ensure_ascii=False,indent=2))
spec=pd.DataFrame(selected);spec.to_csv(out/'representative_specifications.csv',index=False)
chosen={d['id'] for d in selected};reasons=[]
for row in reg.itertuples():
 sid=f'{row.scope}_{row.y}_h{row.h}_{row.s}_{row.history}'
 reasons.append(dict(series_id=row.series_id,logical_spec_id=sid,selected=sid in chosen,reason='both families used for selected logical specification' if sid in chosen else 'bounded diagnostic sample: other horizon/history/state/cumulative target retained as old evidence, not reselected using new validation results'))
pd.DataFrame(reasons).to_csv(out/'specification_selection_reasons.csv',index=False)
pd.DataFrame(sizes).to_csv(out/'K_R1_input_inventory.csv',index=False)
plan='''# 作業K-R2：新規学習前の分析計画（2026-12-18）

流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。基本式M=E[Y|S,H]−E[Y|S]を維持する。

## 保護と位置づけ

development_10、HEAD/main be3d1f9a62b7c21bc3b02c040e7c3b04dc953842、development_9 dce8c6af3ff29f0ce3ecbea1e8dba56742cc7d9f。開始時クリーン、K-R1コミット済み。ローカル参照とA〜K-R1全ファイルをSHA保護し、README追記とK-R2新規ファイルのみ。禁止Git/リモート操作をしない。最終360試合のY解析・推論・前処理fit禁止。全季raw/混在Yへフォールバックしない。

既存391仕様の全件と指定K-R1表を確認済み。旧validationは再利用され、今回も診断的・探索的比較。既存結果から代表を選ぶので独立再現とは呼ばない。新Y/新S/Hを作らず、意思決定は分母未成立のため別枠保留。K-R3/K-R4/Lを行わない。

## 固定代表仕様

24論理仕様（各2系列）：主15=score/reach/strikeout/swing/zone ×h1/3/5、全S0、結果H4/行動H7。補助9=runs h1、whiff h1、chase h1、FF_share h1、plate_x h1、NOW FF_velocity h1、S2 score h1、S3 reach h1、NOW zone h1。FFは24中1仕様のみ。全選定/非選定理由をCSV保存。5領域を均等に主比較、意思決定は同格だが学習保留。個別PAとNOW、確率/期待得点/kmh/feet、h1現在PAと未来hを混同しない。

## 推定方法

A：既存独立2モデル、linear(Logistic/Ridge/Poisson)とhist(HGB)。同じ学習キー/分母、既存モデルと予測を一致検証して再利用。欠けるfold/系列だけ新規fit。
B：共有A基準f＋S補正aとS/H補正b。二値/比率はlogit(f_OOF)をoffsetとするL2 GLM、countはlog(f_OOF)をoffsetとするPoisson GLM、連続はY−f_OOFへのRidge補正。最終差は同じ確率/期待値尺度で計算し、クリッピングで不適切な予測を隠さない。Bはlinearのみ、HGBのnative offset非対応を独自木系列の大量追加で補わず、別系列基準は適用外/未実施として正式採用しない。GLMのL2=0.001（機会加重平均損失尺度）、連続Ridge alpha1を固定。
Bの補正学習はforward OOFがある後半学習部分のみ、初期学習区間の残差は生成しない。基準fは全trainからfitされるため、A/Cと共有する学習可能データは同じだが、補正の有効学習対象は減る。この差を方法固有の制約として明示する。補正a/b同士の対象は厳密に同じ。
C：同じS/H/Yと前処理でlinear正則化候補base/strong（Logistic C1/.1、Ridge alpha1/10、Poisson alpha1/10）、histはbase（葉7/L2=10）、L2だけ50、葉だけ3（他はbase）の3候補。全候補を同じ3forward foldで両側公平に評価、各側の主損失最小を選択。同値1e-10はbase優先。最終選択は全train CVから固定してvalidation前に保存。正則化と複雑度を単独で変える候補を区別する。
D：Aのlinear/histを両側共通の非負重み各0.5で平均。重み探索なし。構成モデルとの相関は独立再現ではなく、系列間基準は適用外。

## 時系列学習・再利用と評価対象

既存1705/364/360のgame ID分割と3forward foldを維持。PAはJ prepared_fold1〜3/finalをSHA確認して利用し、Kの既存行動target列だけを対応付ける。S2/S3のRE/LIはfold学習のみの既存参照を維持。NOWはS2/S3を使用せず、投球直前既存キャッシュのfoldゲーム部分を利用。前処理fitは各学習集合のみ。
AとC候補の各OOFは学習終了<評価開始を強制。CのOOF表示は前foldまでの候補成績だけで選択（初回はbase固定）。全3foldを見て選んだ同一foldの予測を未選択OOFと呼ばない。BのOOFは先行OOF残差があるfold2/3のみ、fold1は未実施。全学習Bは3fold OOFから補正。方法別OOFの共通対象比較も保存する。
学習窓は既存40/60/80%相当と全train。同じvalidation起点へ予測して安定性を比較。C各窓の選択は窓以前のCVだけ。B初期窓は残差不足で未実施、後2窓は先行OOFで補正。学習期間/標本量/分布変化は完全分離不能と明示。

## 学習標本再標本化

5主領域のh1を各1仕様、各12回の試合単位bootstrap、seed20261218+回数。各回1705ゲームを復元抽出し出現回数分を行へ反映、各ゲーム内部の順序・Hは再構成しない。S/SH/系列/方法で同じ抽出を共有、前処理も各標本内fit。Aの2系列、Cの固定選択済み2系列を再学習し、Dは同じ構成から導出。BはOOF生成まで含む再標本化を今回予算内で行わず未実施と明示。選択を含むbootstrapは未実施。12回の分位点は粗い経験的範囲であり精密95%CIと呼ばない。回数を性能で増減しない。

## 指標・不確実性・多重比較

主損失は既存定義：binary/ratio LL、runs MAE、連続RMSE。補助Brier/ECE/AUC/較正intercept/slope、連続MAE/RMSE/bias/観測対予測傾き。較正診断は評価値で係数を測るだけで予測を再補正しない。
固定予測のgame paired bootstrap300回、seed20261218、95% percentile、試合クラスタp/BH。ΔL=H−S。方法別S/SH比較と新方法対同系列Aの性能差を分ける。主15仕様×A/B/C/Dの固定比較を領域別（score/reach/strikeout/batter/pitcher）BH、補助仕様は別ファミリー、方法対Aも別。推定不能を除いて有利なファミリーを作らず、欠けたpは内部1で数え表示NA。
Mの符号0は厳密0、数値同値1e-12、表示微小値は確率.001/.005/.01、runs.001/.01/.05、kmh.1/.5/1、feet.01/.05/.1の固定感度で全対象比率を示す。微小値除外を全体安定性改善と呼ばない。モデル・窓比較は同一キー/Y/分母、符号/Pearson/Spearman/MAE差/RMS差/上下位10%Jaccard、分位と平均|M|を保存。
Kの旧採用規則を保持した対照を391件再現し、対称lookupと七状態（通過/未達/未実施/適用外/不足/不能/監査不合格）をK-R2側で実装。新候補も同じ暫定符号.8/順位.5基準を使用し、B/Dで系列基準適用外を成功扱いしない。損失改善と安定性を別に評価し、ゼロ縮小で安定しただけを成功としない。較正非悪化は点推定条件で同等性証明でない。実用的最小改善・許容悪化の客観的根拠はなく正式閾値を設定しない。

## 時系列・対照・観測

各代表Mを元の全完了PA/物理球軸へNaNのまま戻し、ACF1〜10、符号run/反転、半境界/交代同異、同一打者/同一投手の補助軸を比較する。固定起点h1/3/5と更新Mの軸を分離。h間共通起点の損失を保存し、継続登板/機会選択の一般化制約を明記。
実データの厳密S0内H入替え（変更0）は無効のまま保持。事後にセルを緩めたreal nullは作らない。代わりに既知DGPのcontinuousシミュレーション20seed×null/positiveを実装：100game×50PA、独立S、過去innovation3/5窓H、Y=.2S+beta*H5+noise、beta0/.25。80game学習/20game評価、同一game/S内のHベクトル入替えで変更率/欠測/窓構造破壊を記録する。これはDGP内の演算・構造対照で現実の野球の無流れ試合とは呼ばない。既知nullでもMの推定誤差が窓共有で連続し得ることを検査し、positiveも正解のMとの差を記述する。新しい研究Y/S/Hや指標構造は実装しない。

## 計算資源と停止・失敗

上限1800新規実データ推定器、シミュレーション80、4threads、実験wall60分を目安、キャッシュ保存・stage再開。各fitの時間/警告/成否を保存。失敗を良い仕様へ交換せずcoverage不足とし、重大な分割/同対象違反は停止。pilotは最初の固定仕様だけ時間/メモリを確認し性能で選定しない。上限に届いた場合は未実施を明記してB、基準を緩和しない。全結果/失敗を保存し不都合な結果を捨てない。

再現スクリプトはprepare/train/analyze/report/verifyを分け、新しい出力へprepare、既存専用出力はSHA一致を条件に再開。旧成果への書込みを拒否。代表図の試合はvalidation日付/ID先頭2試合で事前固定。K-R3/K-R4/L・正式採用・単一M・開始終了閾値・寿命確定は行わない。
'''
(r/'docs/phase_k_r2_analysis_plan.md').write_text(plan);(out/'analysis_plan.md').write_text(plan)
contract=dict(version='K_R2_1',date='2026-12-18',specifications=selected,seed=20261218,bootstrap_reps=300,training_resamples=12,resample_domains=['score','reach','strikeout','batter_behavior','pitcher_behavior'],methods=['A_linear','A_hist','B_linear','C_linear','C_hist','D_equal'],max_new_estimators=1800,simulation_fits=80,threads=4,plan_sha256=hashlib.sha256(plan.encode()).hexdigest(),new_validation_evaluation_before_freeze=False,final_test_allowed=False)
(out/'analysis_contract.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2,default=str));(out/'read_sources.json').write_text(json.dumps(dict(K_R1_inputs=inputs),ensure_ascii=False,indent=2))
print('Prepared',out,'24 logical specifications',len(protected),'protected files',flush=True)
