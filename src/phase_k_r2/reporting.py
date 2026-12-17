"""K-R2 evidence, static figures, research report, and non-mutating verification."""
from .core import *
from .workflow import get_pair
from .evaluation import METHODS
import subprocess,sys,re,ast

def git(repo,*args):return subprocess.check_output(['git',*args],cwd=repo,text=True).strip()
def table(d,columns=None):
 d=d[columns] if columns else d
 def text(x):
  if isinstance(x,(float,np.floating)):return 'NA（未算出）' if not np.isfinite(x) else f'{x:.8g}'
  return str(x).replace('|','/').replace('\n',' ')
 return '| '+' | '.join(d.columns)+' |\n| '+' | '.join(['---']*len(d.columns))+' |\n'+'\n'.join('| '+' | '.join(text(v) for v in row)+' |' for row in d.itertuples(index=False,name=None))+'\n'

def figures(data,pf):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 out=data.out;folder=out/'figures';folder.mkdir(exist_ok=True);manifest=[]
 def export(fig,name,source):
  fig.tight_layout();fig.savefig(folder/(name+'.png'),dpi=160,bbox_inches='tight');plt.close(fig);manifest.append(dict(file=str(folder/(name+'.png')),source=source,code='src/phase_k_r2/reporting.py:figures',selection='all prespecified primary domains/specs; two earliest validation date/ID games'))
 colors=dict(zip(METHODS,plt.get_cmap('tab10').colors[:6]))
 fig,axes=plt.subplots(5,1,figsize=(11,17))
 for ax,(domain,q) in zip(axes,pf[pf.primary].groupby('domain')):
  for i,method in enumerate(METHODS):
   a=q[q.method.eq(method)].copy();a['h_n']=pd.to_numeric(a.h);a=a.sort_values('h_n');x=a.h_n+(i-2.5)*.06
   ax.errorbar(x,a.difference,yerr=np.vstack([a.difference-a.ci_low,a.ci_high-a.difference]),fmt='o',label=method,color=colors[method],capsize=2)
  ax.axhline(0,color='gray');ax.set(title=domain,xlabel='Fixed-origin individual h PA (h1=current)',ylabel='Delta Log Loss (H-S)');ax.set_xticks([1,3,5]);ax.legend(ncol=3,fontsize=8)
 fig.suptitle('Primary balanced domains; 95% fixed-model game bootstrap, reused validation',y=1.005);export(fig,'primary_loss_differences','estimation_method_performance.csv primary=True; all90 rows')
 st=read(out/'model_stability_comparisons.csv');fig,ax=plt.subplots(figsize=(12,6));qq=st[st.reference.isin(['A_linear','C_linear'])&st.comparison.isin(['A_hist','C_hist'])]
 for label,q in qq.groupby('reference'):
  ax.scatter(np.arange(len(q)),q.sign_agreement,label=label.replace('_linear',' linear/hist'),alpha=.8)
 ax.axhline(.8,color='gray',linestyle='--',label='K operational screen .8');ax.set(xlabel='Prespecified specification order',ylabel='Same-anchor M sign agreement',ylim=(0,1));ax.legend();export(fig,'model_sign_agreement','model_stability_comparisons.csv; all24 specs')
 win=read(out/'training_window_stability.csv');fig,axes=plt.subplots(1,2,figsize=(12,4))
 for method,q in win.groupby('method'):
  means=q.groupby('fold')[['sign_agreement','spearman']].median()
  for ax,c in zip(axes,['sign_agreement','spearman']):ax.plot(means.index,means[c],marker='o',label=method);ax.set(xlabel='Earlier training window (same validation anchors)',ylabel='Median '+c)
 axes[1].legend(fontsize=8);export(fig,'training_window_stability','training_window_stability.csv; median across all available prespecified specs; B first window unavailable')
 dist=read(out/'M_distribution_comparisons.csv');fig,axes=plt.subplots(5,1,figsize=(10,14))
 core=[s for s in data.specs if s['role'].startswith('primary') and int(s['h'])==1]
 for ax,s in zip(axes,core):
  for method in METHODS:
   q=get_pair(out,s,'validation',method);ax.hist(q.M,bins=50,density=True,histtype='step',label=method)
  ax.set(title=s['id'],xlabel='M (probability difference)',ylabel='Density')
 axes[0].legend(ncol=3,fontsize=8);export(fig,'primary_h1_M_distributions','predictions/validation: all six methods ×five main h1 specs; units probability')
 seq=read(out/'preselected_game_M_sequences.csv');games=sorted(seq.game_pk.unique());fig,axes=plt.subplots(5,2,figsize=(16,15),squeeze=False)
 for row,s in enumerate(core):
  for col,gid in enumerate(games):
   ax=axes[row,col];q=seq[seq.specification.eq(s['id'])&seq.game_pk.eq(gid)]
   for method,z in q.groupby('method'):
    for _,seg in z.groupby(['half_inning_index','J_stint'],dropna=False):ax.plot(seg.at_bat_number,seg.M,color=colors[method],marker='.',alpha=.8,label=method)
   ax.axhline(0,color='gray');ax.set(title=f"{s['y']} / game {gid}",xlabel='Actual PA number (missing M kept)',ylabel='M probability')
 handles=[plt.Line2D([0],[0],color=colors[n],label=n) for n in METHODS];axes[0,0].legend(handles=handles,ncol=2,fontsize=7);export(fig,'preselected_game_sequences','preselected_game_M_sequences.csv; earliest two date/ID validation games; lines break at half/stint/missing')
 cv=read(out/'criterion_coverage.csv');status={'実施済み・基準通過':1,'実施済み・基準未達':0,'データ不足':.4,'未実施':.3,'適用対象外':.6,'計算不能':.2}
 labels=[s['id'] for s in data.specs];arr=np.array([[status.get(cv[(cv.specification==s)&(cv.method==m)].training_stability_status.iloc[0],.2) for m in METHODS] for s in labels]);fig,ax=plt.subplots(figsize=(10,10));ax.imshow(arr,vmin=0,vmax=1,cmap='viridis',aspect='auto');ax.set_yticks(range(len(labels)),labels,fontsize=7);ax.set_xticks(range(6),METHODS,rotation=30);ax.set_title('Training-window coverage: 1=pass, 0=below, .4=insufficient (B)');export(fig,'coverage_training_windows','criterion_coverage.csv; all24×6; legend shows coverage state, not performance')
 # Calibration curves for all balanced domain h1, no post-evaluation correction.
 bins=[];fig,axes=plt.subplots(1,5,figsize=(18,4))
 for ax,s in zip(axes,core):
  for method in METHODS:
   q=get_pair(out,s,'validation',method);q['bin']=np.minimum((q.p_h*10).astype(int),9);q['pnum']=q.p_h*q.den;q['ynum']=q.y_true*q.den;a=q.groupby('bin').agg(pnum=('pnum','sum'),ynum=('ynum','sum'),den=('den','sum'),anchors=('game_pk','size'));bins.append(a.reset_index().assign(specification=s['id'],method=method));ax.plot(a.pnum/a.den,a.ynum/a.den,'.-',label=method)
  ax.plot([0,1],[0,1],color='gray',linestyle='--');ax.set(title=s['y'],xlabel='Predicted',ylabel='Observed (opportunity weighted)')
 write(pd.concat(bins,ignore_index=True),out/'calibration_bins.csv');axes[0].legend(fontsize=7);export(fig,'primary_h1_calibration','validation saved p_h; fixed10-width bins, all methods/domainh1, not calibration applied to predictions')
 write(pd.DataFrame(manifest),out/'figure_manifest.csv')

def report(repo,out):
 data=Data(repo,out);pf=read(out/'estimation_method_performance.csv');st=read(out/'model_stability_comparisons.csv');wins=read(out/'training_window_stability.csv');un=read(out/'training_uncertainty_summary.csv');cover=read(out/'candidate_evaluation.csv');train=json.loads((out/'training_execution.json').read_text());split=json.loads((out/'data_split_audit.json').read_text());registry=read(out/'model_training_registry.csv');fixed=json.loads((out/'frozen_hyperparameters.json').read_text())
 if (out/'report_written.json').exists():raise FileExistsError('Report already written; use verify for final updates')
 # Input availability audit without changing any feature values.
 miss=[]
 for s in data.specs:
  tr,va=data.frames(s,'full')
  for part,d in [('train',tr),('validation',va)]:
   for c in cols(s,s['history']):miss.append(dict(specification=s['id'],partition=part,column=c,rows=len(d),missing=d[c].isna().sum(),missing_rate=d[c].isna().mean(),dtype=str(d[c].dtype),new_feature=False))
 write(pd.DataFrame(miss),out/'existing_input_availability.csv')
 # Explain missing opportunities using preserved target pointers and raw opportunity counts.
 from phase_j.design import BEHAVIOR_METRICS
 ob=[]
 for s in data.specs:
   for part,p,raw,now,prepared in [('train',data.train,data.rawtrain,data.nowtrain,data.full[0]),('validation',data.valid,data.rawvalid,data.nowvalid,data.full[1])]:
     source=now if s['scope']=='NOW' else prepared
     q=source.loc[source.J_anchor.eq(True)].copy();h=int(s['h'])
     if s['scope']=='J_individual_PA':
       target=q[f'J_target_{h}'];y=q[f"J_Y_{s['y']}_{h}"];den=pd.Series(1.,index=q.index);has_op=target.notna();no_op=pd.Series(False,index=q.index);unknown_data=pd.Series(False,index=q.index)
     else:
       target=q[f"K_{s['y']}_{h}_target"];den=q[f"K_{s['y']}_{h}_den"];y=q[f"K_{s['y']}_{h}_num"]/den
       rawden=BEHAVIOR_METRICS[s['y']][1]
       if s['scope']=='NOW':
         counts=raw.set_index(KEY3)[rawden].reindex(pd.MultiIndex.from_frame(q[KEY3])).set_axis(q.index)
       else:
         a=raw.groupby(KEY,sort=False)[rawden].sum(min_count=1);idx=pd.MultiIndex.from_arrays([q.game_pk,target]);counts=pd.Series(a.reindex(idx).to_numpy(),index=q.index)
       has_op=target.notna()&counts.gt(0);no_op=target.notna()&counts.eq(0);unknown_data=target.notna()&counts.isna()
     row=dict(specification=s['id'],partition=part,scope=s['scope'],y=s['y'],h=h,anchors=len(q),future_target_exists=int(target.notna().sum()),no_future_target=int(target.isna().sum()),positive_outcome_opportunity=int(has_op.sum()),zero_outcome_opportunity=int(no_op.sum()),opportunity_unknown=int(unknown_data.sum()),observed_Y=int(y.notna().sum()),actual_observed_Y_zero=int(y.eq(0).sum()),observed_Y_nonzero=int((y.notna()&y.ne(0)).sum()),opportunity_exists_but_Y_missing=int((has_op&y.isna()).sum()),missing_Y_never_filled_with_zero=True)
     if s['scope']=='NOW':row.update(target_cross_half=0,target_mixed_pitcher=0,target_mixed_batter=0,no_continuous_stint_target=np.nan)
     else:
       idx=pd.MultiIndex.from_arrays([q.game_pk,target]);lookup=p.set_index(KEY)
       def get(c):return pd.Series(lookup[c].reindex(idx).to_numpy(),index=q.index)
       half=get('half_inning_index');row['target_cross_half']=int((target.notna()&half.ne(q.half_inning_index)).sum());row['target_mixed_pitcher']=int(get('multi_pitcher_pa').eq(1).sum());row['target_mixed_batter']=int(get('multi_batter_pa').eq(1).sum())
       row['no_continuous_stint_target']=int((target.isna()&q[f'J_target_{h}'].notna()).sum()) if s['axis']=='pitcher' else np.nan
     row['interpretation']='Overlapping diagnostic attributes; no-target within game/stint is observed end/availability, not assumed zero or causal end of flow'
     ob.append(row)
 write(pd.DataFrame(ob),out/'observation_process_detailed_audit.csv')
 # Trace numerical conclusions with row numbers and comparison conditions.
 ledger=[]
 for name in ['estimation_method_performance','paired_loss_comparisons','model_stability_comparisons','training_window_stability','training_uncertainty_summary','calibration_comparisons']:
  path=out/(name+'.csv');d=read(path)
  for i,row in d.iterrows():ledger.append(dict(source=str(path),source_sha256=sha(path),csv_record=i+2,split='validation reused',**{c:row.get(c) for c in ['specification','domain','method','reference','comparison','n','games','unit','h','s','history','metric','primary_metric','difference','ci_low','ci_high','p_value','q_value','conclusion','sign_agreement','spearman','fold']}))
 write(pd.DataFrame(ledger),out/'evidence_ledger.csv')
 tasks=[('T01','部分実施','既存S0/S2/S3/NOWの予測比較、同一対象基準とH損失差。条件付き情報量/因果調整は未同定'),('T02','監査済み','構造欠測・未知をゼロ補完しない。venue_idも実質欠損。新表現はK-R3'),('T03','監査済み','H集合包含・完全/高相関を旧表で確認、新除去実験なし'),('T04','主要検証実施','A/B/C/D、学習内/前向きOOF/検証、正則化/葉数単独変更。原因を過学習に限定しない'),('T05','部分実施','既知null/positive DGP実験。実MLB条件付きH交換対照は未成立'),('T06','部分実施','未来PA/機会分母、継続登板、h共通起点の保存比較。観測選択の因果補正なし'),('T07','記述参照','旧候補/パラメータ依存を保存参照、正式閾値・正解率なし'),('T08','主要検証実施','swing h3、whiff h1を含む均等代表。h3/5の学習窓比較を追加。bootstrapはswing h1のみ'),('T09','事例検証実施','FF NOWは24中1、A/C/B/Dと大きさ/モデル/学習窓。FFbootstrapは未実施で優先しない'),('T10','部分実施','ID≠能力、FF条件付き、venue欠測と時点監査。新事前能力なし'),('T11','保留・可用性監査','公式PBP/交代台帳はあるが合法集合/代替選手/非交代分母未成立。学習なし'),('T12','監査済み','旧WE/WPA/RE/RE24/LIの時点/単位/視点/学習参照/入力重複を保持、独自性を低相関で主張しない'),('T13','実装・監査済み','方向対称なlookup、旧391判定保存、未実施/不足/不合格/不能/適用外を分離'),('T14','部分実施','事前契約/BH/固定モデル300bootstrap/5代表12再学習。精密区間/選択含む不確実性/検出力は未実施')]
 write(pd.DataFrame(tasks,columns=['ID','今回の状態','根拠・残課題']),out/'T01_T14_completion_status.csv')
 counts=pf.groupby(['domain','primary','method','conclusion']).size().unstack(fill_value=0).reset_index();primary=counts[counts.primary];aux=counts[~counts.primary]
 paired=read(out/'paired_loss_comparisons.csv');method_counts=paired.groupby(['method','conclusion']).size().unstack(fill_value=0).reset_index()
 facts=[
 dict(issue='追加予測情報',fact='主15論理仕様の全6方法結果を保存。結果は下表参照',evidence='estimation_method_performance.csv primary=True',cause='H不足/冗長性/S重複/微小信号/推定誤差が候補',support='単一原因は判断不能',remaining='新S/H/Yや別構造を同じ評価契約で比較',redesign='S/H/Yまたは時間構造の再設計候補'),
 dict(issue='推定方法',fact='Bは適切なOOF残差と対称なS/SH補正、Cは過去foldで調整、Dは共通.5重み',evidence='method registry / frozen_hyperparameters / paired_loss_comparisons',cause='共有基準や縮小で基準推定誤差を減らせる可能性',support='性能と安定性の両方で判定し、ゼロ縮小を成功にしない',remaining='B非線形・B全工程bootstrap・選択不確実性未評価',redesign='必要なら拡張は再契約後'),
 dict(issue='学習標本',fact='5主領域h1×12回の試合単位再標本化、同一drawを全両側へ適用',evidence='training_resampling_registry / uncertainty/',cause='標本の違いでMが変動する',support='固定設定下の変動は観測、心理/因果の原因を示さない',remaining='100以上/時間ブロック/選択再実行の精度は未確認',redesign='不確実性を前提とした候補評価'),
 dict(issue='球場欠測',fact='旧K PA validation27,640/27,640、NOW validation107,658/107,658でvenue_id欠測、trainも99.94%以上欠測',evidence='K_input_variables_missingness.csv;existing_input_availability.csv',cause='入力列があっても有効な調整情報が無い',support='欠測は確認済み。予測改善不足の原因とする比較は未実施',remaining='既存公式メタデータから予測時点で球場を補えるか、別仕様で影響検証',redesign='K-R3で時点整合したS補完を検討'),
 dict(issue='M連続性',fact='全元軸ACFとrun/境界を比較し、既知nullも実行',evidence='temporal_stability_comparisons / negative_control_results',cause='窓共有とモデル誤差による持続も可能',support='DGPに限定した構造例。実MLBの持続効果は未同定',remaining='実データで交換可能かつ窓整合のnull、時間過程の正解ラベル',redesign='イベント・固定起点・潜在状態を別候補で検討'),
 dict(issue='意思決定',fact='合法的選択集合を復元できていないため学習0',evidence='旧decision_denominator_audit / decision_input_fields',cause='観測非交代と合法的な非選択の混同が分母問題',support='保留のデータ理由は明確。采配の効果は判断不能',remaining='時点別利用可能投手・ロスター・制約/例外・非選択機会',redesign='台帳整備が先'),
 ]
 write(pd.DataFrame(facts),out/'facts_causes_evidence_remaining_issues.csv')
 redesign=[
 ('現行式を維持','条件付き期待値差として推定方法を継続','同じS/H/Yの追加予測期待値','既存時点別S/H/Yと凍結予測','数式は同じ、推定安定性の改善','推定誤差の一部','残る観測交絡/表現不足/推定器依存','検証による事後選択・未来能力参照','前向き同対象損失/安定性の両立','結果/行動/持続を別評価'),
 ('S/H/Yの再設計','venue補完、履歴の成立/未経験/未知、本人/チーム軸を見直す','予測時点の情報と過去の追加情報','公式メタデータと時点整合した既存履歴','条件付き期待値の入力・対象を改訂','無情報列、構造欠測、選択機会の誤解','媒介調整/比較対象変化/新たな交絡','全季能力・未来イベント・現球種混入','改訂前後の契約を固定し漏洩監査','現在状態と過去履歴の区別を明確化'),
 ('イベント起点型','事前イベントからの後続行動/結果の推移','比較可能なイベント後の条件付き関連','公式PBP順序・対照起点・観測機会','毎時点更新Mをイベント起点へ変える','窓共有/イベント距離の解釈','稀少イベント、交代/継続選択','未来ピーク起点・イベント定義の事後変更','支持域/negative control/時点監査','持続の問いに対応、因果/心理は別'),
 ('時間減衰型','履歴の経過距離を明示','固定起点のh別効果・減衰形','同起点h別Yと打切り記録','単なる隣接M相関と分ける','時間軸の混同','減衰形仮定/観測選択','有意hだけ選択・終点最適化','h共通対象と観測過程感度','持続性を直接対象化'),
 ('予想外度・予測残差','予測誤差とその後の履歴を区別','過去の予想外の結果と後続の関連','厳密OOF予測・実測・後続軸','今回Bの補正Mと、残差起点の別指標を区別','成功/失敗の状況依存','基準モデル誤差への依存','学習内残差/未来較正の混入','基準モデルとnull感度','過去の出来事の意味を明確化'),
 ('潜在状態型','観測行動/結果から逐次潜在状態を推定','観測不能な時間状態（心理と同一視しない）','投球/PAの時系列・欠測/介入過程','期待値差以外の状態推定','窓共有と測定誤差','状態の非識別性、仮定の多さ','未来を使う平滑化の事前推定への流用','filter/smoother区別・既知DGP・前向き予測','持続を表すが解釈は要検証'),
 ('固定起点h別指標','起点のS/Hを固定したh1〜5のプロフィール','個別hの追加情報と観測率','既存J/Kの個別未来PA','更新Mのrunを寿命としない','対象時点と予測先の混同','hで対象が減少し選択される','複数hから好都合な区間のみ選ぶ','同起点共通対象/領域別多重性','未来結果への持続範囲に対応')]
 red=pd.DataFrame(redesign,columns=['候補','基本的な考え方','推定対象','必要データ','現行Mとの違い','解決する可能性','新しい問題','漏洩リスク','検証可能性','研究定義との整合性']);write(red,out/'next_phase_redesign_candidates.csv')
 figures(data,pf)
 # Summary uses full domain-specific results, never best-only selection.
 window_summary=wins.groupby(['method','fold'])[['sign_agreement','spearman']].median().reset_index();model_summary=st[st.reference.isin(['A_linear','C_linear'])&st.comparison.isin(['A_hist','C_hist'])].groupby('reference')[['sign_agreement','spearman','rms_difference']].median().reset_index();unc=un.groupby('method')[['mean_same_sign_as_point','median_sd','mean_abs_point']].median().reset_index();neg=read(out/'negative_control_results.csv').groupby('truth')[['M_mean_abs','M_vs_true_RMSE','delta_MAE','ACF_lag1']].mean().reset_index()
 # Keep uncertainty units separate in report: only main h1 probability M are resampled.
 runtime=registry.fit_seconds.sum();new=int(registry.new_fit.sum());reused=registry[~registry.new_fit].model_path.nunique()
 docs=['README.md','docs/research_overview.md','docs/phase_i_results.md','docs/phase_i_handoff.md','docs/phase_j_analysis_plan.md','docs/phase_j_results.md','docs/phase_j_handoff.md','docs/phase_k_analysis_plan.md','docs/phase_k_results.md','docs/phase_k_handoff.md','docs/phase_k_r1_analysis_plan.md','docs/phase_k_r1_results.md','docs/phase_k_r1_handoff.md','docs/progress/K_R1_diagnostic_review.md']
 sources=json.loads((out/'read_sources.json').read_text());sources['full_reference_documents']={p:sha(Path(repo)/p) for p in docs};sources['reference_version']='K/I/J documents already read in this chat and reread relevant full/current K-R1/README/J plan; preserved versions matched input hashes';js(out/'read_sources.json',sources)
 counts_domain=pd.DataFrame(data.specs).groupby('domain').size().reset_index(name='logical_specifications')
 primary_perf=pf[pf.primary]
 outcome_primary=primary_perf[primary_perf.domain.isin(['score','reach','strikeout'])]
 main_gain=primary_perf[primary_perf.conclusion.eq('lower_loss')]
 change=[]
 for spec in data.specs:
  sid=spec['id'];z=st[st.specification.eq(sid)]
  aa=z[z.reference.eq('A_linear')&z.comparison.eq('A_hist')].iloc[0]
  cc=z[z.reference.eq('C_linear')&z.comparison.eq('C_hist')].iloc[0]
  change.append(dict(specification=sid,domain=spec['domain'],A_sign=aa.sign_agreement,C_sign=cc.sign_agreement,sign_difference=cc.sign_agreement-aa.sign_agreement,A_spearman=aa.spearman,C_spearman=cc.spearman,rank_difference=cc.spearman-aa.spearman,n=aa.n))
 change=pd.DataFrame(change);write(change,out/'stability_method_change.csv')
 n_sign_better=int(change.sign_difference.gt(1e-12).sum());n_sign_worse=int(change.sign_difference.lt(-1e-12).sum())
 method_gain_counts=primary_perf[primary_perf.conclusion.eq('lower_loss')].groupby('method').size().to_dict()
 additional_summary=f"主90比較の履歴追加改善は{len(main_gain)}件（方法別{method_gain_counts}、異なる論理仕様は{main_gain.specification.nunique()}）。得点・出塁・三振の主54比較は改善{int(outcome_primary.conclusion.eq('lower_loss').sum())}、悪化{int(outcome_primary.conclusion.eq('higher_loss').sum())}、未確認{int(outcome_primary.conclusion.eq('not_confirmed').sum())}。Cによるモデル間符号一致の上昇は24中{n_sign_better}、低下は{n_sign_worse}（残り同値/計算不能）。推定方法を変えるだけで主要結果予測の追加情報が得られたとは言えない。全主・補助の結果を以下に残す。"
 text=f'''# 作業K-R2：推定方法・安定性・妥当性（2026-12-18）

## 報告1：総合判定

**B：条件付き完了。** 事前固定24論理仕様・6方法版=144組の比較、全領域h1/3/5の前向き検証/学習窓、5領域の12回試合bootstrap、診断・可視化・資料・監査を実施。Bの非線形offset、初期窓のOOF補正、Bを含む全工程再標本化、100回以上の精密分位、実MLBの有効な履歴交換nullは未実施/未成立。この制約を隠して全ての安定性が解決したとはしない。工程判定とMの有効性/採用を区別する。テスト・独立監査と保護の最終結果は報告18・final_audit.json。

基本式M=E[Y|S,H]−E[Y|S]と研究定義を維持：**流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。** 新規S/H/Y・総合M・開始終了閾値・寿命・正式採用・K-R3/K-R4/Lは実行していない。統計的関連、追加予測価値、推定安定性、時系列持続性、因果、心理は別の問いである。

{additional_summary}

## 報告2：Git・作業環境

開始/現在development_10、HEAD/main=be3d1f9a62b7c21bc3b02c040e7c3b04dc953842、development_9=dce8c6af3ff29f0ce3ecbea1e8dba56742cc7d9f。開始時クリーン、K-R1コミットは開始HEADの親として含まれ、mainとのツリー差なし。既存development_10を使用した。禁止Git/リモート操作なし。READMEは追記のみ、K-R2新規コード/テスト/資料は未コミット。開始/終了refs・ファイル一覧はinitial_environment.json / final_git_status.txt / changed_files.csv。

## 報告3：既存資料とデータ保護

README・概要、I/J/K/K-R1の計画/結果/引継ぎ/進捗と指定K-R1全24成果物を照合。全文参照資料のSHA、実読CSVの行/列・SHAはread_sources.jsonとK_R1_input_inventory.csv。K-R1の391=A0/B373/C18、意思決定保留別1、主116/補助275、主60改善0/悪化13、期間比較16/未実施375、逆方向比較42/基準内追加5を保持して確認した。同じA予測のCI/qがKと異なる場合は、今回の固定seed20261218と主/補助・領域別の比較ファミリーが違うためであり、新たな独立再現とは呼ばない。過去の工程Aと指標Aを混同しない。

分割はtrain1705（2026-03-25〜08-04）、validation364（08-05〜08-31）、最終360。game_pkの正確な集合とsplit SHAはdata_split_audit.json、入力封印SHAはsealed_training_inputs.json。最終360は分割メタデータの件数と非重複だけ確認し、Yの解析・推論・fitは0。全季rawを読み込んで後から分割しない。A〜K-R1の旧ファイルを保護し、変更せず新専用出力だけへ保存。

## 報告4：事前計画と代表仕様

主15=score/reach/strikeout/swing/zone各h1/3/5、S0、結果H4/行動H7。補助9は得点数/whiff/chase/FF比率/横位置/FF NOW/S2 score/S3 reach/NOW zone。FFは24中1で特別扱いしない。意思決定は同格の研究対象として別枠保留。選定/非選定全391理由はrepresentative_specifications.csv / specification_selection_reasons.csv。新しいvalidation結果を見る前に選定・契約を保存した。旧結果に基づく診断対象選定なので独立再現ではない。

{table(counts_domain)}

事前計画SHA={data.contract['plan_sha256']}。モデル・乱数20261218・300ゲームbootstrap・BHファミリー・12学習bootstrap・上限1800実モデル/80合成モデル・4threadsを固定。実用最小改善/許容悪化に客観的根拠がなく正式閾値を作らない。較正は評価診断のみで予測値を再較正しない。失敗/未実施を別評価へ置換しない。補正の初期OOF対象不在はNAであり0でない。

## 報告5：評価coverageの改善

旧Kの方向付き結果は改変せず、対称な符号/順位を両向き検索するK-R2処理を実装した。directional_comparison_audit.csvで元198比較の方向不変を確認。old_391_criterion_coverage.csv / old_K_adoption_rules_preserved.csvで元391を維持。未実施375を不安定と呼ばない。実施通過/未達/未実施/適用外/データ不足/計算不能/監査不合格を区別し、定数Mの順位相関を不合格値0で埋めない。

新144組のcriterion_coverage.csv / candidate_evaluation.csvは予測/モデル/学習窓/較正/再標本化/感度を別欄に持つ。Kの符号.8・Spearman.5・較正点推定非悪化等を維持。B/Dの両系列条件は適用外、B初期窓は未実施/不足、全S感度網羅は未実施で正式採用しない。安定性だけの上昇、Mのゼロ縮小だけは成功でない。

## 報告6：現行Mの学習安定性

各foldは学習終了<評価開始、game非重複。Cの外側OOFは前foldまでの候補損失だけで選び、初回base固定。全3foldで選択した成績は探索CVとして区別する。Bは過去OOF残差があるfold2/3のみ、最初の約40%学習領域では残差を作らない。S2/S3のRE/LIは既存fold学習参照のまま。全学習基準fの誤差/OOF/検証を分けた（training_in_sample_performance.csv / temporal_oof_performance.csv / temporal_oof_common_cohort.csv）。

同じvalidation起点への初期40/60/80%相当モデルと全trainの安定性中央値：

{table(window_summary)}

学習窓変更は標本量と季節・選手構成・分布変化が同時に変わり、単独因果を分離しきれない。共通起点を使用して対象の違いによる見かけの差は避ける。B初期窓欠落を補完しない。h3/h5も今回追加してh1だけの結果に一般化しない。

## 報告7：推定方法別比較

Aは既存独立2モデル、Bは共有基準f＋S/SHの対称補正、Cは同じ入力で正則化/葉数だけを変えtrain内で公平に両側選択、Dは両側共通.5/.5平均。B二値/比率はlogit-offset、countはlog-offset、連続はRidge残差。最終Mは確率/期待値尺度で差を取り、log-odds差やHのみ残差予測を流れとみなしていない。単純クリッピングで出力を隠さない。Bの補正学習はOOF有効部分でAの全学習より少なく、方法固有の有効標本差も併記する。

Cはlinear基準/強正則化の2候補、HGB基準/L2のみ50/葉のみ3の3候補。全選択値はfrozen_hyperparameters.json、全候補はhyperparameter_search_results.csv。SとSHの選択機会は同じ。正則化と複雑度を混ぜた単一原因とはしない。Dに最適重み探索はなく、構成モデルとの関連を独立証拠としない。

方法対同系列Aの**SH予測損失差**（全主/補助の診断比較）：

{table(method_counts)}

Dは各仕様でA_linear/A_histの2基準と比較するため件数が倍になり、独立な証拠として加算しない。これはΔL(H−S)そのものの差とは別であり、paired_loss_comparisons.csvにincremental_loss_differenceと対応区間も保存。弱いSを意図して選んでH価値を強調していない。方法C/Dが基準Sを改善しても、Hの追加価値が改善したと自動解釈しない。SH予測を各24仕様で比べると、C_linearはA_linearに対して4改善・0悪化・20未確認、C_histはA_histに1改善・0悪化・23未確認。BはA_linearに1改善・5悪化・18未確認。DはA_linearに11改善・0悪化・13未確認だが、A_histには1改善・5悪化・18未確認。平均化が弱い構成より良くても強い構成に一律に優越したとは言えず、追加Hの価値とも別である。

## 報告8：推定不確実性

5主領域h1、12ゲーム抽出seedを両側/系列/方法に共有、計60仕様×抽出訪問を実行。各drawは1705ゲームを復元抽出、特徴量履歴を再接続せず元ゲームの行を出現回数分使用。前処理も再fit。A/Cを再学習しDを同じ構成から導出。Cのハイパーパラメータ選択は固定し、モデル選択の再実行は含まない。BのOOF生成込み全再標本化は予算上未実施。12回の経験分位は粗く、精密な95%区間や持続的因果効果CIではない。

5領域h1（全て確率差）の中央値：

{table(unc)}

各起点の点M/学習標本平均/中央値/SD/粗い.025/.975分位/正負・ゼロ率/点符号一致をuncertainty/*.csvへ保存。固定モデルの評価標本300bootstrap、学習標本差、期間差、系列差、選択差を分離した。事前に100回以上を目標とする選択肢を検討し、計算量を抑えて全5領域を維持するため12回と固定した。少数回という限界を改善した仕様の選別で隠していない。

## 報告9：得点・出塁・三振

主比較は全て個別未来PA、h1現在PA。以下は全主15×6=90比較で、得点・出塁・三振の計9論理h組に他領域も並記したもの。各領域の主指標LL、負のΔLは改善、CI上限<0かつ領域別BH q<.05でlower_lossとする。CI/p/qの条件を混ぜない。

{table(primary)}

全絶対損失/差/CI/q/対象n/ゲーム/機会/単位はestimation_method_performance.csv。得点数runsは補助MAE、単位期待得点。出塁は研究定義（安打＋非敬遠四球＋HBP）、三振は攻撃結果で同投手の将来奪三振とは別。未確認は効果ゼロの証明ではない。方法を変えた結果だけでS表現/過学習/真のH情報の有無を一意に特定しない。主90比較の改善2行は同じSwing h3（22,441起点PA）のA_linearとC_linearで、LL差はそれぞれ約−0.0000687422/−0.0000687157、95%区間は約[−0.00011527,−0.00002493]/[−0.00011525,−0.00002491]、qはいずれも約0.029636。Cは強正則化を選んでいるが改善幅はほぼ同じで、H追加価値の大きな改善を示す結果ではない。

## 報告10：打者行動

swing h1/3/5を主、whiff/chase h1を補助とし、既存改善の2例だけを対象にしなかった。Swingは物理球、Whiffはswing、Chaseはzone外機会を分母に機会加重。未来同チーム打者は起点打者本人とは限らない。Bは比率のbinomial offsetで同じ機会分母を維持。F26初球Swing/F27本人Chaseの関連を同じ検定の再現とは呼ばない。

打者の主18比較は報告9のbatter_behavior、補助12比較は報告11のbatter_behavior行を参照。全領域の補助54比較を主と混ぜない。旧swing h3/whiff h1の改善はK-R1台帳に保持、新方法の結果・安定性は上書きせず別版として保存した。

## 報告11：投手行動

zone h1/3/5が主、FF比率/横位置/FF NOW/NOWzoneは補助。球速は24中1仕様で特別な再標本化を与えない。FF速度単位km/h、横位置feet、比率は確率。条件付きFF/既知ゾーン/継続登板により対象が選択される。IDを事前能力の完全調整としない。球速構成変化と同じ球種の速度変化、同じ投手と投手間差を分離する必要が残る。

全補助仕様の結果（他領域も含む）：

{table(aux)}

モデル間の符号/順位中央値（全24同一起点比較、単位を平均せずM差の大きさは各行CSVを参照）：

{table(model_summary,['reference','sign_agreement','spearman'])}

context_player_stability.csvで選手/チーム/アウト/イニング群を記述した。群別差から能力・疲労・意図の原因を特定しない。入力監査ではvenue_idが検証全欠損で、trainもほぼ欠損。モデルは空列を処理するが実質的な球場調整はできていない。既存Sを無断補完せずT10/K-R3へ残した。

## 報告12：意思決定

公式PBPと投手交代台帳、新旧ID/順序/登板位置/球数は利用可能。しかし合法選択集合、当該時点の利用可能な代替投手、非交代が真の選択であった分母は未成立。旧K train129,289開始（交代10,547/続投114,852/不明3,890）、validation27,640（2,270/24,517/853）を参照する。不明を非イベントや代替投手ゼロへ置換しない。T11は可用性監査のみ、意思決定Mの学習0、交代確率と交代後結果も別である。

## 報告13：時系列・持続性

元の全完了PA/物理球軸へM欠損を戻し、ACF1〜10、符号run/反転、半境界/交代同異、同一投手/打者の補助軸を保存。元軸を詰めず、半終了/交代/試合終了/未来PA不在/行動機会0/unknown/実測0を区別する。ACFは記述点推定、ACF自体の新CIは未実施と明記。固定起点h1/3/5と起点を更新した連続Mは別の問いで、h共通起点感度も保存した。observation_process_detailed_audit.csvでは未来targetなし・実投球機会0・機会不明・観測Y0・混合選手・半回を越えるtarget・連続登板でtarget不在を重複属性として区別し、Y欠損を0にしない。

既知DGPのnull/positive各20seed・計40実験（合成Ridge計80fit）では、S独立・過去3/5窓H・全ゲーム分割で真のMを既知とした。

{table(neg)}

このDGP内での有効な構造対照は成立。Hベクトル入替えの実変更率・保持/破壊構造・対象数・欠測はnegative_control_effective_coverage.csv。S独立の仮定内ではrow S/H組合せは可能だが、入替え後の隣接窓の整合性は壊れるので時間nullと呼ばない。**実MLBのS0完全一致入替えは変更0で未成立のまま**。シミュレーションの真値があることを、現実の流れの有無の証拠にしない。CUSUMの正式閾値・開始終了・寿命は決めない。

## 報告14：T01〜T14

{table(pd.DataFrame(tasks,columns=['ID','今回の状態','根拠・残課題']))}

## 報告15：原因分析

{table(pd.DataFrame(facts))}

過学習だけ、Sだけ、Hだけと単一原因へ絞らない。学習内とOOF/検証は時期と標本が異なり、その差だけで過学習の因果原因は確定しない。現在情報、構造欠測、履歴重複、対象機会、推定器と正則化、標本差、基準モデル誤差、分布変化、真の微小信号、式の構造が候補として残る。「支持されなかった」は原因否定ではなく、この条件で支持を確認できなかった意味である。

## 報告16：現行Mの総合評価

Mの非ゼロ、低相関、自己相関、平均化の安定化だけを流れの存在/因果/心理の証明にしない。モデル予測差を計算することと、追加予測情報・安定性・持続性・実用性の支持は別。candidate_evaluation.csvは方法別に両方支持/片方不足/両方不足/性能悪化/検証不足を分類し、正式採用は全件False。B/Dは比較系列の構成上、既存の両系列採用条件の適用外があり、好成績だけでAに昇格しない。

検証364試合を反復利用した診断比較であり、全研究の多重性や選択の不確実性を保証しない。CIが0を含むこと、改善が小さいこと、モデル不一致の原因は区別する。CI幅を検出力/最小検出効果と呼ばない。現行基本式を維持することを最終目標とせず、式が研究定義の持続/意思決定を十分測るかは未確定である。

## 報告17：K-R3以降の再設計候補

{table(red)}

今回の検証を理由に新構造を直ちに実装せず、現行式維持、S/H/Y改訂、構造変更を次工程で比較する。イベント/時間減衰/予想外度残差/潜在状態/固定起点hの各推定対象と漏洩リスクを分ける。

## 報告18：成果物・テスト・監査

新規実データ推定器{new}、再利用した旧推定器ユニーク{reused}。学習stage wall={train['wall_seconds']:.1f}秒、モデルfit/ロード累計={runtime:.1f}秒。再学習は5仕様×12回=60訪問、同一12抽出を各領域に共有し独立な60ゲーム標本とは数えない。合成対照80fitと単体テストのtoy fitは実モデル数から分離。メモリ・時間・警告はmodel_training_registry.csv。球場全欠損を含む前処理警告を隠さない。bootstrap B、B非線形、モデル選択再標本化、ACF CI、100回以上の精密区間は未実施。

既存/新規テスト・独立検算・旧成果SHA/全refs・README追記・禁止操作・最終Y未使用はverify stageでfinal_audit.jsonへ保存。新規コードはsrc/phase_k_r2/、scripts/prepare_phase_k_r2.py、scripts/run_phase_k_r2.py、tests/test_phase_k_r2.py。4研究資料とREADME追記。大量モデル/予測/図は専用iCloud出力{out}、repo outputにリンク。artifact_inventory.csvとcode_fingerprints.jsonで版と全成果を識別できる。

主要数値はevidence_ledger.csvの系列/方法/単位/対象/CI/q/CSV行/SHA、予測キーと分母はprediction_inventory.csvで追跡。独立検算は学習本体のscores/paired関数を呼ばず、保存予測から別処理で損失・CI・M・再標本化を再計算する。テスト成功は科学的妥当性の証明ではない。

## 報告19：K-R3への引継ぎ

最優先は、①実質欠損の現在状態（特に球場）とID/能力の時点監査、②Hの構造的未成立/未知と本人/チーム軸、③観測機会/交代/境界と実MLB有効null、④予測改善・安定性・学習不確実性の同時達成、⑤意思決定分母の成立である。新しい結果を見て同じvalidationで仕様を繰り返し変更しない。

推定方法の変更で改善した/しなかった点を主/補助の全表に残し、現行式だけに固執しない。K-R3は上記候補を時点・推定対象・評価契約から選定する別作業。最終360試合はその選定や補完・fit・推論へ使用しない。K-R3/K-R4/Lは今回実行していない。
'''
 (Path(repo)/'docs/phase_k_r2_results.md').write_text(text)
 handoff=f'''# K-R2からK-R3への引継ぎ

工程B：条件付き完了。24論理仕様×6方法の診断比較、3forward fold、同一検証起点の期間感度、5領域12回ゲームbootstrap、既知DGP null/positiveを実施。詳細19項目はphase_k_r2_results.mdと専用出力を参照。

- 新規実モデル{new}、旧ユニーク{reused}再利用。基本式・定義・既存S/H/Y・固定分割を維持。
- A独立2モデル/B共有基準＋対称OOF補正/C正則化・葉数単独変更/D両側共通.5平均。モデル選択はtrain内のみ。B非線形・B初期窓・B全工程bootstrap/選択不確実性は未実施。12回の経験分位を精密95%CIとしない。
- 方向対称な比較とcoverage状態を分離。元K/K-R1のA0/B373/C18と意思決定保留1は変更しない。
- venue_idは検証全欠損、trainもほぼ欠損。球場を十分調整したと解釈しない。新S補完は別仕様として時点を監査してから行う。
- 実MLBのH交換nullは未成立。既知DGP対照の成立を現実の無流れの証拠にしない。h間共通対象/継続登板/機会観測選択を残す。
- T01〜T14、全主/補助の改善/悪化/未確認、方法/期間/学習標本の安定性は各CSV。改善だけを残さず主/補助を分離する。候補採否は正式採用しない。
- 次にS/H/Y改訂・イベント/時間減衰/予想外度/潜在状態/固定起点hの別構造を比較検討。今回それらの実装・新規学習なし。意思決定は合法集合/利用可能選手/非交代分母を先に復元。

既存成果を上書きせずdevelopment_10未コミット。最終360試合Y未使用、K-R3/K-R4/L未実行。新工程でも同じ反復validationを独立試験と呼ばず、最終評価を選定に使わない。
'''
 (Path(repo)/'docs/phase_k_r2_handoff.md').write_text(handoff);(Path(repo)/'docs/progress/K_R2_estimation_method_review.md').write_text('# K-R2：推定方法の検証（2026-12-18）\n\n工程B。24仕様・6方法・3forward CV・5領域12ゲームbootstrap・既知DGP対照を実施。制約と全結果はphase_k_r2_results.md、次工程はphase_k_r2_handoff.md。原成果/分割/基本式は保持、development_10未コミット、最終360Y/K-R3以降未使用。\n')
 with (Path(repo)/'README.md').open('a') as f:f.write(f'''\n\n## 作業K-R2：推定方法・安定性の比較\n\n**B：条件付き完了**。既存の基本式とS/H/Yを維持し、24論理仕様でA独立2モデル/B共有基準OOF補正/C正則化・複雑度/D共通等重みを比較。主15を5領域均等に固定。5主領域h1で試合単位12回再学習、既知DGP対照を実施。B非線形・全工程bootstrap、実MLBの交換null、精密な多数回区間は未実施。`venue_id`は検証全欠損で、球場調整の成立と解釈しない。\n\n[計画](docs/phase_k_r2_analysis_plan.md)・[19項目の結果](docs/phase_k_r2_results.md)・[引継ぎ](docs/phase_k_r2_handoff.md)。出力は`output/{out.name}`（iCloud実体）。development_10のみ、未コミット、最終360YとK-R3/K-R4/Lは未使用。\n\n```sh\n# 新規の未使用出力へ準備し、全stageに同じ出力を指定する\n.venv-research/bin/python -B scripts/prepare_phase_k_r2.py --output /path/to/phase_k_r2_NEW\n.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage train --output /path/to/phase_k_r2_NEW\n.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage analyze --output /path/to/phase_k_r2_NEW\n.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage report --output /path/to/phase_k_r2_NEW\n.venv-research/bin/python -B scripts/run_phase_k_r2.py --stage verify --output /path/to/phase_k_r2_NEW\n```\n\n学習は専用出力のSHA一致キャッシュから再開でき、reportは二重追記を拒否する。旧Kのtrain/predictを実行しない。主/補助・反復validation・学習標本不確実性を区別し、正式な流れ指標は採用していない。\n''')
 for path in ['docs/phase_k_r2_analysis_plan.md','docs/phase_k_r2_results.md','docs/phase_k_r2_handoff.md','docs/progress/K_R2_estimation_method_review.md']:(out/Path(path).name).write_bytes((Path(repo)/path).read_bytes())
 js(out/'report_written.json',dict(completion='B',real_new_models=new,old_unique_models=reused,training_resamples_per_primary_h1=12,real_candidates=len(pf),candidate_status_counts=cover.candidate_status.value_counts().to_dict(),main_domain_counts=counts_domain.to_dict('records'),hold_decision=True,scientific_formal_adoption=False))
 print('REPORT_WRITTEN',flush=True)

def verify(repo,out):
 from .verification import verify as run_verify
 run_verify(repo,out)
