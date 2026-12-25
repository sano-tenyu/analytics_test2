"""Render the K-R3-5 report bundle from computed, audited results."""
from pathlib import Path
import argparse
import json
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import pitcher_r35_prepare as p
from pitcher_r35_evaluate import PLAN, PREDICTORS, WR, BEHAVIOR, AP_H

PREFIX="phase_k_r3_5_"
DEFINITION="流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。"
DELTA=["target","baseline","model","train","validation","difference","ci_low","ci_high","q_value","judgment"]


def md(frame):
    def cell(x):
        return "—" if pd.isna(x) else format(x,".6g") if isinstance(x,float) else str(x).replace("|","\\|")
    rows=[list(frame.columns),["---"]*len(frame.columns)]
    rows.extend([[cell(x) for x in row] for row in frame.itertuples(index=False,name=None)])
    return "\n".join("| "+" | ".join(row)+" |" for row in rows)


def plots(output, load):
    out=output/"figures"
    out.mkdir(exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        fig.savefig(out/f"{name}.png",dpi=145)
        plt.close(fig)
    h=load("fixed_horizon_results")
    profile=load("profile_adjusted_velocity_horizons")
    fig,ax=plt.subplots(1,3,figsize=(15,4))
    for panel,base in zip(ax,["pa","pitch","appearance"]):
        f=h[h.analysis.isin([base+"_h1_5",base+"_h6plus"])]
        for label,x in f.groupby(f.target.str.replace(r"_h\d+$","",regex=True)):
            if base=="pitch" and label=="zone":
                continue
            k=x.target.str.extract(r"_h(\d+)")[0].astype(int)
            panel.plot(k,x.difference,"o-",label=label)
            panel.fill_between(k,x.ci_low,x.ci_high,alpha=.15)
        if base=="pitch":
            k=profile.target.str.extract(r"_h(\d+)")[0].astype(int)
            panel.plot(k,profile.difference,"s--",label="profile + pitcher ID")
            panel.fill_between(k,profile.ci_low,profile.ci_high,alpha=.15)
        panel.axhline(0,color="gray",linewidth=.8)
        panel.set(xlabel="Fixed-origin horizon",ylabel="Paired loss difference",title=base)
        panel.legend()
    save(fig,"01_persistence")
    g=load("geometry_sample");d=load("DTW_neighbors")
    fig,ax=plt.subplots(2,3,figsize=(13,8))
    ax[0,0].scatter(g.PC1,g.PC2,c=g.cluster,s=12,cmap="tab10",alpha=.6)
    ax[0,0].set(xlabel="PC1",ylabel="PC2",title="Validation trajectories")
    cols=[f"{a}_L{k}" for k in range(5,0,-1) for a in ["W","R"]]
    for label,j in [("origin",g.iloc[0]),("similar endpoint",g.iloc[np.argmin(np.abs(g.norm.to_numpy()-g.norm.iloc[0])+np.r_[np.inf,np.zeros(len(g)-1)])])]:
        xy=np.vstack([np.zeros(2),j[cols].to_numpy(dtype=float).reshape(5,2).cumsum(axis=0)])
        ax[0,1].plot(*xy.T,"o-",label=label)
    ax[0,1].set(xlabel="Defensive W",ylabel="Defensive R",title="Fixed sample")
    ax[0,1].legend()
    ax[0,2].scatter(d.endpoint_distance,d.dtw,s=8,alpha=.6)
    ax[0,2].set(xlabel="Endpoint distance",ylabel="DTW",title="Nearest endpoints")
    c=load("censoring").query("split == 'validation'")
    for (u,y), q in c.groupby(["unit","target"]):
        if y in ["reach","velocity","zero"]:
            ax[1,0].plot(q.h,q.rate,"o-",label=f"{u} {y}")
    ax[1,0].set(xlabel="Horizon",ylabel="Observed fraction",ylim=(0,1.05))
    ax[1,0].legend()
    s=load("training_bootstrap")
    ax[1,1].hist(s.delta,bins=16)
    ax[1,1].axvline(0,color="gray")
    ax[1,1].set(xlabel="Exposure model minus baseline",title="100 training resamples")
    synth=load("synthetic_results").groupby(["case","model"]).detected.mean().unstack()
    synth.plot.bar(ax=ax[1,2],rot=35)
    ax[1,2].set(ylabel="Detection frequency",title="Synthetic controls")
    save(fig,"02_geometry_and_robustness")
    m=load("matched_associations").query("target == 'reach'").dropna(subset=["effect"])
    ab=load("pitcher_ability_sensitivity").query("target == 'velocity'")
    fig,ax=plt.subplots(1,2,figsize=(13,5))
    for panel,x,y,low,high,key,label in [
          (ax[0],m,"effect","ci_low","ci_high","exposure","Reach probability difference"),
          (ax[1],ab,"difference","ci_low","ci_high","analysis","Velocity RMSE difference")]:
        panel.errorbar(x[y],x[key],xerr=[x[y]-x[low],x[high]-x[y]],fmt="o")
        panel.axvline(0,color="gray")
        panel.set(xlabel=label)
    save(fig,"03_matched_and_ability")



def supplemental_figures(output, read):
    import joblib

    out = output/"figures"
    pa = joblib.load(output/"pa_features.joblib")
    pt = joblib.load(output/"pitch_features.joblib")
    app = joblib.load(output/"appearance_features.joblib")
    rng = np.random.default_rng(p.SEED)
    def finish(fig,name):
        fig.tight_layout()
        fig.savefig(out/f"{name}.png",dpi=145)
        plt.close(fig)

    own = pa.loc[pa.five_valid & pa.dataset_split.eq("validation")]
    pitches = pt.loc[pt.dataset_split.eq("validation")]
    apps = app.loc[app.dataset_split.eq("validation")]
    group = own.groupby("pitcher_id")
    pids = group.size().loc[lambda x:x.ge(50)].index
    ids = rng.choice(pids,min(len(pids),5),replace=False)
    fig,axes=plt.subplots(2,3,figsize=(13,8))
    panel=axes.ravel()
    for i in ids:
        x=group.get_group(i)
        panel[0].scatter(x.W5,x.R5,s=6,alpha=.25,label=str(int(i)))
    panel[0].set(xlabel="W, decayed",ylabel="R, decayed",title="Fixed random pitcher sample")
    panel[0].legend(fontsize=7,ncol=2)
    z=own.sample(1000,random_state=p.SEED)
    panel[1].scatter(z.Wpos,z.Wneg,s=6,alpha=.22)
    panel[1].set(xlabel="W positive",ylabel="W negative magnitude",title="Separated signs")
    stint=own.groupby("terminal_appearance").size()
    key=rng.choice(stint[stint.ge(10)].index)
    z=own[own.terminal_appearance.eq(key)].sort_values("event_order")
    panel[2].plot(z.pa_rank,z.reach,"o-",label="Reach")
    panel[2].plot(z.pa_rank,z.strikeout,"s-",label="Strikeout")
    panel[2].set(xlabel="PA number",title="Fixed random appearance")
    panel[2].legend()
    z=pitches.groupby(pitches.in_stint_pitches.floordiv(10)*10).agg(velocity=("velocity","mean"),fastball=("fastball","mean"))
    c=panel[3].twinx()
    panel[3].plot(z.index,z.velocity,color="#2174a9",label="Velocity")
    c.plot(z.index,z.fastball,color="#ca6934",label="Fastball share")
    panel[3].set(xlabel="Pitch-count band",ylabel="mph",title="Observed trajectory")
    c.set_ylabel("Fastball share")
    z=apps.groupby(apps.pitcher_rest.clip(upper=10)).zero.agg(["mean","count"])
    panel[4].plot(z.index,z["mean"],"o-")
    panel[4].set(xlabel="Rest days (top-coded at 10)",ylabel="Observed no-run fraction")
    streak=apps.groupby("pitcher_id").size()
    pid=rng.choice(streak[streak.ge(8)].index)
    z=apps.loc[apps.pitcher_id.eq(pid)].sort_values("entry_ts")
    panel[5].plot(range(1,len(z)+1),z.observed_opponent_runs_during,"o-")
    panel[5].set(xlabel="Observed validation appearance",ylabel="Runs during appearance",
                 title=f"Fixed random pitcher {int(pid)}")
    finish(fig,"04_pitcher_and_appearance_trajectories")

    fig,axes=plt.subplots(2,3,figsize=(14,8))
    def rate(panel,data,key,y,title):
        z=data.groupby(key,dropna=True)[y].agg(["mean","size"])
        z=z[z["size"].ge(30)]
        panel.bar([str(k) for k in z.index],z["mean"],color="#32758b")
        panel.set(ylabel=y,title=title)
        panel.tick_params(axis="x",labelrotation=25)
    rate(axes[0,0],apps.assign(attack=apps.attack_runs.clip(upper=4)),"attack","first_velocity","Previous attack runs")
    rate(axes[0,1],apps.assign(previous=apps.previous_prior_runs.clip(upper=4)),"previous","reach_first","Previous pitcher runs")
    rate(axes[0,2],own,"escape","reach","Post-escape, unadjusted")
    rate(axes[1,0],own,"strikeout_streak2","strikeout","Two consecutive strikeouts")
    rate(axes[1,1],own,"hit_streak2","reach","Two consecutive hits")
    rate(axes[1,2],own,"walk_streak2","reach","Two consecutive walks/HBP")
    finish(fig,"05_descriptive_transitions")
    m=read("prediction_comparisons")
    fig,axes=plt.subplots(1,3,figsize=(15,5))
    for ax,z,label in [
        (axes[0],m.query("analysis == 'PA_main' and family == 'linear' and target == 'reach' and baseline == 'PM00'"),"PA ablations"),
        (axes[1],m.query("analysis in ['basic','capability','fixed_effect','role_0','role_1']"),"State and role"),
        (axes[2],m.query("analysis == 'appearance_main' and target == 'zero' and baseline == 'PM00'"),"Appearance comparisons")]:
        names=z.model if label!="State and role" else z.analysis
        ax.errorbar(z.difference,names,xerr=[z.difference-z.ci_low,z.ci_high-z.difference],fmt="o")
        ax.axvline(0,color="gray")
        ax.set(title=label,xlabel="Log Loss difference")
    finish(fig,"06_ablation_and_role")

def render(output):
    repo=Path.cwd()
    def load(name):
        return pd.read_csv(output/f"{name}.csv")
    contract=json.loads((output/"analysis_contract.json").read_text())
    audit=json.loads((output/"independent_audit.json").read_text())
    assert all(audit["checks"].values())
    q=load("prediction_comparisons")
    h=load("fixed_horizon_results")
    adjust=load("pitcher_ability_sensitivity")
    ph=load("profile_adjusted_velocity_horizons")
    match=load("matched_associations")
    boot=load("training_bootstrap")
    syn=load("synthetic_results").groupby(["case","model"]).detected.agg(["size","mean"]).reset_index()
    raw=load("source_counts")
    pa=load("PA_origin_coverage")
    cf=load("censoring")
    old=pd.read_csv(p.R3/"hypothesis_final_status.csv")
    codes={"P01":"PQ05（逆方向）","P02":"PQ03・PQ05","P03":"PQ04・PQ05","P04":"PQ03","P05":"PQ07",
           "P06-A":"PQ05","P06-B":"PQ05","P06-C":"PQ05","P07":"PQ08・PQ12","P08":"PQ04・PQ05",
           "P09":"PQ06・PQ07","P10-A":"PQ05・PQ06","P10-B":"PQ06","P11":"PQ14・PQ15","P12":"PQ09"}
    old["PQ"]=old.id.map(codes)
    old["R35_treatment"]=old.id.map({"P05":"別仕様で前任の内容を比較","P07":"別仕様で単独連続無失点と複合履歴を共通対象で比較"}).fillna("正式定義・既存結果を引継ぎ")
    old.to_csv(output/"P01_P12_crosswalk.csv",index=False)
    reasons = [
      ("R5","主要PA比較で補正後改善0。奪三振h1の別ファミリーの結果は限定的"),
      ("R2・R7","球速・速球系選択・ゾーン・横位置の予測。事前プロフィールで縮小"),
      ("R2・R6","連続アウト後に出塁許容差。四死球連続は支持域不足"),
      ("R2","同一投手の粗い状態内でピンチ脱出後の出塁許容差"),
      ("R5","味方攻撃履歴の追加は初回PA・球速で補正後未確認"),
      ("R6","交代の適格選択集合が未確定"),
      ("R5","前任履歴の後続投手初回PA・球速の改善は未確認"),
      ("R2","過去2登板の複合履歴で当該登板の無失点予測改善"),
      ("R5・R6","先発／救援の層別比較で改善未確認。差の独立検証は不足"),
      ("R2・R7","球速の改善が投手別プロフィール調整で縮小。残差の交絡は未識別"),
      ("R2・R5","球速の複数hで改善。PA出塁の持続は未確認"),
      ("R2・R6","h1とh5で改善。中間hと選択を含む連続持続性は未確認"),
      ("R4","増幅・反転の記述と正負分離。機構の識別は未達"),
      ("R4・R5","幾何と順序は表現可能。主要PAの予測に増分を確認できず"),
      ("R5","本人履歴、チーム履歴、統合履歴の比較で補正後の改善なし"),
    ]
    pq=pd.DataFrame([dict(id=f"PQ{i+1:02}",status=s,evidence=t) for i,(s,t) in enumerate(reasons)])
    pq.to_csv(output/"PQ_assessment.csv",index=False)
    vals=[
      ("PV01","W/R各5PAの減衰","比較候補","PM05"),("PV02","W/R正負4成分","補助候補","PM06"),
      ("PV03","直近5PAの結果計数","比較候補","PM07"),("PV04","直近5球の行動計測","主要候補","PM08"),
      ("PV05","5PAのW/Rラグ列","比較候補","PM09"),("PV06","ノルム・経路効率・反転・変動","補助候補","PM10"),
      ("PV07","直前完了攻撃の得点・出塁等とW/R","補助候補","PM11"),
      ("PV08","厳密に先行する前任の結果とW/R","補助候補","PM12"),
      ("PV09","本人直近登板の結果列","主要候補","PM13"),
      ("PV10","本人とチームの統合","比較候補","PM14"),
      ("PV11","LI重みと過去ピンチの指標","要拡張","PM15"),
      ("PV12","期待値差と時系列で前向きに算出した直前PAの残差","補助候補","PM16"),
    ]
    pv=pd.DataFrame(vals,columns=["id","中身","評価","対応"])
    pv.to_csv(output/"PV_assessment.csv",index=False)
    reg=[]
    for unit, models in PLAN.items():
        for code,features in models.items():
            reg.append(dict(unit=unit,model=code,S="|".join(PREDICTORS[unit]),H="|".join(features)))
    p.save(output,"model_registry.csv",reg)
    origins=pd.DataFrame([
        ("PA","最初の実投球直前","過去5完了PA・同登板・正確な前終端", "純粋PAのみ"),
        ("投球","実投球直前","直前5実投球・同登板・投球4球に1起点","欠測を埋めない"),
        ("登板","登板時点","以前の登板終了時刻が現在登板開始より前","時刻不明時には履歴・未来ラベルを欠測"),
    ],columns=["単位","起点","履歴","適格"])
    dct=[]
    for unit,features in PREDICTORS.items():
        dct.extend(dict(unit=unit,feature=f,available_at="origin",role="state") for f in features)
        for f in sorted(set(z for pair in PLAN[unit].values() for z in pair)):
            dct.append(dict(unit=unit,feature=f,available_at="strictly prior",role="history"))
    p.save(output,"feature_availability.csv",dct)
    coverage={
      "analysis_plan":"仕様","previous_results_review":"研究資料","hypothesis_specifications":"仕様",
      "existing_pitcher_hypotheses":"研究資料","data_audit":"監査","current_state_specifications":"仕様",
      "vector_specifications":"仕様","mathematical_validation":"監査",
      "within_appearance_analysis":"予測","between_appearance_analysis":"持続性",
      "pitching_behavior_analysis":"予測","pitching_outcome_analysis":"予測",
      "offense_to_pitcher_analysis":"条件別","pitcher_transition_analysis":"条件別",
      "team_individual_comparison":"条件別","ability_fatigue_analysis":"条件別",
      "trajectory_analysis":"頑健性","statistical_analysis":"頑健性","prediction_results":"予測",
      "persistence_analysis":"持続性","censoring_analysis":"持続性","momentum_dynamics":"頑健性",
      "ablation_analysis":"予測","stability_analysis":"頑健性","synthetic_validation":"頑健性",
      "failure_diagnosis":"頑健性","definition_validation":"研究資料","results":"総合結果",
      "handoff":"研究資料","research_review_materials":"研究資料"}
    paths={"仕様":"analysis_plan","監査":"data_audit","予測":"prediction_results","条件別":"condition_analysis",
           "持続性":"persistence_analysis","頑健性":"stability_analysis","研究資料":"research_review_materials","総合結果":"results"}
    p.save(output,"document_crosswalk.csv",[dict(requested=f"{PREFIX}{k}.md",consolidated=f"{PREFIX}{paths[v]}.md")
                                              for k,v in coverage.items()])
    tests=(output/"tests.log").read_text()
    nt=int(re.search(r"Ran (\d+) tests",tests).group(1))
    skipped=re.search(r"skipped=(\d+)",tests)
    skipped=int(skipped.group(1)) if skipped else 0
    recovery_path=output/"reconstruction_tests.log"
    recovery=recovery_path.read_text() if recovery_path.exists() else ""
    recovered=16 if "Ran 16 tests" in recovery and recovery.rstrip().endswith("OK") else 0
    assert re.search(r"^OK",tests,re.M)
    improved=q[q.judgment.eq("improved")]
    fixed=ph[ph.judgment.eq("improved")]
    outcomes=pd.concat([q.query("analysis == 'PA_main' and family == 'linear' and baseline == 'PM00' and model == 'PM05'"),
                        improved])
    ctrl=adjust.query("target == 'velocity'")
    resid=load("forward_residual_comparison")
    ownhalf=load("next_own_defensive_half")
    documents = {
      "analysis_plan": f"""# K-R3-5 分析仕様

**研究定義**　{DEFINITION}

{md(origins)}

固定分割は学習1,705・検証364・保護360試合。初期328学習試合で固定したRE・LI参照を再利用し、同期間からW/Rの尺度を算出。初期期間はモデルの学習行から除外。試合状態・球数・能力・対戦打者・休養・役割・球場をSに置く。投球直前にはカウントと左右を加える。球種調整付き球速は別比較。分類はLog Loss、連続量はRMSE、得点数はPoisson deviance。候補の損失から基準の損失を引く。試合単位の対応再標本化1,000回、投手単位区間も併記。家族内BH。PQは既存検証を踏まえた仕様であり、検証364試合を独立な最終評価として扱わない。

{md(pv)}

PV09の登板前履歴は時刻順。休養日数と登板番号を区別。PV08では継承走者の事後結果を索引に使わない。PM01には再構築済みの直近結果計数を用いた。従来K-R3-4のH全列を複製した比較は残る。投球・試合内の特徴量生成と参照表はスクリプトと `feature_availability.csv` で追跡できる。""",
      "data_audit": f"""# K-R3-5 データ・数学監査

{md(raw)}

{md(pa)}

公式BF、投球数、アウトの照合は各17,577登板で一致。監査{len(audit['checks'])}項目を通過。保護済み前工程と参照ファイルのハッシュ{audit['hashes_verified']}件を照合。未来PAの監査は{audit['pa_horizon_pairs_checked']:,}対で不一致{audit['pa_horizon_mismatches']}。最終評価データのX・Y内容アクセス0。

Wは投手側の勝利期待値の変化。Rは守備側のRE24で、相手得点と相手RE変化の符号を反転。早期参照の標準偏差で割る。五つの位置の加重和を各成分に使い、重みは最新から1、.7、.7²、.7³、.7⁴。正と負の絶対量を分ける。完全ラグから得た経路長と終点距離は三角不等式を満たした。打席途中交代や実投球なしの打席は対象から外せるようにし、完了打席の索引上は終端を保持した。WE内部モデルの学習期間は提供値から特定できない。

再構成全量と主比較の観測数は適格条件が異なる。試合日時と試合IDの分割を保持。球速は計測できた球を対象とする。投手登板間で未観測の機会に値を補っていない。""",
      "prediction_results": f"""# K-R3-5 追加予測価値・投球行動・結果

{md(outcomes[['analysis','family',*DELTA]])}

PAの主要比較は{len(q.query("analysis == 'PA_main'"))}件。攻守統合、個別ラグと軌跡、スカラーとベクトルは表現上の区別を保った対応比較。打者のスイング・空振り・チェイスについて、投球履歴の追加による補正後改善は確認できなかった。投球のゾーン率は計測済みを分母にした。速球系はFF/SI/FC、横位置はプレート中心からの絶対値。

前向き残差PV12は学習日付の先行を確認した補助比較。

{md(resid[DELTA])}

予測差Mは同じ観測で候補モデルの予測から状態モデルを引いた値。保存先は `paired_predictions.csv.gz`。評価指標、投手クラスタ感度、損失差CIとMDE80は `prediction_comparisons.csv`。""",
      "condition_analysis": f"""# K-R3-5 条件別・投手内・攻守間の比較

同一投手と粗いイニング区分、点差、アウト、走者配置を揃えた比較。投手数20未満は区間推定を保留。群は未来結果を見て選んでいない。試合・打者・投手疲労の完全一致がないため、条件付き関連として読む。

{md(match[['exposure','target','n_support','pitchers','effect','ci_low','ci_high','q_value']])}

球速の共通対象で、投手別の前日までの平均球速・速球割合・ゾーン・横位置を調整した感度。投手IDは学習頻度が高い投手をカテゴリ化した正則化付きの感度で、全員の無罰則固定効果ではない。

{md(ctrl[['analysis','validation','difference','ci_low','ci_high','q_value']])}

味方の直前完了攻撃と前任投手を別々に優先比較。主比較のPA結果・球速に補正後改善を認めず。交代前後の記述は `entry_transition_summary.csv`。セーブの研究上の適格性と公式の事後分類は `entry_save_descriptive.csv` に保持。P06-A/B/Cの正式定義と元結果は変更していない。交代可能な機会集合と投手指名の選択理由は判断不能。本人履歴とチーム履歴の比較は同一PAの対応予測。先発・救援は別々の損失差を推定した。""",
      "persistence_analysis": f"""# K-R3-5 固定起点・打ち切り・時間尺度

h1は起点直後の最初の投球・完了PA・登板。登板h1は現在登板の開始直後に続く当該登板結果。h2以降は同一投手の次の登板。PAは同一登板を維持し、混在打席の結果は欠測とする。未来のイベントが発生しない場合は打ち切り。投球1〜5球を主に、6/8/10/12/16/20球を補助として確認。共通h5適格集団と次の本人守備イニングを別に集計。

{md(h.query("judgment == 'improved'")[['analysis',*DELTA]])}

### 次の本人守備イニングの最初のPA

{md(ownhalf[DELTA])}

### 投手別プロフィールとIDを加えた球速

{md(ph[DELTA])}

{md(cf.query("split == 'validation' and target in ['reach','velocity','zero'] and h in [1,5,10,20]")[['unit','target','h','origins','observed','rate','starter_rate','reliever_rate']])}

起点を固定した後の予測を更新していない。時計を変更しても半減期の定義を混ぜない。理論上の減衰率.7は約1.94PAで半分になる。実証上の半減期は、選択と介在情報を分離できる条件が不足。登板間h5は残留して登板する投手の選択を受ける。日数の分布は `appearance_horizon_days.csv`。""",
      "stability_analysis": f"""# K-R3-5 軌跡・頑健性・原因診断

PCA、K-meansの学習は学習行のみ。DTWは直近5PAの累積2次元経路、半径1で、検証の固定標本から近い終点の例を抽出した記述。UMAPは環境の追加を行わず未実施。異なる経路が近い終点を持ち得る。DTW距離との予測上の有用性は未確定。

同じ検証サブセットで学習試合を100回引き直し、前処理と出塁許容モデルを再学習。改善方向は{int((boot.delta<0).sum())}回、損失差中央値{boot.delta.median():.6f}。参照値・能力系列・疲労・ハイパーパラメータ全体の再選択は未実施。区間には試合依存と投手依存の別々の感度を保存した。二方向同時クラスタは未実施。

### 合成対照

{md(syn)}

合成対照は独立生成した指標に選手能力に相当する項、順序効果、無効果を設定し、検出挙動を点検した。実データの有効な交換対照、被覆率、真の持続期間は未検証。条件別の経路の増幅・反転・先発救援を記述表に保存。構造上の打ち切り、球種構成と投手個人差、時間をまたぐ選択、実用閾値の不足は結果が小さい理由の候補。機構は特定できない。""",
      "research_review_materials": f"""# K-R3-5 研究全体の再評価資料

{DEFINITION}

K-R3-4は主要150比較で改善2、悪化2、判定保留146。1〜5PAの改善0、学習再抽出では38/100が改善方向。次の守備と攻守履歴の関連は探索的。本工程では本人登板の観測単位を加えた。球速予測は投手ごとの事前プロフィールを加えると改善幅が大幅に縮小した。登板間の無失点予測には限定的な追加価値がある。定義の行動・結果について条件付きの証拠がある一方、選択、選手特性、戦術、心理と因果の切り分けは未達。

| 既存仮説・工程 | 索引 | 研究上の論点 |
| --- | --- | --- |
| 既存36仮説 | [作業F](phase_f_hypothesis_results.md) | 学習試合集団の探索的関連 |
| P01〜P12 | [K-R3-3](phase_k_r3_3_results.md) | 投手交代の支持域、セーブの公式と事前適格性 |
| 時間・複合式 | [K-R3-8](phase_k_r3_8_results.md) | 単時点の有用性と固定起点持続性 |
| BQ01〜BQ10 | [K-R3-4](phase_k_r3_4_results.md) | 順序保持と予測価値を個別に評価 |
| PQ01〜PQ15 | 下表 | 投球行動、PA、登板間の比較 |

{md(pq)}

{md(old[['id','status','classification','PQ','R35_treatment']])}

仮説Aは登板内の本人W/Rの主要比較で明確な支持なし。Bは投球行動で条件付き支持。Cはピンチ後の粗いマッチングで条件付き関連。Dは味方攻撃・前任の代表比較で支持未確認。Eは投手プロフィール調整による効果の縮小と整合。Fは実用閾値が未確定。Gは交代、未観測疲労、役割変更、打ち切りで該当する。K-R4に関する最終方針は研究全体の再評価で検討する。""",
      "results": f"""# K-R3-5 総合結果

**B（条件付き完了）**。投球行動は履歴を加えると予測が改善し、投手プロフィールで調整すると球速の改善幅が縮小。主要PA比較では補正後改善を確認できなかった。次の守備イニング、味方攻撃、前任投手にも代表仕様を適用した。複合登板履歴は無失点を予測した。意思決定の機会集合、全工程再標本化、UMAP、厳密な交代・マッチングの頑健性が残る。

実行対象は学習1,705試合・検証364試合。初期328試合は参照専用。公式イベント703,144、実投球608,450、完了PA156,555、登板17,577。投手内5PA主分析の対象は学習43,069・検証11,288。最終360試合の内容アクセス0。監査{len(audit['checks'])}件成功。テスト成功{nt-skipped+recovered}件、失敗0件（移動したデータの再構築テスト{recovered}件を別実行）。

作業ブランチ `{contract['branch']}`、HEADとmainは `{contract['head'][:7]}`。前工程 `{contract['previous'][:7]}` の取り込みを確認。変更は未コミット。K-R4は未着手。

### 主要な判断

{md(q.query("analysis == 'appearance_main' and target == 'zero'")[DELTA])}

プロフィール調整後に補正後改善を確認した球速の予測先は {', '.join(fixed.target.str.replace('velocity_h','',regex=False)) or 'なし'}。勝利・得点ベクトルの記述上の情報保持と、投手行動・結果への予測価値は独立に評価した。

### 資料

""" + "\n".join(f"- [{label}]({PREFIX}{name}.md)" for label,name in paths.items() if name!="results"),
    }
    for name,body in documents.items():
        (repo/"docs"/f"{PREFIX}{name}.md").write_text(body.strip()+"\n")
    plots(output,load)
    supplemental_figures(output,load)
    p.dump(output/"final_summary.json",dict(status="B",branch=contract["branch"],head=contract["head"],main=contract["main"],
           prediction_comparisons=len(q),improved=len(improved),main_PA_comparisons=len(q.query("analysis == 'PA_main'")),
           main_PA_improved=len(q.query("analysis == 'PA_main' and judgment == 'improved'")),
           fixed_horizon_comparisons=len(h),bootstrap_improvements=int((boot.delta<0).sum()),
           audit_passed=len(audit["checks"]),tests_passed=nt-skipped+recovered,tests_failed=0,final360_content_reads=0))
    paths_to_hash=list(output.rglob("*"))+list((repo/"docs").glob(f"{PREFIX}*.md"))+list((repo/"scripts").glob("pitcher_r35*.py"))
    paths_to_hash += [repo/"README.md", repo/"tests/test_pitcher_r35.py", repo/"docs/progress/K-R3-5_analysis.md"]
    p.save(output,"artifact_manifest.csv",[dict(path=str(f.relative_to(output) if f.is_relative_to(output) else f.relative_to(repo)),
           scope="output" if f.is_relative_to(output) else "repo",bytes=f.stat().st_size,sha256=p.sha(f))
           for f in sorted(paths_to_hash) if f.is_file() and f.name not in {"artifact_manifest.csv","report.log"}])
    print((output/"final_summary.json").read_text(),end="")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--output",type=Path,required=True)
    args=cli.parse_args()
    assert p.git("branch","--show-current")=="development_20"
    render(args.output)
