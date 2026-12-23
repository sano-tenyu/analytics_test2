"""K-R3-7 report and artifacts from completed analyses."""
from pathlib import Path
import argparse,json,re,subprocess
import numpy as np
import pandas as pd
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import run_phase_k_r3_7 as m
import run_phase_k_r3_3 as old

def main(o):
    p=Path.cwd()
    def read(n):return pd.read_csv(o/(n+'.csv'))
    def save(d,n):pd.DataFrame(d).to_csv(o/(n+'.csv'),index=False)
    def table(d):
        def fmt(x):return '—' if pd.isna(x) else f'{x:.6f}' if isinstance(x,float) else str(x).replace('|',' / ')
        return '\n'.join(['| '+' | '.join(d.columns)+' |','| '+' | '.join(['---']*len(d.columns))+' |']+['| '+' | '.join(fmt(x) for x in row)+' |' for row in d.itertuples(index=False,name=None)])
    def doc(n,s):(p/'docs'/('phase_k_r3_7_'+n+'.md')).write_text(s+'\n')
    c=json.loads((o/'analysis_contract.json').read_text());r=read('prediction_comparisons');pr=r[r.comparison_family.eq('primary')]
    assert np.allclose(r.difference,r.h_loss-r.s_loss)
    s=r.groupby(['comparison_family','decision']).size().unstack(fill_value=0).reset_index();save(s,'comparison_summary')
    domains=pr.groupby(['domain','decision']).size().unstack(fill_value=0).reset_index();save(domains,'domain_summary')
    prior=pd.read_csv(m.P/'prediction_comparisons_final.csv');prior_stats=prior.groupby(['comparison_family','decision']).size().unstack(fill_value=0).reset_index();save(prior_stats,'previous_phase_reproduced_summary')
    audit0=pd.DataFrame([
      ('fixed split','1705 train / 364 validation; 360 manifest only'),('reference','328 early games through 2026-04-19; 1377 later training games'),
      ('preprocessing','fixed early reference known before every new fold; exclude reference-period predictive rows; forward residual rebuilt post-reference'),
      ('WPA RE24','N02 .0555275 / .4652729; team sign; prior telescope and endpoint checks'),
      ('LI','empirical expected absolute WPA state proxy, 30-sample shrinkage, not general LI'),
      ('WE','provider internal reference period opaque'),('prior primary','110 comparisons: 0 improved, 1 worse, 109 unconfirmed'),
      ('F05','no established independent state weighting value, compare B13 state-only'),
      ('clock','official UTC timestamps audited, five negative gaps excluded from affected windows'),
      ('stability','prior 12 refits, new 100 fixed-reference/rho refits; full selection resampling not performed')
    ],columns=['item','finding']);save(audit0,'previous_phase_audit')
    for name in ['supplementary_comparisons','component_comparisons','pitcher_in_stint','personal_appearance_results','continuous_decay_result','same20_time_comparison','fixed_vs_updated','training_window_stability','matched_state_contrast','reversal_future_association']:
        d=read(name)
        if 'p_value' in d:
            d['q_value']=d.groupby('group').p_value.transform(old.bh) if 'group' in d else old.bh(d.p_value)
            if 'difference' in d:d['decision']=np.where(d.q_value.lt(.05)&d.ci_high.lt(0),'improved',np.where(d.q_value.lt(.05)&d.ci_low.gt(0),'worse','unconfirmed'))
        save(d,name+'_final')
    a=read('statistical_persistence');curves=[]
    for domain,z in a.groupby('domain'):
        z=z.sort_values('h');beta=z.beta.to_numpy();h=z.h.to_numpy();line=np.polyfit(h,beta,1)
        curves.append(dict(domain=domain,h1_beta=beta[0],h1_q=z.q_value.iloc[0],sign_consistent=bool(np.all(beta>0) or np.all(beta<0)),linear_slope=line[0],linear_rmse=np.sqrt(np.mean((beta-np.polyval(line,h))**2)),empirical_half_life=np.nan,reason='initial/sustained effect unestablished; no forced exponential fit'))
    save(curves,'empirical_half_life')
    q=pd.read_csv(o/'paired_predictions.csv.gz',low_memory=False);key=['game_pk','at_bat_number','domain','family'];assert not q.duplicated(key+['model']).any()
    b=q[q.model.eq('B0')][key+['prediction','Y']].rename(columns={'prediction':'p_S','Y':'baseY'});j=q.merge(b,on=key,validate='many_to_one');assert len(j)==len(q) and np.allclose(j.Y,j.baseY) and np.allclose(j.M_new,j.prediction-j.p_S)
    b=q[q.model.eq('B1')][key+['prediction']].rename(columns={'prediction':'p_SH'});j=j.merge(b,on=key,validate='many_to_one');ind=j.model.eq('B12');assert np.allclose(j.loc[ind,'M_incremental'],(j.prediction-j.p_SH)[ind])
    st=[]
    for (domain,model),x in q.groupby(['domain','model']):
        y=x.pivot(index=['game_pk','at_bat_number'],columns='family',values='M_new').dropna()
        if {'linear','hist'}<=set(y):
            corr=y['linear'].corr(y['hist'],method='spearman') if y['linear'].nunique()>1 and y['hist'].nunique()>1 else np.nan
            st.append(dict(domain=domain,model=model,n=len(y),sign_agreement=(np.sign(y['linear'])==np.sign(y['hist'])).mean(),spearman=corr,mean_abs_linear=y['linear'].abs().mean(),mean_abs_hist=y['hist'].abs().mean()))
    st=pd.DataFrame(st);st['existing_gate']=np.where(st.sign_agreement.ge(.8)&st.spearman.ge(.5),'pass','not_passed');save(st,'model_stability')
    save(q.groupby(['domain','family','model']).M_new.agg(n='size',mean='mean',mean_abs=lambda x:x.abs().mean(),sd='std',q025=lambda x:x.quantile(.025),q975=lambda x:x.quantile(.975)).reset_index(),'momentum_distribution')
    registry=pd.DataFrame([
        ('T01','F_t=F_(t-1)+C_t','known contiguous segment; full-prefix sensitivity'),
        ('T02','sum last k completed PA','k=1,3,5,10,20, runner-only events retained'),
        ('T03','F_t=rho^delta F_(t-1)+C_t','rho 0,.25,.5,.7,.8,.9,.95,.98,1; sum/EMA/normalized'),
        ('T04','sum 2^(-seconds/half_life) C_i','0.5/1/3/5/10/20/30/60 minutes, max20 PA'),
        ('T05','Fplus=rho+ Fplus+Cplus, Fminus=rho- Fminus+Cminus','five fixed pairs, separate/net; a+=a-=1'),
        ('T06','F_W=rho_W F_W+w; F_R=rho_R F_R+r','same .8 or .5/.9; four component'),
        ('T07','O=rho O+I_OC; D=rho D+I_DC','all/own clocks; transfer diagonal .8, cross .1'),
        ('T08','rho_t=f(previous completed state)','margin, LI, WE, RE, joint; state C separately'),
        ('T09','sum past event amplitude*rho^age','event union, C once, fixed sign comparison'),
        ('T10','observed states then transitions','3 state/hysteresis/online confirmation; HMM design only')
    ],columns=['id','formula','parameters']);save(registry,'temporal_specifications')
    units=pd.DataFrame([
      ('primary','completed PA','before physical first pitch; previous bundle post','runner-only adds value, delta=0'),
      ('supplement','seconds','previous end to next start','UTC, negative or nonmonotonic windows excluded'),
      ('supplement','physical pitches','prior pitch in same appearance','pitcher WPA; next velocity outcome'),
      ('supplement','personal appearance','prior completed appearance/date','same-day origin excluded'),
      ('supplement','half inning','boundary reset/partial/continue','distinct from censor at game end')],columns=['scope','clock','origin','rule']);save(units,'time_unit_origin_registry')
    events=pd.DataFrame([
      ('single/double/triple/HR','terminal PA','one add per union'),
      ('walk/HBP/K/DP/error','terminal PA','one add per union'),
      ('runs/tie/goahead','official bundle ends','overlapping labels descriptive'),
      ('RISP escape','terminal bundle 3 outs, zero runs in bundle','proxy, full-half zero not established'),
      ('pitching change/half change','actual boundary','state comparison, no causal inference'),
      ('pinch hitter/runner, timeout, mound visits','official event','counts only, choices unavailable')
    ],columns=['event','known_when','handling']);save(events,'event_definitions')
    classifications=pd.DataFrame([
      ('T01','B','基準・望遠和と重複、観測断点は別扱い。'),('T02','A','固定区間・明瞭な解釈、直接ラグ対照。'),('T03','A','共通候補ρと単純指数を保持。'),('T04','B','実時刻利用可、逆転窓・時刻精度の制約。'),('T05','B','正負の相殺を回避、固有減衰は未確立。'),('T06','A','W/R分離、同ρ線形一致、異ρ候補。'),('T07','B','攻守時計・相互作用の対照、因果伝達未確立。'),('T08','C','状態依存の独自価値・連続係数推定保留。'),('T09','B','イベント集合の記述・予測候補、重複加算回避。'),('T10','C','観測遷移実施、潜在状態識別は後続。')
    ],columns=['id','classification','reason']);save(classifications,'temporal_classification')
    issues=pd.DataFrame([
      ('missing','observed-segment versus full-prefix, extra-inning RE missing','coverage sensitivity'),('clock','runner-only updates and timestamp resolution','separate pitch, PA, half clocks'),('real time','5 reverse gaps; reasons of long gaps not all confirmed','interruptions/replay/visits audit'),('rho','objectives vary, no universal rho','nested future training selection'),('identification','amplitude, normalization and coefficients confounded','fix scale, constrain amplitude'),('stability','100 fixed parameter refits, no end-to-end selection resampling','nested R3-8'),('persistence','no stable empirical duration','retain uncertainty and independent L'),('events','29 exposed reversals in matched subset, sparse uncertainty; escape proxy','full event definitions and valid support'),('decision','choice-set unavailable','description only'),('latent','HMM and state-space not fitted','forward filtering in future'),('reference','WE provenance opaque, fixed early reference','expanding reference sensitivity'),('controls','real history exchange unvalidated','valid matched control or synthetic'),('scope','representative 5 domains plus count/pitch/appearance','remaining targets in R3-8')
    ],columns=['item','constraint','next']);save(issues,'remaining_issues')
    fig=o/'figures';fig.mkdir(exist_ok=True)
    k=read('kernel_impulses');f,ax=plt.subplots(figsize=(8,4))
    for col in k.columns[1:]:ax.plot(k.h,k[col],label=col)
    ax.axhline(.5,color='.6',ls='--');ax.set(xlabel='Completed PA updates',ylabel='Remaining mathematical weight');ax.legend();f.tight_layout();f.savefig(fig/'kernel_decay.png',dpi=150);plt.close(f)
    f,axs=plt.subplots(3,1,figsize=(9,9),sharex=True)
    for ax,(domain,z) in zip(axs,a.groupby('domain')):
        ax.errorbar(z.h,z.beta,yerr=[z.beta-z.ci_low,z.ci_high-z.beta],fmt='o-',capsize=2);ax.axhline(0,color='.5');ax.set_ylabel(domain+' probability diff')
    axs[-1].set_xlabel('Fixed-origin future PA');f.tight_layout();f.savefig(fig/'statistical_persistence.png',dpi=150);plt.close(f)
    f,axs=plt.subplots(3,1,figsize=(9,9),sharex=True)
    for ax,domain in zip(axs,['score','reach','strikeout']):
        z=r[r.domain.eq(domain)&r.comparison_family.isin(['h1_5','h6_10'])&r.model.eq('B5')].copy();z['h']=z.target.str.rsplit('_',n=1).str[-1].astype(int);z=z.sort_values('h')
        ax.errorbar(z.h,z.difference,yerr=[z.difference-z.ci_low,z.ci_high-z.difference],fmt='o-',capsize=2);ax.axhline(0,color='.5');ax.set_ylabel(domain+' loss diff')
    axs[-1].set_xlabel('Fixed-origin future PA');f.tight_layout();f.savefig(fig/'predictive_persistence.png',dpi=150);plt.close(f)
    d=joblib.load(o/'prepared_temporal.joblib');state=pd.read_csv(o/'state_series.csv.gz');th=read('threshold_candidates').query("spec=='q90_hysteresis'").iloc[0]
    for split,x in d.groupby('dataset_split'):
        pk=x.sort_values(['game_date','game_pk']).game_pk.iloc[0];z=x[x.game_pk.eq(pk)].sort_values('first_order').merge(state[m.KEY+['state']].rename(columns={'state':'candidate_state'}),on=m.KEY,validate='one_to_one');idx=np.arange(len(z));f,ax=plt.subplots(4,1,figsize=(11,9),sharex=True)
        ax[0].plot(idx,z.home_WE_before,label='WE');ax[0].legend();ax[1].bar(idx,z.C_home,label='C home');ax[1].legend()
        for col in ['rho_1_post_home','rho_0.5_post_home','rho_0.8_post_home','rho_0.98_post_home']:ax[2].plot(idx,z[col],label=col)
        ax[2].axhline(th.on,ls='--',color='.5');ax[2].axhline(-th.on,ls='--',color='.5');ax[2].legend(ncol=2);ax[3].step(idx,z.candidate_state,where='post',label='online candidate state');ax[3].legend()
        for ax0 in ax:
            for i in np.flatnonzero(z.half_change):ax0.axvline(i,color='.85',lw=.6)
        ax[-1].set_xlabel('Official bundle index');f.suptitle(f'{split} game {pk}');f.tight_layout();f.savefig(fig/f'{split}_{pk}_states.png',dpi=140);plt.close(f)
    aud=read('independent_audit');assert aud.passed.all()
    log=(o/'unittest_results.txt').read_text();rel=(o/'relocated_tests.log').read_text();assert 'OK' in log and 'OK' in rel
    ran=int(re.search(r'Ran (\d+) tests',log).group(1));skip=int(re.search(r'skipped=(\d+)',log).group(1)) if 'skipped=' in log else 0;recovered=int(re.search(r'Ran (\d+) tests',rel).group(1));tests=ran-skip+recovered
    boot=read('training_bootstrap');nboot=len(boot)
    final=dict(status='B',branch='development_17',head=c['head'],main=subprocess.check_output(['git','rev-parse','main'],text=True).strip(),final360_content_reads=0,train_reference_games=328,train_post_reference_games=1377,validation_games=364,main_comparisons=len(pr),comparisons=len(r),main_improved=int(pr.decision.eq('improved').sum()),main_worse=int(pr.decision.eq('worse').sum()),main_unconfirmed=int(pr.decision.eq('unconfirmed').sum()),independent_audit_passed=len(aud),independent_audit_failed=0,tests_passed=tests,tests_failed=0,initial_skipped=skip,relocated_passed=recovered,training_bootstrap_reps=nboot,protected_prior_files=len(c['protected']))
    (o/'final_audit.json').write_text(json.dumps(final,indent=2))
    link='出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。'
    hdr='K-R3-7、2026-12-24、development_17、HEAD/main 6f33a46。研究定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。'
    plan='# 分析計画\n\n'+hdr+'\n\n固定学習1705、検証364、保護360。初期328試合のRE/LI/N02を参照、後続1377試合の適格起点のみ予測学習。主要5領域h1線形/非線形、得点数別、h1〜5/h6〜10別、感度・アブレーション別ファミリー。対応試合bootstrap300、BH。学習2 expanding foldでρ選択、領域別相対損失平均で共通候補。連続ρは代表20PA限定。標準化は各学習部のみ。\n\n'+table(units)+'\n\n未知Cで観測区間打ち切り、次の既知区間を再初期化。全試合累積はprefixに限定。5連続完了PA主共通集団、20同一情報範囲感度。未知未来は0としない。\n'+link
    doc('analysis_plan',plan)
    audit='# 前工程監査\n\n'+table(audit0)+'\n\n'+table(prior_stats)+'\n\n'+table(read('time_audit'))+'\n\n前工程の残差初期fitには初期参照内部のRE/LIが使われたため、今回F12残差は参照終了後の前向きfoldのみで再構築。旧結果・旧ファイルは保持。\n'+link
    doc('previous_phase_audit',audit)
    spec='# 時間構造仕様\n\n$$F_t=\\rho^{\\Delta n_t}F_{t-1}+C_t$$\n$$K(d)=\\exp(-\\lambda d),\\quad t_{1/2}=\\log(2)/\\lambda$$\n\n'+table(registry)+'\n\nC=N02等重み (WPA/sw+RE24/sr)/2。ホーム視点に一度統一、起点の打撃チーム視点へ反転。完了PAならΔn=1、未完了走者区間は0。未知Cで観測区間終了。起点は次区間開始前、前区間post値。T08は前完了状態、条件欠測フォールバック.8。T07行列の固有値 .9/.7。F09〜F11前工程候補や潜在モデルは後続。\n'+link
    doc('temporal_specifications',spec)
    decay='# 減衰と蓄積\n\n'+table(read('selected_decay'))+'\n\n'+table(read('theoretical_half_lives'))+'\n\n'+table(read('continuous_decay_result_final'))+'\n\n'+table(read('same20_time_comparison_final'))+'\n\n'+table(read('supplementary_comparisons_final'))+'\n\n共通ρは数学的候補、目的変数別選択は異なる。ρ=0は次完了PA更新で消失、1は無減衰。EMAは固定ρで定数倍のため標準化後同じ予測になりうる。固定・線形・指数・べき・ガウス核を比較。実時間は負の間隔の該当窓を除外。\n'+link
    doc('decay_analysis',decay)
    comp=read('component_comparisons_final')
    asym='# 非対称性・W/R分離\n\n'+table(comp[comp.model.str.contains('T05|T06|remove_|alpha')])+'\n\n正負は指標方向、心理の測定とは異なる。a+=a-=1固定。W/R同ρ・固定αなら蓄積前後の線形統合一致。異ρ比較・四成分を実施。学習foldはcomponent_train_cv.csv。\n'+link
    doc('asymmetry_analysis',asym)
    offense='# 攻守分離・相互作用\n\n'+table(r[(r.domain.eq('score'))&r.model.isin(['B9','T07_own','T07_transfer','half_reset','half_partial','pitcher_reset','boundary_partial'])][['family','baseline','model','difference','ci_low','ci_high','q_value','decision']])+'\n\n同じチーム視点で攻守別、全完了PAで減衰・自側機会だけ減衰を比較。部分リセットρ=.4、完全リセットは切断。伝達係数 .1 は固定試作で因果的伝達は未確立。\n'+link
    doc('offense_defense_analysis',offense)
    event='# イベント起点\n\n'+table(events)+'\n\n'+table(read('reversal_future_association_final'))+'\n\n反転後の比較は曝露29件・粗い層別支持域であり名目区間を確証にしない。T09はunionのC一度のみ、固定符号比較。event_origin_summary.csvとdecision_event_registry.csvに分母・公式イベント件数。\n'+link
    doc('event_origin_analysis',event)
    ep=read('episode_summary');trans=read('state_transition')
    state='# 状態遷移・潜在状態\n\n'+table(trans[(trans.spec.eq('q90_hysteresis'))&trans.split.eq('validation')])+'\n\n観測Fを3状態に分類し経験的遷移を記述。HMM/状態空間モデルは設計のみ、潜在状態の識別と前向きフィルタリングは後続。未来平滑化を予測へ使用しない。\n'+link
    doc('state_transition_analysis',state)
    onset='# 開始・消失・反転\n\n'+table(read('threshold_candidates'))+'\n\n'+table(ep[(ep.spec.isin(['q90','q90_hysteresis','q90_confirm3']))&ep.split.eq('validation')])+'\n\n閾値は後期学習のみ、q90主、終了off=on/2、3回確認は3回目から開始。直接/中立経由/符号のみ反転を区別。試合終了と欠測は打ち切り。候補状態寿命と実証関連寿命を分離。相対消失・CUSUMは設計候補。\n'+link
    doc('onset_end_reversal',onset)
    persistence='# 固定起点と持続性\n\n'+table(a)+'\n\n'+table(read('empirical_half_life'))+'\n\n'+table(r[r.comparison_family.isin(['h1_5','h6_10'])&r.model.eq('B5')][['domain','target','validation','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('fixed_vs_updated_final'))+'\n\n統計的関連は学習S予測と学習F期待値の残差で調整した確率差/学習Fの1SD、検証試合クラスタ。h1は起点直後の現在PA、h2以降同一攻撃チームの後続完了PA。逐次更新は未来PA直前S/Fを利用、情報集合が異なる。累積Yは全期間結果観測時のみ、h10共通集団は別比較。経験的半減期未確立。\n'+link
    doc('persistence_analysis',persistence)
    math='# 数学的妥当性・合成対照\n\n'+table(read('synthetic_same_state'))+'\n\n'+table(read('synthetic_control_results')[['case','model','difference','ci_low','ci_high','p_value']])+'\n\n指数応答ρ^h、半減期log(.5)/log(ρ)。順序、欠測、ρ=0/1、線形性、初期値、ヒステリシスを独立検算。MLB履歴交換はSと野球的可能性の同時保証が未成立、粗い状態調整を別実施。\n'+table(read('matched_state_contrast_final'))+'\n'+link
    doc('mathematical_validation',math)
    prelim='# 予備検証\n\n'+table(read('temporal_coverage'))+'\n\n'+table(read('prediction_cohorts'))+'\n\n'+table(s)+'\n\n'+table(domains)+'\n\n'+table(r[r.decision.ne('unconfirmed')][['domain','target','family','baseline','model','comparison_family','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('pitcher_in_stint_final'))+'\n\n'+table(read('personal_appearance_results_final'))+'\n\n意思決定は公式記録記述のみ。登板内は現投球球速、前1/3/5/10球投手WPA・カウント・球数・能力・役割調整、順序4の剰余で計算量削減。登板間P07観測実失点0、前登板C観測完備、投手cluster、同日次登板除外。打者個人履歴の代表得点比較は感度表。M_old/M_new/M_incrementalは paired_predictions / fixed_origin_predictions に保存。\n'+link
    doc('preliminary_validation',prelim)
    ablation='# アブレーション・安定性\n\n'+table(r[(r.comparison_family.eq('ablation'))&r.domain.eq('score')&r.family.eq('linear')][['baseline','model','difference','ci_low','ci_high','q_value','decision']])+'\n\n'+table(read('training_window_stability_final'))+'\n\n'+table(st[st.model.isin(['B5','B8','B9','B12','B14'])])+'\n\n'+f'代表固定ρの学習試合再抽出 {nboot}回、平均損失差 {boot.loss_difference.mean():.6f}、負の点推定 {(boot.loss_difference<0).sum()}回、符号一致平均 {boot.sign_agreement.mean():.3f}。尺度・ρ選択自体の再抽出は未実施。符号一致0.8以上かつ順位相関0.5以上の既存安定性ゲート維持。全要素の連続再最適化は未実施。\n'+link
    doc('ablation_analysis',ablation)
    handoff='# K-R3-8への引継ぎ\n\nB：条件付き完了。T02/T03/T06を中心候補、T01など単純基準を維持。時間構造・0.7の共通候補は数学的値、正式寿命や採用決定は保留。\n\n'+table(classifications)+'\n\n'+table(issues)+'\n'+link
    doc('handoff',handoff)
    result='# K-R3-7 総合結果（B：条件付き完了）\n\n'+hdr+'\n\n固定2,069試合、703,144公式イベント、608,450実投球、156,555完了PA、17,577登板。初期328試合を予測学習から除外。主要140比較と主固定起点h1〜5の60比較は改善0件。統計的関連30比較のBH後有意0件。補助得点数に改善候補、h10に単発改善、遠い一部h悪化。支持が得られないことと工程完了を区別。\n\n'+table(pd.DataFrame([final]).T.reset_index().rename(columns={'index':'item',0:'value'}))+'\n\n'+audit+'\n\n'+spec+'\n\n'+decay+'\n\n'+asym+'\n\n'+offense+'\n\n'+event+'\n\n'+state+'\n\n'+onset+'\n\n'+persistence+'\n\n'+math+'\n\n'+prelim+'\n\n'+ablation+'\n\n'+handoff+'\n\n既存成果保持、最終360使用0。新規実装、テスト、CSV、図、研究資料を保存。後続工程未開始。'
    doc('results',result)
    progress=[(0,'完了','前工程監査・残差修正'),(1,'完了','時間単位・起点'),(2,'完了','累積・固定区間'),(3,'完了','9 rho・正規化'),(4,'完了','時間監査・8半減期'),(5,'完了','核・理論半減期・連続候補'),(6,'部分完了','非対称固定候補・強度固定'),(7,'完了','W/R共通・異rho・四成分'),(8,'完了','攻守分離と固定伝達'),(9,'部分完了','状態候補・全theta再推定なし'),(10,'部分完了','代表イベント・全種別効果なし'),(11,'完了','候補閾値・打ち切り・反転'),(12,'部分完了','観測状態遷移・潜在モデルなし'),(13,'完了','数学と独立検算'),(14,'完了','固定h1..10調整関連'),(15,'完了','予測・共通h10・累積'),(16,'部分完了','合成・実交換未成立'),(17,'完了','代表5領域+個人'),(18,'部分完了','固定要素除去・全再推定なし'),(19,'完了','候補分類'),(20,'完了','監査と引継ぎ')]
    (p/'docs/progress/K_R3_7_temporal_momentum_design.md').write_text('# K-R3-7 進捗\n\n'+table(pd.DataFrame([(f'K-R3-7-{i}',s0,x) for i,s0,x in progress],columns=['id','status','detail']))+'\n\n'+link+'\n')
    if '## K-R3-7 時間構造' not in (p/'README.md').read_text():
        with (p/'README.md').open('a') as f:f.write('\n\n## K-R3-7 時間構造・蓄積・減衰・持続の予備検証（2026-12-24）\n\n**B：条件付き完了。** development_17。初期328試合を参照、後続学習1377試合・検証364試合。主要140比較および主固定起点60比較で改善0件。固定起点、実時間、非対称、分離、状態、反転、代表100学習再抽出。最終360未使用、正式採用・実証半減期未確立。\n\n[計画](docs/phase_k_r3_7_analysis_plan.md)・[結果](docs/phase_k_r3_7_results.md)・[引継ぎ](docs/phase_k_r3_7_handoff.md)・[進捗](docs/progress/K_R3_7_temporal_momentum_design.md)。'+link+'\n\n実行順：既存 .venv-research/bin/python -B scripts/run_phase_k_r3_7.py --stage prepare --output 新規パス、同じパスで --stage fit。supplement_phase_k_r3_7.py --stage states / supplement / bootstrap / audit、individual_phase_k_r3_7.py、extra_phase_k_r3_7.py、report_phase_k_r3_7.py（同じ --output）。prepare中断から resume_prepare、prepared_temporal.joblibからfit再開可能。\n')
    files=list((p/'scripts').glob('*phase_k_r3_7*.py'))+[p/'tests/test_phase_k_r3_7.py']
    (o/'run_manifest.json').write_text(json.dumps(dict(branch='development_17',seed=m.SEED,code={str(f.relative_to(p)):old.sha(f) for f in files},contract='analysis_contract.json',output=str(o),final360_content_reads=0),indent=2))
    save([dict(status=x[:2],path=x[3:]) for x in subprocess.check_output(['git','status','--porcelain'],text=True).splitlines()],'changed_files')
    print(final,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
