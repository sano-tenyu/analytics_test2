"""Generate full formula validation reports, diagnostics and stable paired M tables."""
from pathlib import Path
import argparse,json,re,subprocess
import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old

def main(o):
 p=Path.cwd()
 def read(n):return pd.read_csv(o/(n+'.csv'))
 def save(d,n):pd.DataFrame(d).to_csv(o/(n+'.csv'),index=False)
 def table(d):
    def fmt(x):return '—' if pd.isna(x) else f'{x:.6f}' if isinstance(x,float) else str(x).replace('|',' / ')
    return '\n'.join(['| '+' | '.join(d.columns)+' |','| '+' | '.join(['---']*len(d.columns))+' |']+['| '+' | '.join(fmt(x) for x in row)+' |' for row in d.itertuples(index=False,name=None)])
 def doc(n,s):(p/'docs'/('phase_k_r3_8_'+n+'.md')).write_text(s+'\n')
 c=json.loads((o/'analysis_contract.json').read_text());r=read('prediction_comparisons');pr=r[r.comparison_family.eq('primary')];h=read('fixed_origin_comparisons');a=read('adjusted_associations');boot=read('full_pipeline_bootstrap');valid=boot[boot.status.eq('complete')]
 summ=r.groupby(['comparison_family','decision']).size().unstack(fill_value=0).reset_index();save(summ,'comparison_summary');hs=h.groupby(['family','decision']).size().unstack(fill_value=0).reset_index();save(hs,'persistence_summary');ds=pr.groupby(['domain','decision']).size().unstack(fill_value=0).reset_index();save(ds,'domain_summary')
 # Correct supplementary families within each registered test set, preserve originals.
 extra_names=['continuous_and_same20','estimation_method_comparisons','scale_sensitivity','zscore_sensitivity','separate_parameter_comparisons','F_hypothesis_connections','P_hypothesis_connections','P07_personal_incremental','personal_team_comparisons','offense_defense_directional','isolated_component_ablation']
 for name in extra_names:
    x=read(name)
    if 'p_value' in x:
       if name=='F_hypothesis_connections':x['q_value']=old.bh(x.p_value)
       elif name=='P_hypothesis_connections':x['q_value']=old.bh(x.p_value)
       elif 'q_value' not in x:x['q_value']=old.bh(x.p_value)
       if 'difference' in x:x['decision']=np.where(x.q_value.lt(.05)&x.ci_high.lt(0),'improved',np.where(x.q_value.lt(.05)&x.ci_low.gt(0),'worse','unconfirmed'))
    save(x,name+'_final')
 # Multiplicity-corrected results and uncertainty without arbitrarily declaring equivalence.
 effects=pr.copy()
 for threshold in [.001,.005,.01]:effects[f'CI_inside_relative_{threshold}']=(effects.relative_CI_low.gt(-threshold)&effects.relative_CI_high.lt(threshold))
 save(effects,'effect_size_sensitivity')
 # Pair only four designated models in chunks, avoiding memory pressure from all points.
 cols=m.KEY+['domain','target','family','model','Y','prediction','game_date','inning','margin','LI','base','home_batting','official_starter','batting_team_id','pitcher','batter']
 chunks=[]
 for x in pd.read_csv(o/'paired_predictions.csv.gz',usecols=cols,chunksize=250000,low_memory=False):
    z=x[x.model.isin(['B00','B01','B07','B16'])].copy()
    if len(z):chunks.append(z)
 q=pd.concat(chunks,ignore_index=True);del chunks
 keys=m.KEY+['domain','target','family'];assert not q.duplicated(keys+['model']).any()
 meta=q[q.model.eq('B00')].drop(columns=['model','prediction']).copy()
 values=q.pivot(index=keys,columns='model',values='prediction').reset_index();z=meta.merge(values,on=keys,validate='one_to_one');assert len(z)==len(meta) and z[['B00','B01','B07','B16']].notna().all().all()
 z['M_old']=z.B01-z.B00;z['M_new']=z.B07-z.B00;z['M_incremental']=z.B16-z.B01
 z.to_csv(o/'four_model_M.csv.gz',index=False);del q
 st=[];dist=[]
 for domain,x in z.groupby('domain'):
    for name in ['M_old','M_new','M_incremental']:
       q0=x.pivot(index=m.KEY,columns='family',values=name).dropna()
       if {'linear','hist'}<=set(q0):
          for label,data in [('all',q0),('top_abs_quartile',q0[q0.abs().max(axis=1).ge(q0.abs().max(axis=1).quantile(.75))])]:
             corr=data['linear'].corr(data['hist'],method='spearman') if data['linear'].nunique()>1 and data['hist'].nunique()>1 else np.nan
             st.append(dict(domain=domain,M=name,scope=label,n=len(data),sign_agreement=(np.sign(data['linear'])==np.sign(data['hist'])).mean(),pearson=data['linear'].corr(data['hist']),spearman=corr,linear_mean_abs=data['linear'].abs().mean(),hist_mean_abs=data['hist'].abs().mean(),top_overlap=(data['linear'].abs().ge(data['linear'].abs().quantile(.9))&data['hist'].abs().ge(data['hist'].abs().quantile(.9))).sum()/max(1,data['linear'].abs().ge(data['linear'].abs().quantile(.9)).sum())))
       for fam,y in x.groupby('family'):
          v0=y[name];dist.append(dict(domain=domain,M=name,family=fam,n=len(v0),mean=v0.mean(),mean_abs=v0.abs().mean(),sd=v0.std(),q025=v0.quantile(.025),q975=v0.quantile(.975)))
 st=pd.DataFrame(st);st['existing_gate']=np.where(st.sign_agreement.ge(.8)&st.spearman.ge(.5),'pass','not_passed');save(st,'model_stability');save(dist,'momentum_distribution')
 # Exploratory subgroup contrasts with fixed prior state breakpoints; add ability groups from training distribution.
 d=joblib.load(o/'prepared_full.joblib');cut={k:d.loc[d.dataset_split.eq('train'),k].median() for k in ['batter_prior_reach','pitcher_prior_K']}
 q=z[z.domain.isin(m.MAIN)&z.family.eq('linear')].merge(d[m.KEY+['batter_prior_reach','pitcher_prior_K']],on=m.KEY,validate='many_to_one')
 q['phase']=pd.cut(q.inning,[0,3,6,99],labels=['early','middle','late']);q['margin_band']=np.where(q.margin.abs().le(1),'close',np.where(q.margin.abs().ge(5),'blowout','middle'));q['lead']=np.sign(q.margin);q['LI_band']=np.where(q.LI.ge(1),'LI>=1','LI<1');q['RISP']=q.base.astype(str).str.zfill(3).str[-2:].ne('00');q['batter_ability']=np.where(q.batter_prior_reach.notna(),np.where(q.batter_prior_reach.ge(cut['batter_prior_reach']),'higher','lower'),'unknown');q['pitcher_ability']=np.where(q.pitcher_prior_K.notna(),np.where(q.pitcher_prior_K.ge(cut['pitcher_prior_K']),'higher','lower'),'unknown');q['date_band']=np.where(q.game_date.le('2026-08-18'),'early_validation','late_validation')
 rows=[]
 for domain,x in q.groupby('domain'):
    k=next(k for name,target,k in m.TARGETS if name==domain)
    for col in ['phase','margin_band','lead','LI_band','RISP','official_starter','home_batting','batting_team_id','batter_ability','pitcher_ability','date_band']:
       for name,v0 in x.groupby(col,observed=True):
          if len(v0)<100 or v0.game_pk.nunique()<20:continue
          rows.append(dict(domain=domain,group=col,level=str(name),n=len(v0),**m.boot(v0.Y,v0.B00,v0.B07,v0.game_pk,k)))
 sr=pd.DataFrame(rows);sr['q_value']=sr.groupby('domain').p_value.transform(old.bh);save(sr,'subgroup_robustness')
 # Candidate parameter distributions, theoretical and empirical durations kept apart.
 curves=[]
 for (domain,adjustment),x in a.groupby(['domain','adjustment']):
    x=x.sort_values('h');beta=x.effect.to_numpy();line=np.polyfit(x.h,beta,1)
    curves.append(dict(domain=domain,adjustment=adjustment,h1_effect=beta[0],h1_q=x.q_value.iloc[0],linear_slope=line[0],sign_consistent=bool(np.all(beta>0) or np.all(beta<0)),empirical_half_life=np.nan,reason='no stable replicated contiguous predictive and statistical duration; no forced half-life'))
 save(curves,'empirical_half_life')
 # Preserve per-criterion evaluation for all candidate families, with direct evidence and scope.
 candidates=pd.DataFrame([
 ('N01','WPA only','B03','D'),('N02','RE24 only','B04','D'),('N03','equal mix','B06','C'),('N04','weight selection','N08_domain','E'),('N05','fixed window','B06','D'),('N06','fixed exponential','B07','B'),('N07','domain decay','N07_rho_only','E'),('N08','joint weights/decay','N08_shared','E'),('N09','W/R shared','B08','C'),('N10','W/R different','N10_Wfast','E'),('N11','LI weighted','B09','C'),('N12','state C','N12','E'),('N13','state decay','N13_joint','E'),('N14','positive/negative','B11','C'),('N15','offense/defense','B12','B'),('N16','elapsed-time','B13','C'),('N17','event origin','B14','C'),('N18','residual mixing','B15','C'),('N19','alternative kernel','N19_linear','C')],columns=['id','formula','model','classification'])
 cr=[]
 for x in candidates.itertuples():
    rows=r[r.model.eq(x.model)&r.baseline.eq('B00')];main=rows[rows.domain.isin(m.MAIN)]
    cr.append(dict(id=x.id,formula=x.formula,model=x.model,classification=x.classification,n=len(rows),main_improved=int(main.decision.eq('improved').sum()),main_worse=int(main.decision.eq('worse').sum()),all_improved=int(rows.decision.eq('improved').sum()),reason='B: isolated exploratory result / limited comparison candidate; D: required simple baseline; C: descriptive; E: selection or identification uncertain'))
 cand=pd.DataFrame(cr);save(cand,'formula_evaluation')
 criteria=['数学的一貫性','野球的解釈','現在状態の言い換えからの区別','異なる履歴の識別','順序','方向','強度','蓄積減衰反転','調整後関連','Sを超える予測','Hを超える増分','複数時点の持続','モデル安定性','学習標本安定性','部分集団頑健性','情報漏洩','複雑性の利点','不確実性・適用限界']
 vv=[]
 for item in cand.itertuples():
    for i,label in enumerate(criteria,1):
       if i in [1,2,4,5,6,7,8]:status='部分的に確認' if i in [4,5,8] else '確認済み';reason='数学監査・観測系列; 集約による情報損失/欠測制約'
       elif i==3:status='部分的に確認';reason='望遠和・条件状態・集約衝突'
       elif i==9:status='部分的に確認' if item.id=='N06' else '検証不能';reason='SH線形の得点h1/4/5に関連、Sのみ・非線形では支持未確認; 他候補個別関連未網羅'
       elif i==10:status='部分的に確認' if item.all_improved else '確認できず';reason=f'B00対応比較改善 {item.all_improved}、主改善 {item.main_improved}、主悪化 {item.main_worse}'
       elif i==11:status='部分的に確認' if item.id=='N06' else '検証不能';reason='主B16対B01では改善未確認、補助h9初球Swingで単発の改善。全候補H増分未網羅'
       elif i==12:status='確認できず';reason='連続した複数時点で安定した支持なし'
       elif i==13:status='部分的に確認' if item.id=='N06' else '検証不能';reason='代表Mのモデル間比較'
       elif i==14:status='部分的に確認' if item.id in ['N05','N08'] else '検証不能';reason='代表有限20PA、OOF offset全工程100再抽出; 候補全体未評価'
       elif i==15:status='部分的に確認' if item.id=='N06' else '検証不能';reason='N06部分集団の探索的比較'
       elif i==16:status='部分的に確認';reason='固定分割・起点・fold監査成功、提供WE内部期間不透明'
       elif i==17:status='確認できず';reason='同一ラグ・成分比較、安定した利点なし'
       else:status='確認済み';reason='CI、MDE、適用・残存制約を保存'
       vv.append(dict(formula=item.id,criterion=f'V{i:02}',definition=label,status=status,evidence=reason))
 save(vv,'definition_validity_V01_V18')
 # Causes systematically recorded; evidence is a diagnostic, not a confirmed causal explanation.
 causes=[
 ('D01','小さい追加情報','相対CI/MDE感度','実用閾値未確立'),('D02','Sに履歴情報保持','B19対B07・S/SH調整','Sの完全性不明'),('D03','WPA/RE24数学的重複','前工程望遠和と完全prefix','区間欠測'),('D04','順序圧縮','5/20ラグ対集約・衝突','別表現の可能性'),('D05','W/R相殺','分離・同rho一致・前工程異符号','選手ごとの差'),('D06','時間構造不適合','rho候補・連続探索・非指数対照','真の構造不明'),('D07','目的別履歴','fold領域別選択','独立検証未実施'),('D08','個人とチーム混在','personal_team、P07','個人時系列追加'),('D09','能力疲労役割','S追加、S08/09合成','未観測コンディション'),('D10','正負相殺','N14差分/分離、S04','心理意味未観測'),('D11','条件別のみに効果','部分集団全結果・S12','交互作用の独立評価'),('D12','有効標本不足','1000クラスタ/MDE','小群の検出力不足'),('D13','誤差欠測','共通5PA、時刻、RE延長欠損','取得制約'),('D14','モデル表現能力','linear/hist/平均/OOF/強正則化','他モデル候補'),('D15','推定不安定','100全工程再標本化、符号順位','他領域再抽出'),('D16','パラメータ識別','fold/連続曲面/選択分布','境界・平坦性'),('D17','WE/LI定義','RE-only/S無WE LI感度、LI除去','Statcast内部期間不明'),('D18','適格選択','h別観測率、共通h10、decision分母なし','選択バイアス'),('D19','未観測心理','観測データに心理指標なし','直接測定未成立'),('D20','対象条件で定義支持なし','主要予測・持続・安定性を総合','否定断定不可')]
 diag=pd.DataFrame(causes,columns=['id','candidate','diagnosis_evidence','unresolved']);diag['status']='原因として確定せず';opp=['CIに微小効果を含む; 実用幅未確立','S強化でもすべての候補が同じになるわけではない','有限・非線形履歴は望遠和に還元されない','個別ラグも安定改善していない','分離型の主改善なし','別核にも安定改善なし','領域別選択の相対損失差自体は小さい','個人履歴にも安定改善未確認','調整しても未観測要因が残る','正負分離のみで安定改善なし','部分群は多重性・小標本の制約','十分大きい効果には検出力がある合成結果','観測完備群でも安定改善未確認','非線形・平均・正則化でも限定的','一部反復で負の損失差','最適化曲面から真の値は特定できない','RE単独でも改善未確立','共通観測感度も安定改善なし','心理状態を測定していない','孤立したh5/h9等の限定的関連は残る']
 diag['opposing_evidence']=opp;diag['next_action']=diag.unresolved;save(diag,'failure_diagnosis_D01_D20')
 # All old hypotheses mapped, original results preserved.
 ftext=(p/'docs/hypotheses_36.md').read_text();titles={int(i):name for i,name in re.findall(r'^- (\d+)　(.+)$',ftext,re.M)}
 fconn=read('F_hypothesis_connections_final');fids=set(fconn.hypothesis)
 frows=[]
 for i in range(1,37):
    orig=re.search(r'^\| '+str(i)+r' \|.*$',(p/'docs/phase_f_hypothesis_results.md').read_text(),re.M)
    frows.append(dict(id=i,hypothesis=titles.get(i,''),old_F=orig.group(0) if orig else '',new_status='representative proxy comparison' if i in fids else 'not directly repeated; retained for subsequent work',limitation='original time unit and eligibility preserved in prior phase; current representative uses PA origin, not exact F replication'))
 save(frows,'F36_registry')
 pconn=read('P_hypothesis_connections_final');oldhyp=pd.read_csv(m.pre.PREVIOUS/'hypothesis_final_status.csv');pids=set(pconn.id)
 oldhyp['K_R3_8']=oldhyp.id.map(lambda x:'exact event order available subset' if x in pids else 'previous constraints retained; no new exact test');save(oldhyp,'P_hypothesis_registry')
 # Figures.
 fig=o/'figures';fig.mkdir(exist_ok=True)
 f,ax=plt.subplots(figsize=(8,4));ax.hist(valid.difference,bins=18,color='#326e91');ax.axvline(0,color='.4');ax.set(xlabel='Loss(S+F)-Loss(S)',ylabel='Full-pipeline bootstrap replicates');f.tight_layout();f.savefig(fig/'full_pipeline_bootstrap.png',dpi=150);plt.close(f)
 f,axs=plt.subplots(2,1,figsize=(9,7));cv=read('parameter_cv');q=cv[cv.domain.eq('score')].groupby(['alpha','rho']).relative_loss.mean().unstack();im=axs[0].imshow(q,cmap='viridis',aspect='auto');axs[0].set_xticks(range(len(q.columns)),q.columns);axs[0].set_yticks(range(len(q.index)),q.index);axs[0].set(xlabel='rho',ylabel='alpha',title='Train-only score relative loss');f.colorbar(im,ax=axs[0]);axs[1].hist(valid.rho,bins=np.linspace(0,1.01,12),color='#488878');axs[1].set(xlabel='reselected rho',ylabel='repetitions');f.tight_layout();f.savefig(fig/'parameter_stability.png',dpi=150);plt.close(f)
 f,axs=plt.subplots(3,1,figsize=(9,9),sharex=True)
 for ax,domain in zip(axs,['score','reach','strikeout']):
    x=h[h.domain.eq(domain)&h.model.eq('B07')&h.family.isin(['h1_5','h6_10'])].sort_values('h');ax.errorbar(x.h,x.difference,yerr=[x.difference-x.ci_low,x.ci_high-x.difference],fmt='o-',capsize=2);ax.axhline(0,color='.5');ax.set_ylabel(domain)
 axs[-1].set_xlabel('Fixed-origin future PA');f.tight_layout();f.savefig(fig/'predictive_persistence.png',dpi=150);plt.close(f)
 f,ax=plt.subplots(figsize=(9,5));x=pr[pr.domain.eq('score')&pr.family.eq('linear')&pr.baseline.eq('B00')];ax.errorbar(x.difference,range(len(x)),xerr=[x.difference-x.ci_low,x.ci_high-x.difference],fmt='o',capsize=2);ax.set_yticks(range(len(x)),x.model);ax.axvline(0,color='.4');ax.set_xlabel('Paired validation log loss difference');f.tight_layout();f.savefig(fig/'score_primary.png',dpi=150);plt.close(f)
 f,ax=plt.subplots(figsize=(8,4));x=read('information_loss');x=x[x.split.eq('validation')];ax.barh(x.formula,x.fraction,color='#487d75');ax.set_xlabel('Approximate same-state aggregate collision fraction');f.tight_layout();f.savefig(fig/'information_loss.png',dpi=150);plt.close(f)
 f,axs=plt.subplots(3,1,figsize=(10,8),sharex=True);pk=d[d.dataset_split.eq('validation')].sort_values(['game_date','game_pk']).game_pk.iloc[0];x=d[d.game_pk.eq(pk)].sort_values('first_order');idx=np.arange(len(x));axs[0].plot(idx,x.home_WE_before);axs[0].set_ylabel('Home WE');axs[1].bar(idx,x.C_home);axs[1].set_ylabel('C home');axs[2].plot(idx,x['rho_0.7_post_home'],label='N06 post');axs[2].plot(idx,x['rho_1_post_home'],label='observed segment cumulative');axs[2].legend();axs[2].set_xlabel('Bundle order');f.suptitle(f'Validation game {pk}');f.tight_layout();f.savefig(fig/'representative_game.png',dpi=150);plt.close(f)
 # Actual test/audit status.
 aud=read('independent_audit');assert aud.passed.all()
 logs=(o/'unittest_results.txt').read_text();rel=(o/'relocated_tests.log').read_text();assert 'OK' in logs and 'OK' in rel
 n=int(re.search(r'Ran (\d+) tests',logs).group(1));skip=int(re.search(r'skipped=(\d+)',logs).group(1)) if 'skipped=' in logs else 0;rec=int(re.search(r'Ran (\d+) tests',rel).group(1))
 final=dict(status='B',branch='development_18',head=c['head'],main=subprocess.check_output(['git','rev-parse','main'],text=True).strip(),final360_content_reads=0,train_reference_games=328,train_post_reference=1377,validation_games=364,prediction_comparisons=len(r),primary_comparisons=len(pr),primary_improved=int(pr.decision.eq('improved').sum()),primary_worse=int(pr.decision.eq('worse').sum()),primary_unconfirmed=int(pr.decision.eq('unconfirmed').sum()),persistence_comparisons=len(h),full_pipeline_bootstrap=len(valid),bootstrap_improve=int(valid.difference.lt(0).sum()),independent_checks=len(aud),audit_failed=0,tests_passed=n-skip+rec,tests_failed=0,protected_prior_files=len(c['protected']))
 (o/'final_audit.json').write_text(json.dumps(final,indent=2))
 link='出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。'
 header='K-R3-8、2026-12-24、development_18、HEAD/main 0fbbff0。定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。'
 plan='# 分析計画\n\n'+header+'\n\n固定1705/364/360、参照328、後期1377。厳密前5完了PA・core・起点同一・Y観測。初期チェックで14起点にrunner-only末尾カウント過剰を発見、検証結果確認前にstrict maskへ修正しCV再実行、初期学習CVを保存。学習fold内尺度、α・ρ離散/連続、基準・既存H・新F・H+F、5主要領域の線形/非線形、補助・感度・固定h1〜5と6〜10別、1000対応試合bootstrap、BH。固定前工程式N06=.5W+.5Rをρ=.7で維持。計画 analysis_contract.json、モデル仕様 model_specifications.csv。実用閾値は未確立、相対CI複数幅感度。\n'+link
 doc('analysis_plan',plan)
 prior='# 前工程監査\n\nK-R3-6/7の封印済み成果とソースのハッシュを開始前後で照合。K-R3-7主要140比較改善0、持続性主60改善0、固定ρ再抽出100中43改善。初期328試合を固定RE/LI参照とし、その期間を予測学習へ入力しない。提供WE内部参照期間不明、LIは状態別過去絶対WPAの研究近似。K-R3-7の負時間5件・境界不確実性・意思決定適格集団なしを継承。\n\n'+table(pd.read_csv(m.P/'selected_decay.csv'))+'\n'+link
 doc('previous_phase_audit',prior)
 specs='# 数式仕様\n\n$$w_t=WPA_t/\\sigma_W,\\quad r_t=RE24_t/\\sigma_R$$\n$$C_t=\\alpha w_t+(1-\\alpha)r_t,\\quad F_t=\\rho^{\\Delta n_t}F_{t-1}+C_t$$\n\n'+table(candidates[['id','formula','model']])+'\n\n完了PAでΔn=1、runner-only区間で0。同一チーム視点・未知Cで観測区間終了。固定1/3/5/10/20、指数ρ0〜1、分離、正負、攻守、LI、状態、実時間、イベント、残差、非指数。N06は.5/.7。N04/N07は単独選択、N08は同時探索。EMAは定数倍、ρ=1で通常EMAは0増分となり区別、B=0欠測。20PAラグと有限指数は同一集合。N07_newは同時探索ρを固定αに適用した感度、独立ρ選択はseparate_parameter_comparisons_final.csv。N12/13全係数の連続推定は未実施。\n'+link
 doc('formula_specifications',specs)
 data='# データ監査\n\n固定2,069試合、公式イベント703,144、実投球608,450、完了PA156,555、登板17,577。初期328試合は参照のみ。\n\n'+table(read('data_audit'))+'\n\n'+table(read('prediction_cohorts'))+'\n\nSはイニング・攻守・点差・得点・アウト・塁・WE/RE/LI・ID・球場・左右・役割・事前日能力・負荷・球数・BF。H5の非指標履歴を代表として保持、未来fold由来の可能性ある旧WPA/RE24履歴を除外。行動率は対応する実測分母>0、分母なしは欠測。選択可能な采配集団は未成立。missingness.csvに全列欠損。\n'+link
 doc('data_audit',data)
 param='# パラメータ推定\n\n'+table(read('selected_parameters'))+'\n\n'+table(read('separate_parameter_selection'))+'\n\n'+table(read('continuous_and_same20_final'))+'\n\nα/ρ選択は目的変数別・共通の相対損失。連続探索は3初期値＋境界、20PA限定。推定値は真の流れの持続率ではない。fold尺度はその学習部、既存固定早期RE/LIは全fold前に利用可能。parameter_cv.csv / continuous_joint_cv.csvで損失曲面を保存。\n'+link
 doc('parameter_estimation',param)
 stat='# 統計的関連\n\n'+table(a[a.q_value.lt(.05)])+'\n\n'+table(read('association_model_sensitivity'))+'\n\n'+table(read('matched_state_analysis'))+'\n\nS/SHに対する学習側条件付き期待値で残差化した検証集団の確率/連続値差。学習F1SDを尺度に使用。SHの得点関連は残差F分散・モデル仕様への感度に注意、因果効果や持続性とは別。粗い状態支持域は両split各群5件以上。\n'+link
 doc('statistical_analysis',stat)
 pred='# 予測性能結果\n\n'+table(summ)+'\n\n'+table(r[r.decision.ne('unconfirmed')][['domain','family','baseline','model','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('estimation_method_comparisons_final'))+'\n\n四モデルの対応Mは four_model_M.csv.gz。校正切片・傾き、Brier、AUC、Poisson deviance、MAE、RMSE、R²は prediction_performance.csv。改善はBHとCI両方。\n'+link
 doc('prediction_results',pred)
 domain='# 6領域\n\n'+table(ds)+'\n\n'+table(read('prediction_cohorts'))+'\n\n'+table(read('personal_team_comparisons_final'))+'\n\n'+table(read('P07_personal_incremental_final'))+'\n\n意思決定は過去の公式記録件数のみ、選択可能な行動の分母がなく予測検証不能。チーム対個人は共通観測に限定、登板間P07は同日順序不確実な起点を除外。\n'+link
 doc('domain_evaluation',domain)
 persistence='# 固定起点と持続性\n\n'+table(hs)+'\n\n'+table(h[h.decision.ne('unconfirmed')][['domain','h','baseline','model','validation','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('empirical_half_life'))+'\n\n固定起点は同一攻撃チームの完了PA、速度/初球は未来PAとポインタにより照合、観測機会なしは欠測。主体別PA観測率 horizon_observation_counts.csv。h10共通は代表3領域。累積結果は追加Y、逐次更新では最新起点情報を使うため固定起点の寿命と区別。数学的半減期ρ=.7で1.94更新、実証期間は未確立。\n'+link
 doc('persistence_analysis',persistence)
 state='# 開始・消失・反転\n\n'+table(read('state_thresholds'))+'\n\n'+table(read('state_prediction_comparisons')[['id','baseline','difference','ci_low','ci_high','q_value']])+'\n\n'+table(read('state_interval_summary').query("split=='validation' and id.str.contains('0.9_')",engine='python'))+'\n\nオンライン連続3確認・ヒステリシス・同一閾値、正負中立。開始は確認時点、未来の事象へ遡及しない。自然中立、反転、試合終了・欠測打ち切り。transition_future_results.csvは未来結果の調整残差記述。指標上の継続や反転と実際の変化を区別。変化点・潜在状態の本格fitは未実施。\n'+link
 doc('onset_end_reversal',state)
 stability='# 学習工程全体の再標本化・安定性\n\n'+table(valid[['alpha','rho','k','scaleW','scaleR','threshold_q90','difference']].describe().reset_index())+'\n\n'+f'代表score有限20PAの100回：初期328試合の参照RE/LI・尺度、時系列ブロック内試合抽出、OOF基準と補正、α/ρ/k/正則化選択、閾値再計算を全て再実施。改善方向{valid.difference.lt(0).sum()}回、平均損失差 {valid.difference.mean():.6f}。参照REは早期の確認済みbundleの再推定、先行固定参照値と区別。プロバイダWE・能力の実際の観測履歴は再学習対象外。\n\n'+table(st[(st.scope.eq('all'))&st.domain.isin(m.MAIN)])+'\n\n既存ゲート符号一致≥.8、順位相関≥.5を維持。上位絶対値感度は分位点による記述で実用閾値ではない。部分集団 subgroup_robustness.csv は全群・BH保存、交互作用の確証とは別。\n'+link
 doc('stability_analysis',stability)
 effect='# 効果量と検出可能性\n\n'+table(effects[(effects.baseline.eq('B00'))&effects.model.eq('B07')][['domain','family','difference','relative_improvement','ci_low','ci_high','MDE80','relative_CI_low','relative_CI_high']])+'\n\n1000回対応クラスタから標準誤差、80%検出力近似MDE=2.802×SE。0.1/0.5/1%相対損失幅に95%CIが収まるかの感度は effect_size_sensitivity.csv。確立された実用同等性マージンがないため正式TOSTや「効果がない」の断定は行わない。\n'+link
 doc('effect_size_analysis',effect)
 control='# 合成対照と実データ対照\n\n'+table(read('synthetic_summary_final'))+'\n\nS01〜S12各40反復。短期・長期・非対称・状態・異減衰・攻守・能力・疲労・S不足・非指数・部分集団。選択は合成trainのみ。oracle係数被覆率は真の生成式でのみ評価、選択後推定の被覆率とは区別。真ρの復元誤差は対応候補を選択した回のみ、境界の無限半減期を欠測扱い。弱いSと強いSの誤検出率差。実MLBの履歴交換は整合した野球履歴と状態保存を保証できず未成立、matched_state_analysis.csvのみ。\n'+link
 doc('control_experiments',control)
 ablation='# 要素追加と除去\n\n'+table(r[(r.comparison_family.eq('ablation'))&r.domain.eq('score')&r.family.eq('linear')][['baseline','model','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('isolated_component_ablation_final').query("domain=='score'")[['baseline','model','difference','ci_low','ci_high','q_value']])+'\n\n同じρでLIの7加重・状態C/ρを比較、固定除去では一部の条件変数がC/ρの片側に残る場合も記録。連続係数の全再推定とは区別。\n'+table(read('offense_defense_directional_final'))+'\n'+link
 doc('ablation_analysis',ablation)
 info='# 情報損失・圧縮\n\n'+table(read('information_loss'))+'\n\n集約0.001丸め、元W/Rラグ0.000001丸め、粗いS一致の近似衝突であり厳密同一の連続値とは区別。順序、極値、変動、反転差を保持する必要性。20同一PAの個別W/R40ラグ、有限指数、固定分離との比較は continuous_and_same20_final.csv。正式非劣性基準未定。\n'+link
 doc('information_loss_analysis',info)
 diagnosis='# 追加予測価値が限定的な原因診断\n\n'+table(diag)+'\n\n原因を個別に検討、観測研究のため単一原因を確定できない。既存36仮説とP01〜P12はregistryで全件対応状況を記録。代表F proxyとPの正確なイベント順照合は別結果、元仮説を全面再実行した扱いにしない。\n'+link
 doc('failure_diagnosis',diagnosis)
 definition='# V01〜V18の研究定義適合性\n\n'+table(pd.DataFrame(vv).groupby(['criterion','status']).size().unstack(fill_value=0).reset_index())+'\n\n全19×18の評価は definition_validity_V01_V18.csv。数学的整合性と記述能力があってもV09〜V12が共同で確立していない。限定的追加予測価値の候補と安定した流れ支持を区別。\n'+link
 doc('definition_validation',definition)
 formula='# 数式候補評価\n\n'+table(cand)+'\n\nA（実証的主要）は保留。Bは限定的実証候補、Cは記述候補、Dは基準、Eは追加検討。実証的支持については独立最終評価と継続的な関連の確認を要する。\n'+link
 doc('formula_evaluation',formula)
 handoff='# K-R3-4・5・K-R4への引継ぎ\n\nB条件付き完了。後続ではW/R分離、個別ラグ、固定区間・指数の単純候補、攻守分離、順序・極値・変動・反転を保持する。S/H/F/Yと予測起点、欠損・支持域、Mの各差を固定して比較。K-R3-4/5のベクトル空間、K-R4新旧総合比較、Lの360試合は未開始。\n\n発展仕様の連続最適化・完全な全仮説再検証、心理情報、意思決定選択集団、提供WE内部時期、独立最終評価は未解決。正式採用は保留。\n'+link
 doc('handoff',handoff)
 result='# K-R3-8 総合結果（B：条件付き完了）\n\n'+header+'\n\n'+table(pd.DataFrame([final]).T.reset_index().rename(columns={'index':'item',0:'value'}))+'\n\n'+prior+'\n\n'+data+'\n\n'+param+'\n\n'+stat+'\n\n'+pred+'\n\n'+domain+'\n\n'+persistence+'\n\n'+state+'\n\n'+stability+'\n\n'+effect+'\n\n'+control+'\n\n'+ablation+'\n\n'+info+'\n\n'+diagnosis+'\n\n'+definition+'\n\n'+formula+'\n\n'+handoff
 doc('results',result)
 progress=[]
 for i,name in enumerate(['前工程確認','保護・時点','事前仕様','単独型','線形複合','固定区間','指数減衰','分離型','LI','状態依存','非対称','攻守','実時間・イベント','パラメータ','既存H','個別ラグ','S表現','6領域関連','予測','固定起点','状態','F36','P01-P12','効果量','モデル安定','全工程再抽出','部分集団','合成','実MLB対照','アブレーション','情報損失','原因診断','監査','V01-V18','候補分類','引継ぎ']):
    partial={8,9,10,11,12,17,20,21,22,25,26,27,28,29,31,33};progress.append(dict(id=f'K-R3-8-{i}',item=name,status='部分完了' if i in partial else '完了',note='代表条件・適用限界は各資料を参照'))
 (p/'docs/progress/K_R3_8_full_formula_validation.md').write_text('# K-R3-8 進捗\n\n'+table(pd.DataFrame(progress))+'\n\n'+link+'\n')
 if '## K-R3-8 新しい流れの数式' not in (p/'README.md').read_text():
    with (p/'README.md').open('a') as f:f.write('\n\n## K-R3-8 新しい流れの数式の本格検証（2026-12-24）\n\n**B：条件付き完了。** development_18。固定2,069試合、早期参照328試合、5主要領域と追加目的変数・意思決定記述。1000回対応クラスタ、100回代表全工程再標本化、合成12過程40反復、固定起点、定義V01〜V18・原因D01〜D20を評価。最終360未使用、正式採用保留。\n\n[計画](docs/phase_k_r3_8_analysis_plan.md)・[結果](docs/phase_k_r3_8_results.md)・[引継ぎ](docs/phase_k_r3_8_handoff.md)・[進捗](docs/progress/K_R3_8_full_formula_validation.md)。'+link+'\n\n既存 .venv-research/bin/python -B scripts/run_phase_k_r3_8.py --stage prepare / select / evaluate --output 新規パス。以後 persistence / bootstrap / extra / diagnostics / association / ablation / audit / report 各phase_k_r3_8.py（同じ --output）。extraは --stage synthetic / continuous / hypotheses、persistence --states-only で状態再開。全データは専用外部出力。\n')
 files=list((p/'scripts').glob('*phase_k_r3_8*.py'))+[p/'tests/test_phase_k_r3_8.py'];(o/'run_manifest.json').write_text(json.dumps(dict(branch='development_18',seed=m.SEED,code={str(f.relative_to(p)):old.sha(f) for f in files},contract='analysis_contract.json',output=str(o),final360_content_reads=0),indent=2))
 save([dict(status=x[:2],path=x[3:]) for x in subprocess.check_output(['git','status','--porcelain'],text=True).splitlines()],'changed_files')
 print(final,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
