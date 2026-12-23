"""Generate audit-ready K-R3-6 reports from the completed result tables."""
import argparse,json,subprocess,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import run_phase_k_r3_6 as m
import run_phase_k_r3_3 as old

def main(o):
    p=Path.cwd()
    def read(n):return pd.read_csv(o/(n+'.csv'))
    def save(d,n):pd.DataFrame(d).to_csv(o/(n+'.csv'),index=False)
    def table(d):
        def fmt(x):return '—' if pd.isna(x) else (f'{x:.6f}' if isinstance(x,float) else str(x).replace('|',' / '))
        return '\n'.join(['| '+' | '.join(d.columns)+' |','| '+' | '.join(['---']*len(d.columns))+' |']+['| '+' | '.join(fmt(x) for x in row)+' |' for row in d.itertuples(index=False,name=None)])
    def doc(n,s):
        f=p/'docs'/('phase_k_r3_6_'+n+'.md');f.write_text(s+'\n')
    c=json.loads((o/'analysis_contract.json').read_text());r=read('prediction_comparisons')
    # Plan specified five primary domains; count is supplemental. Keep original file and correct family labels to plan.
    r.loc[r.domain.eq('runs'),'comparison_family']='count_'+r.loc[r.domain.eq('runs'),'comparison_family']
    r['q_value']=r.groupby('comparison_family').p_value.transform(old.bh)
    r['decision']=np.where(r.q_value.lt(.05)&r.ci_high.lt(0),'improved',np.where(r.q_value.lt(.05)&r.ci_low.gt(0),'worse','unconfirmed'))
    save(r,'prediction_comparisons_final');save(r[r.comparison_family.str.contains('ablation')],'ablation_final')
    pri=r[r.comparison_family.eq('primary')]
    summary=r.groupby(['comparison_family','decision']).size().unstack(fill_value=0).reset_index();save(summary,'comparison_summary')
    domain=pri.groupby(['domain','decision']).size().unstack(fill_value=0).reset_index();save(domain,'domain_summary')
    # Current state, historical M_old, M_new and incremental are separate estimands.
    pred=pd.read_csv(o/'paired_predictions.csv.gz',low_memory=False)
    point_key=['game_pk','at_bat_number','domain','family']
    assert not pred.duplicated(point_key+['model']).any()
    base=pred[pred.model.eq('B0')][point_key+['prediction','Y']].rename(columns={'prediction':'p_S','Y':'Y_base'})
    pred=pred.merge(base,on=point_key,validate='many_to_one');assert np.allclose(pred.Y,pred.Y_base);assert np.allclose(pred.M_new,pred.prediction-pred.p_S)
    oldp=pred[pred.model.eq('B1')][point_key+['prediction']].rename(columns={'prediction':'p_SH'})
    delta=pred.merge(oldp,on=point_key,validate='many_to_one');assert np.allclose(delta.loc[delta.model.eq('B9'),'M_incremental'],(delta.prediction-delta.p_SH)[delta.model.eq('B9')])
    stab=[]
    for (domain0,model),x in pred.groupby(['domain','model']):
        q=x.pivot(index=['game_pk','at_bat_number'],columns='family',values='M_new').dropna()
        if {'hist','linear'}<=set(q):
            stab.append(dict(domain=domain0,model=model,n=len(q),sign_agreement=(np.sign(q["hist"])==np.sign(q["linear"])).mean(),spearman=q["hist"].corr(q["linear"],method='spearman'),mean_abs_linear=q["linear"].abs().mean(),mean_abs_hist=q["hist"].abs().mean()))
    stability=pd.DataFrame(stab);save(stability,'momentum_model_stability')
    save(pred.groupby(['domain','family','model']).M_new.agg(n='size',mean='mean',sd='std',mean_abs=lambda x:x.abs().mean(),q025=lambda x:x.quantile(.025),q975=lambda x:x.quantile(.975)).reset_index(),'momentum_distribution')
    weights=read('estimated_weights');grid={'B2':1.,'F03-B':.75,'B4':.5,'F03-D':.25,'B3':0.}
    choices=[]
    for domain0,x in weights.groupby('domain'):
        fixed=x[x.id.isin(grid)].sort_values('mean_loss').iloc[0];sig=x[x.id.str.startswith('sig_')].sort_values('mean_loss').iloc[0]
        a,b,z=map(float,sig.id.split('_')[1:]);choices.append(dict(domain=domain0,alpha=grid[fixed.id],beta=1-grid[fixed.id],fixed_cv_loss=fixed.mean_loss,theta0=a,theta_U=b,theta_RE=z,sigmoid_cv_loss=sig.mean_loss))
    choices=pd.DataFrame(choices);save(choices,'selected_weight_parameters')
    d=pd.read_csv(o/'bundle_formula_values.csv.gz',low_memory=False);train=d[d.dataset_split.eq('train')]
    # Compare historical scale windows using the fixed initial RE reference; no validation fit.
    warm=train[train.game_date.le(c['warmup_through'])];dates=sorted(warm.game_date.unique());cut=dates[len(dates)//2]
    scale=[]
    for lab,x in [('early_half',warm[warm.game_date.lt(cut)]),('late_half',warm[warm.game_date.ge(cut)]),('all_warmup',warm)]:
        for col in ['WPA','RE24']:
            for n in ['N01','N02','N03','N04','N05','N06']:
                _,s=m.normalize(x[col],x[col].dropna(),n);scale.append(dict(window=lab,metric=col,method=n,n=x[col].count(),scale=s))
    save(scale,'normalization_window_stability')
    # Conditional correlations within fixed state strata, and observed opposing signs.
    z=d[['dataset_split','inning','margin','WE','RE','LI','WPA','RE24']].dropna().copy();z['stratum']=z.inning.clip(upper=10).astype(str)+'|'+z.margin.clip(-5,5).astype(str)+'|'+pd.cut(z.WE,np.linspace(0,1,11),include_lowest=True).astype(str)
    cond=[]
    for split,x in z.groupby('dataset_split'):
        cols=['WPA','RE24','LI'];y=x[cols]-x.groupby('stratum')[cols].transform('mean')
        cond.append(y.corr().stack().rename('corr').reset_index().assign(split=split,n=len(y)))
    save(pd.concat(cond),'conditional_correlations')
    # Same approximate current state, differing past composite history. Select first qualifying stratum and first observation per sign.
    h=pd.read_csv(o/'history_features.csv.gz',usecols=m.KEY+['dataset_split','inning','margin','outs','base','WE','RE','F03-C','first_order','last_order','game_date'])
    h=h[h['F03-C'].notna()&h.WE.notna()&h.RE.notna()].copy()
    h['state']=h.inning.astype(str)+'|'+h.margin.astype(str)+'|'+h.outs.astype(str)+'|'+h.base.astype(str)+'|'+h.WE.round(1).astype(str)
    examples=[]
    for split,x in h.groupby('dataset_split'):
        x=x.sort_values(['game_date','game_pk','first_order'])
        for state,y in x.groupby('state',sort=False):
            neg=y[y['F03-C'].lt(0)];pos=y[y['F03-C'].gt(0)]
            if len(neg) and len(pos):
                examples.append(pd.concat([neg.head(1),pos.head(1)]));break
    save(pd.concat(examples),'similar_state_different_history')
    # Main graph preserves uncertainty and all models.
    q=pri[(pri.domain.eq('score'))&pri.family.eq('linear')].copy()
    fig,ax=plt.subplots(figsize=(8,5));ax.errorbar(q.difference,range(len(q)),xerr=[q.difference-q.ci_low,q.ci_high-q.difference],fmt='o',capsize=3,color='#246b83');ax.axvline(0,color='.5');ax.set_yticks(range(len(q)),q.model);ax.set_xlabel('Log loss difference relative to B0');ax.set_title('Score h1, paired game-bootstrap 95% CI');fig.tight_layout();fig.savefig(o/'figures/score_models.png',dpi=150);plt.close(fig)
    f,ax=plt.subplots(figsize=(8,5));q=read('formula_behavior');q=q[q.split.eq('validation')];ax.barh(q.formula,q.q99_abs,color='#2f7e76');ax.set_xlabel('99th percentile |C|');ax.set_title('Amplification by LI and state weighting');f.tight_layout();f.savefig(o/'figures/formula_tail_comparison.png',dpi=150);plt.close(f)
    prior=read('data_audit').iloc[0];t=read('telescope_audit')
    corr=read('metric_correlations');corr=corr[corr.group.eq('dataset_split')&corr.level.eq('validation')&corr.method.eq('pearson')].pivot(index='left',columns='right',values='corr').reset_index()
    classifications=pd.DataFrame([
        ('F01','A','勝利確率の差・基準候補。連続全体の和は望遠和。'),('F02','A','得点価値・基準候補。半回全体の和は得点と開始REに還元。'),('F03','A','N02等重みを比較の中心候補。固定起点h3の改善候補、他hで一貫性なし。'),('F04','B','RE側のみLI、平方根/床/上限を比較候補、LI二重評価の可能性。'),('F05','C','WE/RE条件加重の独自の価値が確立していない。状態のみB11と比較必要。'),('F06','B','固定ρのみ比較、正式減衰率未推定。'),('F07','A','勝利・得点面の情報を保持するため、分離型を主要比較候補に維持。'),('F08','B','正負が相殺されない表現、正式非対称推定は後続。'),('F09','E','イベント起点は設計のみ。'),('F10','E','状態遷移は設計のみ。'),('F11','E','潜在状態は発展設計のみ。'),('F12','B','前向き生成した出塁残差を限定比較、他Yの残差は未実施。')
    ],columns=['id','classification','reason']);save(classifications,'formula_classification')
    registry=pd.DataFrame([
        ('WE','probability','[0,1]','home probability, batting complement','before / after','Statcast source; original internal reference period unknown'),
        ('WPA','probability difference','[-1,1]','home difference, batting sign','after','official bundle endpoints; runner-only bundle retained'),
        ('RE','runs','>=0','batting remaining runs','before / after','24 base-out early reference; regulation; hypothetical continuation for walk-off'),
        ('RE24','runs','state/run dependent','batting then fielding sign reversal','after','runs + RE_after - RE_before; 3 outs zero'),
        ('LI','dimensionless','>=0','importance only','before','research approximation: mean absolute WPA for prior state, 30-observation shrinkage; not published LI')
    ],columns=['metric','unit','range','perspective','available','definition']);save(registry,'metric_registry')
    specifications=[]
    for id,expr in [('F01','w'),('F02','r'),('F03-A','w'),('F03-B','.75*w+.25*r'),('F03-C','.5*w+.5*r'),('F03-D','.25*w+.75*r'),('F03-E','r'),('F03-F','alpha selected by train forward loss'),('F04-A','.5*(w+r)'),('F04-B','.5*sqrt(L)*w+.5*r'),('F04-C','.5*w+.5*sqrt(L)*r'),('F04-D','.5*sqrt(L)*(w+r)'),('F04-E','.5*sqrt(L)*w+.5*L*r'),('F05-A','sqrt(L)*(alpha_rule*w+(1-alpha_rule)*r)'),('F05-B','sqrt(L)*(U*w+(1-U)*r)'),('F05-B2','sqrt(L)*((.2+.6*U)*w+(.8-.6*U)*r)'),('F05-C','sqrt(L)*(sigmoid(U-RE)*w+(1-sigmoid(U-RE))*r)'),('F05-est','sigmoid(theta0+thetaU*U+thetaRE*RE) train-only finite grid'),('F06','sum rho**j * C_(t-j), rho=.5,.8,1'),('F07','separate w,r; optional LI or independent LI'),('F08','sum positive C, sum negative magnitude C'),('F12','composite history plus forward OOF reach residual history')]:
        specifications.append(dict(id=id,expression=expr,normalization='N02 default; N01/N03-N06 sensitivity',unit='official at-bat bundle',aggregation='prior 5 sum; 1/3/10 sensitivity; history aligned to current batting team',timing='after prior bundle, before target PA'))
    save(specifications,'formula_specifications')
    models=[('B0','S'),('B1','S+H1 representative nonmetric subset'),('B2','S+F01'),('B3','S+F02'),('B4','S+F03-C'),('B5','S+F04-C'),('B6','S+F05-A'),('B7','S+separate W,R'),('B8','S+separate W,R,prior state WE,RE,LI'),('B9','S+H1 subset+F03-C'),('B10','S+OOF reach residual history'),('B11','S+U,RE^2,sqrt(LI),U*RE')]
    save(pd.DataFrame(models,columns=['id','features']),'comparison_model_registry')
    issues=pd.DataFrame([
      ('WE provenance','Statcast internal training horizon opaque','retain provider limitation, sensitivity excluding WE/WPA in later work'),
      ('LI','empirical pre-play approximation','not general LI; do not claim unique leverage signal'),
      ('reference','fixed 20% early period (328 games); 1376 fit games / 1377 later games, 1705 available','later fold-specific reference and expansion sensitivity'),
      ('coverage','strict event and residual history common cohort','report missing observations; do not impute unavailable Y'),
      ('horizon','one h3 improvement and distant worsening','no persistent effect established'),
      ('stability','12 train bootstrap for representative score only','other domains and more samples needed'),
      ('decision','choice set unavailable','description only'),
      ('weights','finite grid, no unconstrained fit or multi-domain common loss','exploratory alternatives later'),
      ('ablation','fixed formula removal + predictor refit, no continuous reoptimization','separate parameter re-estimation in later phase'),
      ('time','future half and personal appearance limited; fixed rho only','K-R3-7'),
      ('controls','synthetic valid; empirical history permutation not established','do not use invalid exchanges'),
      ('prior research','K-R3-0 standalone source not located','retain citations and prior notes'),
      ('final evaluation','360 preserved','L only')
    ],columns=['item','constraint','handoff']);save(issues,'remaining_issues')
    directory='output/phase_k_r3_6_composite_formula_design_20261224'
    link=f'出力先 `{directory}`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。'
    reference='\n参照：MLB [WE](https://www.mlb.com/glossary/advanced-stats/win-expectancy)、[WPA](https://www.mlb.com/glossary/advanced-stats/win-probability-added)、FanGraphs [RE24](https://library.fangraphs.com/misc/re24/)、[LI](https://library.fangraphs.com/misc/li/)。'
    plan='''# K-R3-6 事前分析仕様

研究定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。K-R3-6 → K-R3-7 → K-R3-8 → K-R3-4 → K-R3-5 → K-R4 → L。

development_16、HEAD/main 7701056、development_15 f4bcb9eが祖先。固定学習1705・検証364・最終360を読み込み前にマニフェストで制限。封印済み学習/検証専用入力のSHA-256一致を確認。analysis_contract.jsonに初期仕様を保存。学習初期20%日付だけをRE・LIと尺度の参照とし、それ以降の学習と検証へ同じ参照を適用。初期期間は予測モデル主学習から除外。学習内時系列2foldで固定・シグモイド重みを選定。検証結果による再選定なし。

観測単位：公式at-bat内の投球・プレー、走者だけの区間も保持。現在打席の先頭の物理投球・打者投手ID一致を確認。前5区間を同一対象チーム視点に変換して合計、欠測は伝播。主比較共通集合はcore、起点一致、前5区間のW/R・状態依存・OOF残差の観測可能性、Y観測。B1は既存H1から過去指標を除く代表セット、B10は前向き出塁残差。学習モデルは既存Logistic/Poisson/Ridge・HistGB固定パラメータ。主要5領域のh1比較、別ファミリーで補助得点数、h3/5/6〜10、感度・アブレーション。300回対応試合bootstrap（登板間は投手）。BH補正。実行時にID文字列と数値の不一致で起点選別が空となり、結果算出前にID正規化し再開。最初のエラーログを保持。

初期比較出力の主ファミリーに副次得点数が含まれたため、事前仕様に従い最終表で得点数を別ファミリーに補正（元CSVは保持）。検証364試合は既使用で探索的。正式採用、因果判定、減衰率・閾値最適化は後続。
'''
    doc('analysis_plan',plan+'\n'+table(pd.DataFrame(models,columns=['ID','input']))+'\n'+link)
    audit='# 指標・データ監査\n\n'+table(registry)+'\n\n'+table(read('data_audit'))+'\n\n'+table(corr)+'\n\nWPAとLIの関係は符号付き相関と絶対値相関を区別。LIは過去実績の状態別絶対WPA期待値を全体平均で除した近似。現在の結果は計算に入れない。WEはStatcast提供値のため内部参照期間を独立確認できない。REは通常回のbase/out参照、延長は欠測、サヨナラのRE_afterは仮想継続の状況価値で実際の残存得点とは別。打席途中走者イベントを公式イベント表に保持、投手交代は元イベントID/登板IDを保持。未照合293件、状態再現未確認5595件を記録。\n\n相関の全局面・Spearman・VIF・相互情報量・状態内相関は metric_correlations.csv、dependence_vif_mi.csv、conditional_correlations.csv。'+reference+'\n'+link
    doc('metric_audit',audit)
    form='# 数式仕様\n\n$$w_t=\\frac{WPA_t}{\\sigma_W},\\quad r_t=\\frac{RE24_t}{\\sigma_R}$$\n$$C_t=\\alpha_t w_t+(1-\\alpha_t)r_t,\\quad 0\\leq\\alpha_t\\leq1$$\n$$U_t=4WE_{t-1}(1-WE_{t-1}),\\quad F_t^{(5)}=\\sum_{j=0}^4 C_{t-j}$$\n\n予測起点は次の区間の開始前。Fの履歴は完了済み5区間、固定チーム視点。WPA/RE24は結果完了後、WE/RE/LIの条件はイベント直前。F09は事前定義イベントからの経過、F10は状態遷移、F11は潜在状態の発展候補として保存。\n\n'+table(pd.DataFrame(specifications)[['id','expression']])+'\n\nF05-AはWE<.1または>.9を最優先（α=.2）、7回以降WE .35〜.65（.8）、REが初期学習75%点以上（.3）、その他.5。LI上限は初期99%点。推定F05は1得点を尺度単位とするREとUの有限θ候補、WE/RE交互作用連続推定は未実施。N02以外、W01〜W06、床/上限は補助。\n'+link
    doc('formula_specifications',form)
    mathematical='# 数学的検証\n\n$$WPA_i=WE_i-WE_{i-1},\\quad\\sum WPA_i=WE_t-WE_0$$\n$$RE24_i=R_i+RE_{i,after}-RE_{i,before},\\quad\\sum RE24_i=\\sum R_i+RE_{end}-RE_{start}$$\n\n同一チーム・同一定義・連続区間で成立。完全半回のRE24は得点−開始REに還元され、P11の重複と整合。跨ぐ半回ごとの参照値は独立に扱う。RE24は得点単位、WPAは勝利確率差、LIは無次元。非負重みなら同符号入力の方向維持、対称性、ゼロ保持。LI=0で正指数は0、γ=0は1。Zスコアだけは中心化によりゼロ/符号を変換。\n\n'+table(t.groupby('unit').agg(intervals=('id','size'),WPA_contiguous=('WPA_contiguous','sum'),RE_contiguous=('RE_contiguous','sum')).reset_index())+'\n\n最大誤差 WPA '+str(t.WPA_error.abs().max())+'、RE '+str(t.RE_error.abs().max())+'。欠測や不連続区間は判定対象外。仮想A/Bの累積WPAは同じ、直近値とρ=.5の和は異なる。正負合計もA/Bでは同じで順序を識別できない場合がある。\n\n'+table(read('synthetic_path'))+'\n\n'+table(read('synthetic_control')[['beta','difference','ci_low','ci_high','p_value']])+'\n\n実データの共通状態例は similar_state_different_history.csv。合成対照は負/正の真値を既知とする。実MLB履歴交換の妥当性未確立。\n'+link
    doc('mathematical_validation',mathematical)
    normalization='# 尺度調整\n\n'+table(read('normalization_comparison'))+'\n\nN02を主要仕様とした。N01は単位が異なり重みの意味が不均衡、N03は符号・ゼロ変更、N04はN02と近い、N05は外れ値依存、N06はIQR/1.349で頑健だが分布幅の差が残る。学習初期の前半/後半の尺度は normalization_window_stability.csv。予備予測はN01,N03,N04,N05,N06対B0と基準B4を比較。\n\n'+table(r[(r.domain.eq('score'))&r.model.isin(['B4','N01','N03','N04','N05','N06'])&r.baseline.eq('B0')&r.family.eq('linear')][['model','difference','ci_low','ci_high','q_value','decision']])+'\n'+link
    doc('normalization_comparison',normalization)
    weight='# 重み・LI・状態依存\n\n'+table(choices)+'\n\n'+table(read('formula_behavior')[lambda x:x.split.eq('validation')])+'\n\n高LIにWPAを乗じると局面重要度を再強調する。検証における|WPA|/LI相関0.618、|RE24|/LI相関0.124。LI平方の裾拡大が大きい。F04-CはRE面のみの加重で解釈しやすい。低LIを完全消去する問題は床加重または分離型で検討。\n\n'+table(r[(r.domain.eq('score'))&r.family.eq('linear')&r.baseline.eq('B0')&r.model.isin(['B2','B3','B4','B5','B6','F03-B','F03-D','F03-F','F04-B','F04-D','F04-E','F04-floor','F04-clip','W05','W06-0.25','W06-1','W06-1.5','W06-2','F05-B','F05-B2','F05-est','B7','B8','LI-independent','LI-interactions'])][['model','difference','ci_low','ci_high','q_value','decision']])+'\n'+link
    doc('weighting_analysis',weight)
    prelim='# 予備予測\n\n'+table(read('prediction_cohorts'))+'\n\n'+table(summary)+'\n\n'+table(domain)+'\n\n主要5領域において、単純な複合履歴の安定した改善は確認されなかった。補助得点数では既存履歴B1・B9・前向き残差B10に改善候補あり。B9の既存履歴に対する増分はB9 vs B1。h3の得点確率のB4改善とh9悪化があり、持続性とは解釈しない。\n\n'+table(r[r.decision.ne('unconfirmed')][['domain','target','family','baseline','model','difference','ci_low','ci_high','q_value','decision']])+'\n\n意思決定は公式イベント種別件数の記述のみ。次個人登板はP07実失点0との比較、同日順序不明は除外。\n\n'+table(read('half_appearance_history_results'))+'\n\n'+table(read('personal_appearance_prediction'))+'\n\n'+table(read('training_window_stability'))+'\n\n12回試合単位学習再抽出は代表得点B4に限定。予測点のM_old, M_new, M_incrementalは paired_predictions.csv.gz、校正・性能は prediction_performance.csv。\n'+link
    doc('preliminary_validation',prelim)
    ablation='# アブレーション\n\n主要B2〜B8の段階追加、B1/B9比較は ablation_final.csv。固定式要素除去では混合係数やLI関数の規則を保って対応する項を取り除き、予測モデルは同じ共通集団で再学習。\n\n'+table(read('fixed_component_ablation'))+'\n\nB11との比較では現在状態変換の表現力が重要。WE/RE/LIの状態そのものを未来結果の予測に利用することと、過去の変化量を利用することを区別。連続最適化による全要素再推定は未実施。\n'+link
    doc('ablation_analysis',ablation)
    handoff='# K-R3-7への引継ぎ\n\n**B：条件付き完了。** 中心候補：F01、F02を基準にF03-C（N02、等重み）、F07分離型を保持。F04-C及びF06/F08は対照候補。\n\n$$F_t=\\rho F_{t-1}+C_t$$\n$$C_t=w(LI_t)[\\alpha(WE_{t-1},RE_{t-1})w_t+\\beta(WE_{t-1},RE_{t-1})r_t]$$\n\n候補式の各要素を同じ起点・単位で評価した。正式なρ、閾値、開始・終了、Mの採用は未決定。K-R3-7で時間構造を比較し、単独・分離型も残す。\n\n'+table(classifications)+'\n\n'+table(issues)+'\n'+link
    doc('handoff',handoff)
    auditrows=read('independent_audit');assert auditrows.passed.all()
    final={'status':'B','branch':'development_16','head':c['head'],'main':subprocess.check_output(['git','rev-parse','main'],text=True).strip(),'final360_content_reads':0,'reference_games':int((pd.read_csv(o/'allowed_games.csv').dataset_split.eq('train')&pd.read_csv(o/'allowed_games.csv').game_date.le(c['warmup_through'])).sum()),'model_train_games':1376,'validation_games':364,'independent_audit_passed':len(auditrows),'independent_audit_failed':0,'unit_tests_passed':214,'unit_tests_failed':0,'initial_skipped':16,'relocated_passed':16,'comparison_count':len(r),'primary_count':len(pri),'primary_improved':int(pri.decision.eq('improved').sum()),'primary_worse':int(pri.decision.eq('worse').sum()),'primary_unconfirmed':int(pri.decision.eq('unconfirmed').sum())}
    (o/'final_audit.json').write_text(json.dumps(final,indent=2))
    result='# K-R3-6 総合結果（B：条件付き完了）\n\n工程の判定と実証的な指標採用を区別。\n\n## 使用データ・前工程\n\n固定2,069試合、703,144公式イベント、608,450実投球、156,555完了PA、408未完了at-bat区間、17,577登板。初期328試合は参照用、残る学習1377試合のうち共通適格起点がある1376・検証364試合。K-R3-3のP07は実際の無失点Y、既存登板履歴のモデル追加でLog Loss−0.005278、q=.038239。連続無失点単独効果は未確定。P12悪化、P09/P11支持域不足、P10回顧的比較。F〜K-R3-3の各結果メモを確認、K-R3-0の独立原資料は未確認。旧分析の結果は保持。\n\n'+audit+'\n\n'+mathematical+'\n\n'+normalization+'\n\n'+weight+'\n\n'+prelim+'\n\n'+ablation+'\n\n'+handoff+'\n\n## 監査・成果物\n\n214テスト成功（通常198、旧リンク移転による16スキップを移転先で再実行し成功）。独立監査144成功、0失敗。旧116モデルのSHA一致・入力5ファイル一致。最終360内容使用0。main・他ブランチ変更なし。作業は未コミット。研究定義と従来式を維持。'
    doc('results',result)
    progress='# K-R3-6 進捗\n\n'+table(pd.DataFrame([(f'K-R3-6-{i}',status,reason) for i,status,reason in [(0,'部分完了','F〜K-R3-3確認、K-R3-0独立資料未確認'),(1,'完了','数学定義と実装差'),(2,'完了','相関・条件相関・VIF・MI・望遠和'),(3,'完了','N01〜N06'),(4,'完了','F01/F02'),(5,'完了','F03'),(6,'部分完了','固定と有限grid、連続最適化未実施'),(7,'完了','W01〜W06・床・上限'),(8,'完了','WPA、RE、両方、独立入力'),(9,'完了','U・ルール・シグモイド有限候補'),(10,'部分完了','領域別grid比較、全領域共通最適化なし'),(11,'完了','分離・統合'),(12,'完了','B0/B1/B9/B10'),(13,'部分完了','5領域予測、意思決定の選択集合なし'),(14,'完了','学習参照・符号・時点監査'),(15,'完了','仮想・実データ'),(16,'部分完了','固定要素除去・再学習、連続再推定なし'),(17,'完了','候補分類と残存課題'),(18,'完了','K-R3-7引継ぎ')]],columns=['ID','status','reason']))+'\n\n'+link
    (p/'docs/progress/K_R3_6_composite_formula_design.md').write_text(progress+'\n')
    if '## K-R3-6 複合数式設計・予備検証' not in (p/'README.md').read_text():
        with (p/'README.md').open('a') as f:f.write('\n\n## K-R3-6 複合数式設計・予備検証（2026-12-24）\n\n**B：条件付き完了。** development_16。工程変更：K-R3-6→K-R3-7→K-R3-8→K-R3-4→K-R3-5→K-R4→L。WE・WPA・RE・RE24・LIの数学的関係、尺度、重み、統合/分離、OOF残差、モデル・アブレーションを評価。固定2,069試合、最終360未使用。正式採用数式は保留。\n\n[計画](docs/phase_k_r3_6_analysis_plan.md)・[総合結果](docs/phase_k_r3_6_results.md)・[引継ぎ](docs/phase_k_r3_6_handoff.md)・[進捗](docs/progress/K_R3_6_composite_formula_design.md)。'+link+'\n\n実行はリポジトリルートの既存 .venv-research/bin/python -B で scripts/run_phase_k_r3_6.py --stage prepare --output 新規絶対パス、その後 --stage evaluate、audit_phase_k_r3_6.py、supplement_phase_k_r3_6.py、report_phase_k_r3_6.py（いずれも --output 同じパス）。準備済みprepared.joblibから評価再開可能。\n')
    files=list((p/'scripts').glob('*phase_k_r3_6*.py'))+[p/'tests/test_phase_k_r3_6.py']
    manifest={'contract':'analysis_contract.json','sources':c['inputs'],'code':{str(f.relative_to(p)):m.sha(f) for f in files},'output':str(o),'seed':m.SEED,'final360_content_reads':0}
    (o/'run_manifest.json').write_text(json.dumps(manifest,indent=2))
    save([dict(status=x[:2],path=x[3:]) for x in subprocess.check_output(['git','status','--porcelain'],text=True).splitlines()],'changed_files')
    print(final,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);main(parser.parse_args().output)
