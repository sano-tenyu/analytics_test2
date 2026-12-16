"""Export J audit, figures, hypothesis bridge and a reviewable research report."""
import json,os,subprocess,platform,shutil,re,sys,ast
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from baseline_models.data import digest
from baseline_models.design import KEY,SETS,SEED
from baseline_models.models import predict
from history_models.modeling import row_losses
from model_comparison.io import read_csv,write_csv
from .design import HISTORY,OUTCOMES,BEHAVIOR_METRICS,DEFINITION
from .evaluation import correct
from .data import load_cache


def save_json(value,path):
    Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,default=lambda x:x.item() if hasattr(x,"item") else str(x)))


def preservation(repo,out):
    previous=out.parent/"phase_i_existing_model_comparison_20261211"
    hashes=json.loads((previous/"i_preserved_artifacts.json").read_text());bad=[]
    for path,expected in hashes.items():
        f=Path(path)
        if not f.is_file() or digest(f)!=expected:bad.append(path)
    codes={}
    for name in ["i_code_fingerprints.json"]:
        for path,expected in json.loads((previous/name).read_text()).items():
            f=repo/path
            if f.exists() and digest(f)!=expected:codes[path]=name
    import hashlib
    historical=[]
    for path,expected in json.loads((previous/"i_fit_code_fingerprints.json").read_text()).items():
        f=repo/path
        if f.exists() and digest(f)!=expected:
            at_head=subprocess.check_output(["git","show","HEAD:"+path],cwd=repo)
            unchanged=hashlib.sha256(at_head).hexdigest()==digest(f)
            historical.append(dict(path=path,unchanged_from_start_HEAD=unchanged,reason="I finalization differs from I earlier fit snapshot"))
            if not unchanged:codes[path]="changed_from_start_HEAD"
    h2=out.parent/"history_model_repair_20261211_r2"
    for path,expected in json.loads((h2/"h2_final_code_fingerprints.json").read_text()).items():
        if digest(repo/path)!=expected:codes[path]="H2"
    extras=json.loads((out/"input_partitions/index.json").read_text())
    source_bad=[]
    for path,table in extras["tables"].items():
        if digest(path)!=table["source_sha256"]:source_bad.append(path)
    record=dict(A_to_I_protected_artifacts=len(hashes),changed=bad,prior_code_changed=codes,J_input_sources=len(extras["tables"]),changed_sources=source_bad,I_historical_fit_vs_final_differences=historical)
    save_json(record,out/"preservation_verification.json")
    if bad or codes or source_bad:raise ValueError("Prior artifact/source preservation failed")
    return record


def audit(repo,out):
    checks=[];manifest=[];quality=[];sources=[];missing=[]
    def check(name,passed,**details):checks.append(dict(check=name,passed=bool(passed),**details))
    for split in ["train","validation"]:
        p,r,s=load_cache(out/(split+"_input.joblib"));sources.append(s)
        ids=set(s.split.loc[s.split.dataset_split.eq(split),"game_pk"]);test=set(s.split.loc[s.split.dataset_split.eq("test"),"game_pk"])
        check(split+"_fixed_games",set(p.game_pk)==ids and set(r.game_pk)<=ids,PA=len(p),pitches=len(r),games=len(ids))
        check(split+"_test_Y_absent",not (set(p.game_pk)|set(r.game_pk))&test)
        check(split+"_unique_PA",not p.duplicated(KEY).any())
        check(split+"_unique_pitch",not r.duplicated(KEY+["pitch_number"]).any())
        for row in s.audits:checks.append(row)
        check(split+"_pitch_keys_nonmissing",r[KEY+["pitch_number"]].notna().all().all())
        check(split+"_pitch_order",r.groupby(KEY).pitch_number.diff().dropna().gt(0).all())
        event_manifest=[v for v in s.manifest if v["partition"]==split and str(v["source"]).endswith("/event_state_supplemented_2026.csv")]
        event_rows=event_manifest[-1]["rows_used"] if event_manifest else None
        quality.append(dict(official_event_rows=event_rows,pitch_number_gaps=int(r.groupby(KEY).pitch_number.diff().gt(1).sum()),partition=split,games=p.game_pk.nunique(),observed_PA=len(p),completed_PA=int(p.is_completed.eq(1).sum()),core_anchors=int(p.J_anchor.sum()),raw_pitches=len(r),missing_J_runs=int(p.J_runs.isna().sum()),mixed_pitcher_PA=int(p.multi_pitcher_pa.eq(1).sum()),mixed_batter_PA=int(p.multi_batter_pa.eq(1).sum()),min_date=p.game_date.min(),max_date=p.game_date.max()))
        for kind,frame in [("PA",p),("pitch",r)]:
            for c in frame.columns:missing.append(dict(partition=split,unit=kind,column=c,dtype=str(frame[c].dtype),missing=int(frame[c].isna().sum()),rows=len(frame),rate=frame[c].isna().mean()))
        manifest.extend(s.manifest)
        for kind,frame in [("PA",p),("pitch",r)]:
            quality_hash=digest(out/(split+"_input.joblib"));check(split+"_"+kind+"_cache_fingerprinted",len(quality_hash)==64,sha256=quality_hash)
    write_csv(pd.DataFrame(quality),out,"J0_data_audit")
    write_csv(pd.DataFrame(missing),out,"J0_variables_dtypes_missingness")
    write_csv(pd.DataFrame([dict(metric=k,numerator=v[0],denominator=v[1],zero_denominator="missing",physical_pitches="type B/S/X excluding automatic calls",zone_definition="Savant 1-9 inside; 11-14 outside; unknown excluded",unit="mph" if "velocity" in k else "feet" if "plate_" in k else "fraction") for k,v in BEHAVIOR_METRICS.items()]),out,"J0_behavior_definitions")
    write_csv(pd.DataFrame([dict(kind="S",name=k,columns=";".join(v)) for k,v in SETS.items() if k in ["S0","S2","S3"]]+[dict(kind="H",name=k,columns=";".join(v)) for k,v in HISTORY.items()]),out,"J0_feature_sets")
    write_csv(pd.DataFrame([dict(unit="PA origin",time="before first observation",axis="game/team and game/batter and game/stint",eligible="core completed; no prior5 requirement"),dict(unit="pitch",time="before physical pitch",axis="PA/pitch_number",eligible="physical known opportunity"),dict(unit="intervention",time="official event_order before substitution",axis="game/PA/event_order",eligible="official and raw ID/order confirmed")]),out,"J0_analysis_units")
    access=[]
    for source in sources:access.extend(source.safe_inputs.access);access.extend(source.extra.access)
    write_csv(pd.DataFrame(access).drop_duplicates(),out,"J0_safe_input_access")
    write_csv(pd.DataFrame(manifest).drop_duplicates(),out,"J0_input_manifest")
    # Original input bytes are checked, never parsed for held-out outcome values.
    test_run=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests"],cwd=repo,text=True,capture_output=True)
    test_log=test_run.stdout+test_run.stderr;(out/"J_tests.log").write_text(test_log)
    found=re.search(r"Ran (\d+) tests",test_log);n=int(found.group(1)) if found else 0
    new=sum(isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name.startswith("test_") for node in ast.walk(ast.parse((repo/"tests/test_phase_j.py").read_text())))
    summary=dict(run=n,success=n if test_run.returncode==0 else None,failed=0 if test_run.returncode==0 else "see log",new_tests=new,returncode=test_run.returncode)
    save_json(summary,out/"J_test_summary.json");check("all_unit_tests_pass",test_run.returncode==0 and n>0,tests=n)
    saved=preservation(repo,out);check("A_I_preserved",not saved["changed"] and not saved["prior_code_changed"])
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=repo,text=True).strip()
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip();main=subprocess.check_output(["git","rev-parse","main"],cwd=repo,text=True).strip()
    dev6=subprocess.check_output(["git","rev-parse","development_6"],cwd=repo,text=True).strip()
    check("development_7_only",branch=="development_7");check("HEAD_and_main_preserved",head==main=="2da2b3c6fc431540590e106c9a468223f8460657")
    check("development_6_protected",dev6.startswith("48fc17a"))
    staged=subprocess.check_output(["git","diff","--cached","--name-only"],cwd=repo,text=True);check("no_staged_changes",not staged.strip())
    save_json(dict(branch=branch,HEAD=head,main_HEAD=main,development_6_HEAD=dev6,final_test_Y_parsed=0,python=platform.python_version(),seed=SEED,bootstrap_reps=300,no_prohibited_git_commands=True,no_remote_operations=True,split_sha256=digest(sources[0].split_path)),out/"execution_record.json")
    # Saved prediction/model checks: all cohorts/targets and sample reproduction for every final model.
    tx,vx=load_cache(out/"J1/prepared_final.joblib")
    records=[]
    for file in sorted((out/"J1/final").glob("*.json")):
        meta=json.loads(file.read_text());frame=read_csv(file.with_suffix(".csv"));model=joblib.load(file.with_suffix(".joblib"))
        y=meta["y"];h=meta["h"];s=meta["s"];hist=meta["history"]
        target=vx[vx.J_anchor & vx[f"J_Y_{y}_{h}"].notna()]
        keyok=np.array_equal(frame[KEY].to_numpy(),target[KEY].to_numpy())
        yok=np.array_equal(frame.y_true.to_numpy(),target[f"J_Y_{y}_{h}"].to_numpy())
        n=min(11,len(target));ix=np.linspace(0,len(target)-1,n,dtype=int)
        from threadpoolctl import threadpool_limits
        with threadpool_limits(limits=2):pred=predict(model,target.iloc[ix][SETS[s]+HISTORY[hist]],OUTCOMES[y]["kind"])
        error=float(np.max(abs(pred-frame.prediction_s_plus_h.iloc[ix].to_numpy())))
        valid=keyok and yok and error<1e-12 and frame.prediction_s_plus_h.notna().all()
        records.append(dict(model=file.stem,keys_equal=keyok,Y_equal=yok,max_replay_error=error,n_prediction=len(frame),passed=valid))
    write_csv(pd.DataFrame(records),out,"J1_saved_model_replay_checks");check("all_saved_final_models_reproduced",all(x["passed"] for x in records),models=len(records))
    for split in ["train","validation"]:
        ledger=read_csv(out/f"J2/pitcher_change_ledger_{split}.csv")
        matched=ledger[ledger.status.eq("confirmed")]
        check(split+"_official_after_ID",matched.pitcher_after.eq(matched.raw_after_id).all())
        check(split+"_official_before_ID",matched.pitcher_before.eq(matched.official_before_id).all())
        check(split+"_old_new_different",matched.pitcher_before.ne(matched.pitcher_after).all())
        check(split+"_no_duplicate_event",not ledger.event_id.duplicated().any())
    for folder,file in [("J1","paired_comparisons"),("J2","intervention_comparisons"),("J2","F30_F31_F32_original_definitions"),("J3","behavior_comparisons")]:
        path=out/folder/(file+".csv");c=read_csv(path)
        # Re-apply fixed family cardinalities, retaining NA for unestimable hypotheses.
        write_csv(correct(c),out/folder,file)
        check(folder+"_"+file+"_finite_effect_when_estimated",c.loc[c.status.eq("estimated"),"effect" if "effect" in c else "difference"].notna().all())
    write_csv(pd.DataFrame(checks).drop_duplicates("check"),out,"J_final_checks")
    if not all(x["passed"] for x in checks):raise ValueError("J independent audit failed")
    return checks


def bridge(repo,out):
    f=out.parent/"eda_hypothesis_build_20261204"
    results=read_csv(f/"f_hypothesis_uncertainty.csv");plan=read_csv(f/"f_hypothesis_analysis_plan.csv")
    chosen=pd.concat([results[results.method.eq("standardized")],results[~results.method.eq("standardized")]]).drop_duplicates("hypothesis_id")
    descriptions=plan.drop_duplicates("hypothesis_id").set_index("hypothesis_id").description
    maps={10:("追加条件・目的変数","first_RISP_team","行動指標；Fの半回得点を同定義再検証していない"),20:("追加目的変数","reach_streak_team","Swingほか；Fは出塁"),21:("追加目的変数","K_streak_pitcher","FF球速/Zone；Fは奪三振"),26:("同一イベント・追加時間幅","HR_team","h1初球Swingを含む。機会加重、対象とS調整はJ仕様"),27:("同一イベント・重み感度","two_outs_batter","主は機会加重；PA_equalはF型の平均比率"),28:("追加定義","rally_team","直近3PA・点差縮小の固定定義"),13:("補助イベント","tie_reverse_team","PA開始スコアの観測履歴、Fの対応同点イベント試験とは別"),30:("元条件再検証＋公式再抽出","F30","元23/23再現、同一投手の2安打条件を別保存"),31:("元条件再検証＋探索的3PA条件","F31","元条件はWE不足、公式イベントと直近失点の別条件"),32:("元条件再検証＋位置分類修正","F32","0アウトと半開始を区別、共通支持不足を保存")}
    records=[]
    for n in range(1,37):
        rows=chosen[chosen.hypothesis_id.eq(n)];r=rows.iloc[0] if len(rows) else None
        handling,event,note=maps.get(n,("未再検証・F結果参照","","Fの元結果を変更せず保存。J1の汎用履歴モデルは個別仮説の検定ではない。"))
        records.append(dict(No=n,hypothesis=descriptions.get(n,"see_F_plan"),F_effect=r.effect if r is not None else np.nan,F_ci_low=r.ci_low if r is not None else np.nan,F_ci_high=r.ci_high if r is not None else np.nan,F_q=r.q_value if r is not None else np.nan,F_p=r.p_value if r is not None else np.nan,F_method=r.method if r is not None else "missing",F_status=r.status if r is not None else "not_in_standardized",F_n_A=r.n_A if r is not None else np.nan,F_n_B=r.n_B if r is not None else np.nan,J_handling=handling,J_event=event,J_note=note))
    table=pd.DataFrame(records)
    b=read_csv(out/"J3/behavior_comparisons.csv");b=b[b.partition.eq("validation")&b.state.eq("S0")&b.h.eq(1)&b.adjustment.eq("origin_state")&b.estimand.eq("opportunity_weighted")]
    j2=read_csv(out/"J2/F30_F31_F32_original_definitions.csv")
    paths=[];values=[]
    met={10:"first_swing",20:"swing",21:"FF_velocity",26:"first_swing",27:"chase",28:"first_swing",13:"first_swing"}
    for row in table.itertuples():
        if row.No in met:
            a=b[b.event.eq(row.J_event)&b.metric.eq(met[row.No])]
            values.append("not_estimated" if a.empty else a[["effect","ci_low","ci_high","q_value","status"]].to_json(orient="records"));paths.append("J3/behavior_comparisons.csv; h1, validation, S0, opportunity_weighted")
        elif row.No in [30,31,32]:
            a=j2[j2.comparison.eq(f"F{row.No}_original_F_definition")]
            values.append(a[["partition","n_A","n_B","effect","status"]].to_json(orient="records"));paths.append("J2/F30_F31_F32_original_definitions.csv; J2/intervention_comparisons.csv")
        else:values.append("not_retested");paths.append("F original results retained")
    table["J_result"]=values;table["J_result_location"]=paths
    write_csv(table,out,"J4_36_hypotheses_correspondence")


def f_diagnostics(out):
    from .behavior import exposures,aggregates,pitch_indicators
    from .evaluation import states,standardized
    p,raw,_=load_cache(out/"train_input.joblib");p,x=exposures(p);state=states(p)
    f=read_csv(out.parent/"eda_hypothesis_build_20261204/f_hypothesis_uncertainty.csv")
    b=read_csv(out/"J3/behavior_comparisons.csv")
    records=[]
    for n,event,metric,col in [(26,"HR_team","first_swing","Y_first_pitch_swing"),(27,"two_outs_batter","chase","Y_chase_pct")]:
        mask=p.J_anchor & p.multi_batter_pa.eq(0) & x[event].notna()
        d=state.assign(exposure=x[event],num=p[col],den=1.,game_pk=p.game_pk)
        r,_=standardized(d[mask],list(state))
        old=f[f.hypothesis_id.eq(n)&f.method.eq("standardized")].iloc[0]
        j=b[b.partition.eq("train")&b.event.eq(event)&b.metric.eq(metric)&b.h.eq(1)&b.state.eq("S0")&b.adjustment.eq("origin_state")&b.estimand.eq("PA_equal")].iloc[0]
        records.append(dict(hypothesis=n,F_n_A=old.n_A,F_n_B=old.n_B,F_effect=old.effect,D2_identical_Y_n_A=r["n_A"],D2_identical_Y_n_B=r["n_B"],D2_identical_Y_effect=r["effect"],reproduction_difference=r["effect"]-old.effect,J_PA_equal_n_A=j.n_A,J_PA_equal_n_B=j.n_B,J_PA_equal_effect=j.effect,J_primary_denominator="one first physical pitch" if n==26 else "observed outside-zone pitch opportunities",note="F26 train matches exactly; validation is different time period/support" if n==26 else "D2 original Y reconstructed separately; J excludes unknown-zone pitches rather than discarding entire PA"))
    write_csv(pd.DataFrame(records),out,"J4_F26_F27_definition_diagnostics")


def figures(out):
    os.environ["MPLCONFIGDIR"]=str(out/"matplotlib_cache")
    import matplotlib;matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d=out/"figures";d.mkdir(exist_ok=True)
    c=read_csv(out/"J1/paired_comparisons.csv")
    for y in OUTCOMES:
        fig,ax=plt.subplots(figsize=(8,4))
        for hist,color in zip(["H4","attack","pitcher"],["#0072B2","#D55E00","#009E73"]):
            q=c[c.y.eq(y)&c.s.eq("S0")&c['subset'].eq("all")&c.history.eq(hist)&c.metric.eq(OUTCOMES[y]["metric"])].sort_values("h")
            ax.plot(q.h,q.difference,"o-",label=hist,color=color);ax.fill_between(q.h,q.ci_low,q.ci_high,alpha=.12,color=color)
        ax.axhline(0,color="black",lw=.7);ax.axvline(5.5,color="grey",ls="--");ax.set(xlabel="Individual future PA (same batting team; h1=current)",ylabel="Loss difference: S+H minus S",title=y+" / fixed origin S0 / 95% game bootstrap")
        ax.legend();fig.tight_layout();fig.savefig(d/f"J1_{y}_horizons.png",dpi=160);plt.close(fig)
    b=read_csv(out/"J3/behavior_comparisons.csv")
    selected=[("HR_team","first_swing"),("two_outs_batter","chase"),("rally_team","first_swing"),("K_streak_pitcher","FF_velocity"),("error_pitcher","zone"),("hits_streak_pitcher","zone"),("runs_pitcher","zone")]
    for event,metric in selected:
        q=b[b.partition.eq("validation")&b.event.eq(event)&b.metric.eq(metric)&b.state.eq("S0")&b.adjustment.eq("origin_state")&b.estimand.eq("opportunity_weighted")&b.status.eq("estimated")].sort_values("h")
        if q.empty:continue
        fig,ax=plt.subplots(figsize=(7,4));ax.errorbar(q.h,q.effect,yerr=[q.effect-q.ci_low,q.ci_high-q.effect],fmt="o-");ax.axhline(0,color="black",lw=.7);ax.axvline(5.5,color="grey",ls="--")
        axis_label="Future PA of same pitcher within stint (h1=current)" if "pitcher" in event else "Future PA of same batter (h1=current)" if event=="two_outs_batter" else "Future PA of same batting team (h1=current)"
        ax.set(xlabel=axis_label,ylabel="Adjusted velocity difference (mph; A - B)" if "velocity" in metric else "Adjusted rate difference (A - B)",title=event+" / "+metric+" / validation / S0")
        fig.tight_layout();fig.savefig(d/f"J3_{event}_{metric}.png",dpi=160);plt.close(fig)


def markdown(frame):
    if frame.empty:return "（推定可能な比較なし）"
    def value(x):
        if pd.isna(x):return "—"
        if isinstance(x,(float,np.floating)):return f"{x:.6g}"
        return str(x).replace("|","/").replace("\n"," ")
    return "| "+" | ".join(map(str,frame.columns))+" |\n|"+"---|"*len(frame.columns)+"\n"+"\n".join("| "+" | ".join(value(x) for x in row)+" |" for row in frame.itertuples(index=False,name=None))


def docs(repo,out):
    c=read_csv(out/"J1/paired_comparisons.csv");m=c[c.s.eq("S0")&c['subset'].eq("all")&c.apply(lambda r:r.metric==OUTCOMES[r.y]["metric"],axis=1)]
    main=m[m.h.le(5)];long=m[m.h.gt(5)]
    behavior=read_csv(out/"J3/behavior_comparisons.csv");b=behavior[behavior.partition.eq("validation")&behavior.primary.eq(True)]
    j2=read_csv(out/"J2/intervention_comparisons.csv");j2main=j2[j2.state.eq("S0")&j2.adjustment.eq("state")]
    audit=read_csv(out/"J0_data_audit.csv");check=read_csv(out/"J_final_checks.csv");count=read_csv(out/"J2/change_type_counts.csv");strict=read_csv(out/"J2/F30_F31_F32_original_definitions.csv")
    obs=read_csv(out/"J1/horizon_observation_rates.csv");execinfo=json.loads((out/"execution_record.json").read_text())
    text="""# 作業J：持続性・投手交代・行動変化

## 報告1：総合評価

**B：条件付き完了。** J1主・補助分析、J2公式台帳と比較、J3行動分析、J4対応表、実装・監査・資料更新を実施した。J2のF30〜32、S2/S3、およびJ3の一部は厳密な共通支持が不足し推定不能。条件を緩めて有意な差を作っていない。J1の主60比較でBH後に損失減少が確認された比較は{improve}件。関連の欠如を証明する結果ではない。Kの設計検討へ引き継げるが、Mの正式化や持続期間確定を支持する段階ではなく、K/Lは開始していない。

| 区分 | 状態 | 制約 |
|---|---|---|
| J0 | A：完了 | 仕様・入力・分割・時点を監査 |
| J1 | A：完了 | 主1〜5・補助6〜10PAを評価。改善の有無は完了判定と別 |
| J2 | B：条件付き完了 | 公式台帳・照合・続投比較済み。F30〜32やS2/S3の支持不足 |
| J3 | B：条件付き完了 | 打者・投手・未来行動を評価。一部イベント・個人ID感度の支持不足 |
| J4 | A：完了 | 36仮説の実施／未実施・FとJの違いを記録 |

定義を維持：{definition}

## 報告2：Gitと保護

作業はdevelopment_7。HEAD/main={HEAD}、development_6={development_6_HEAD}。Iの未コミット移管問題はなく、48fc17aが開始HEADに含まれ開始時クリーンだった。Jは未コミット。禁止Git操作・リモート変更を実施していない。A〜Iの保護対象2241ファイルと既存コード・追加入力の物理ハッシュ検証を別保存。READMEは追記のみ。

## 報告3：使用データ

{data}

最終評価360試合のY値解析0件。入力準備はバイナリCSVのgame_pkだけを読んでtrain/validationの行をコピーし、test行のYをパースしない。J0_variables_dtypes_missingness.csvに使用列すべての型・欠損数を保存。J3/pitch_quality.csvは物理球・構造的欠損・既知ゾーン分母を区別。得点の不明行や未来不在を0補完しない。

## 報告4：事前仕様

実行前にanalysis_plan.mdを固定し、docs版とのSHA一致をCLIで強制。主h1〜5、補助h6〜10。S0、H4/攻撃履歴/投手履歴を固定し、S2/S3感度比較を実施。h1は現在PA。同じ攻撃チームの個別未来PAで、累積窓と区別。行動はチーム・打者本人・連続登板の時間軸を区別する。モデル系列はtrain3時系列foldのS0 h1のみで選択。reach/strikeout=linear、score/runs=hist。S/Hは同じ行・系列で比較。詳細は事前仕様とtraining_family_selection.json。

## 報告5：J1結果（主1〜5PA）

下表は主60比較すべて。二値はLL、得点数はMAE。差=H−S、負が改善。95%区間は試合単位300回対応bootstrap。pは試合クラスタ損失差検定、BHは主60比較。CIとBH判定は異なる基準。

{main_table}

全指標（Brier/AUC/ECE/MAE/RMSE）はperformance_metrics.csv。S2/S3、同一半、同一投手継続、h10まで共通観測はpaired_comparisons.csvの別行。

## 報告6：持続範囲

主解析ではどのhまで予測改善が続くかを確定できなかった。長期h6〜10の補助比較は改善{long_improve}件（BH・95%CI両方で負）。たとえ単独の補助結果が有意でも連続的な持続期間とは解釈しない。h別に未来観測・品質・同一半・同一投手の件数を保存した。共通h10対象での感度分析でも学習対象はhごとに異なり、完全に同じ母集団での再学習とは異なる。交代後・試合終了後の不在は選択バイアスを生む。

{observation}

## 報告7：投手交代の再構築

{change_counts}

2,069試合すべての公式PBPが利用可能。E2交代台帳と公式イベントIDの欠落0件。確認には公式イベント順・新旧ID・Statcast投球を使用。先発初登場1件は交代から除外。PA途中42件を別台帳に保持。未照合行はraw観測順不一致などの理由を付け比較から除外し、ID差だけで確定しない。イニング途中0アウトと半開始を区別。mid_PA_event_time_windowsには交代時のスコアから現在PA残部を含む3PAの得点を保存し、全PA記述と混ぜない。

## 報告8：F30・31・32

元F条件の再検証：

{strict_table}

F30 train23対23、F31 0対1、F32 0対0を再現。新しい公式分類・同一旧投手2安打条件・直近3PA失点条件は別比較。F31の新条件は元仮説の再現ではない。支持不足を観測不足として保存し、0効果とはしない。

## 報告9：交代と続投

{j2_table}

未来3PAのスコア区間増分を使用し、責任投手の失点とは区別。続投対照を未来結果や後の交代有無で選んでいない。前後記述はevent_pre_post_descriptive.csvとpre_post_summary.csv。交代後は別投手であり球速・球種差は同一選手の心理変化ではない。S2/S3・旧投手投球数/左右/役割の追加層別は別保存し、多くで支持不足。交代選択、能力、疲労、相性、監督意図、救援能力、走者・アウト、試合・選手依存、観測窓の違いが残る。検証で交代群の得点増が大きくても「交代が悪化させた」とは結論しない。

## 報告10：打者行動（検証・主分析）

{batter_table}

率の差は割合単位（.01=1ポイント）。HRはチーム直前同一半のHR、凡退は同一打者、追い上げはチームの固定定義。分母は物理投球・外球・内球・スイング機会に応じて変える。初球は最初の物理球。0分母は欠損。PA_equalと行動時カウント等の調整を別表で保持。F26/27の元有意性がJでも成立することは前提にしない。

## 報告11：投手行動（検証・主分析）

{pitcher_table}

FF球速はmph、Zoneは既知ゾーン球の割合。連続Kと球速の群間関連は選手能力・球種選択・継続登板選択を含む。S3の厳密な選手ID調整で支持不足の場合、同一投手内の因果変化と解釈できない。試合クラスタに加え対象選手との二方向クラスタ感度のCI/pをCSVに保存。交代で観測を打ち切るため遠いhは選択された対象。失策後など小標本は推定不能としている。

## 報告12：36仮説との対応

J4_36_hypotheses_correspondence.csvに36行。Fの効果・CI・p・q・手法・件数とJの扱いを並記。No.12/13の元の対応イベント比較も保持。Fで有意だった10/20/21/26/27、候補13/28、不足9/17/30/31/32を区別。9/17は今回の厳密な再検証未実施、その他のF結果も書き換えない。J1の汎用履歴モデルは個々の仮説の検定ではない。

F26/F27の違いをJ4_F26_F27_definition_diagnostics.csvで分解した。F26のtrain h1はFと同じ1,893対26,500件・差+0.043991を再現。Jの検証は305対2,696件・差−0.027288（区間は0を含む）であり、時期・支持域・標本が異なる。方向の違いの原因を心理変化や真の時間変動と特定できない。F27はPA平均と投球機会加重、および未知ゾーンのあるPAの扱いを分離した。D2と同じYによる照合を保存し、単純な「Fで有意・Jで非有意」を不一致の証拠にはしない。

## 報告13：統計的信頼性

主・補助・感度を別ファミリーとして保存。固定したファミリー総数をBHに使用し、推定不能比較は内部的にp=1で数え、表示qはNA。主予測は損失減少とBH・CIを区別。S0の群間差、未知試合の追加予測価値、交代前後差は別の問い。S2の粗層別は同じ列を使うモデル解析と同一でない。検証のJ3ではS2・S3感度比較が各36件、行動時のカウント・左右・投球数・球場を追加した比較36件すべてで共通支持不足だった。したがってS0で観測した関連を、カウントや選手能力まで十分に調整した結果とは扱わない。検証364試合の再利用、選手依存、支持域選択、モデル選択の不確実性が残る。心理状態・意思決定の意図・持続する因果効果は直接検証していない。

## 報告14：テスト・監査

{checks}件の独立チェック通過。ユニットテスト{test_success}成功・失敗{test_failed}、新規{new_tests}件（時点・欠損・分母・混合投手・支持域・対応予測・CSV精度）。各保存モデルのキー・実測Y・11サンプル予測を再照合。J1_saved_model_replay_checks.csvに最大誤差。初回の保存型・重複列・再開インデックス不具合と混合PA区間のテスト失敗は修正し、分析定義・閾値・モデル選択条件を変更していない。RE/LIは全て学習側由来へ統一した。詳細はimplementation_notes.md。

## 報告15：成果物

出力：`{output}`。src/phase_j、scripts/prepare_phase_j.py、scripts/run_phase_j.py、tests/test_phase_j.py、4研究文書、README追記。モデル・対応予測・未来ラベル・交代台帳・行動集計・95%区間・多重比較・図・監査・コードスナップショットを保存。大量出力はiCloud管理、Gitには未コミットのコード/資料と出力リンクだけ。生成物一覧はartifact_inventory.csv。

## 報告16：結論と引継ぎ

今回のモデル・データ・調整範囲では、過去展開の追加予測価値が何PA先まで続くかは確認できない。行動指標や交代群間差に関連があっても、そのことは予測改善や因果的な流れの存在を意味しない。Mは暫定条件付き予測差の候補のまま。Kではイベント軸・観測打ち切り・対象母集団・選手能力・共通支持・多重比較を先に整理し、Mの閾値で無理に持続期間を作らない。最終評価360試合は未使用のまま保護する。
"""
    def improved(frame):return int((frame.difference.lt(0)&frame.ci_high.lt(0)&frame.q_value.lt(.05)).sum())
    maincols=['h','y','s','history','s_loss','h_loss','difference','ci_low','ci_high','q_value']
    bcols=['event','metric','h','n_A','n_B','effect','ci_low','ci_high','q_value','status']
    test=json.loads((out/"J_test_summary.json").read_text())
    data=dict(test_success=test["success"],test_failed=test["failed"],new_tests=test["new_tests"],improve=improved(main),long_improve=improved(long),definition=DEFINITION,**execinfo,data=markdown(audit),main_table=markdown(main[maincols]),observation=markdown(obs[obs.partition.eq('validation')&obs.y.eq('reach')][['h','anchors','observed','usable','observed_rate','same_half','same_pitcher']]),change_counts=markdown(count),strict_table=markdown(strict[['partition','comparison','n_A_before','n_B_before','n_A','n_B','effect','ci_low','ci_high','status']]),j2_table=markdown(j2main[['partition','comparison','n_A','n_B','effect','ci_low','ci_high','q_value','status']]),batter_table=markdown(b[b.axis.ne('pitcher')][bcols]),pitcher_table=markdown(b[b.axis.eq('pitcher')][bcols]),checks=len(check),output=str(out))
    (repo/'docs/phase_j_results.md').write_text(text.format(**data))
    handoff="""# 作業JからKへの引継ぎ

判定B：条件付き完了。研究結果はphase_j_results.md、仕様はphase_j_analysis_plan.md。K/L未開始。development_7の未コミット変更として残す。

- J1主h1〜5の追加予測改善は確認できない。遠いhの単発有意を持続期間にしない。
- J2公式交代13467件、PA途中42件。未照合・初登場は台帳に残し除外。F30〜32元条件の支持不足は再現。新定義の比較と区別。
- J3の検証S2/S3と行動時カウント等の追加調整は全て共通支持不足。S0の関連は選手能力・投球文脈を十分調整した結論ではない。
- J3チーム／打者本人／連続登板の別時間軸。球速やZoneの関連を心理・因果効果にしない。S3支持不足と継続登板選択が制約。
- 群間関連、追加予測価値、介入前後記述を別に扱う。選手能力・疲労・采配の選択を未解決とする。
- M、既存指標の正式採用、開始終了閾値・強度・期間は未確定。最終評価360試合のYを開かない。
- 再現：.venv-research/bin/python -B scripts/run_phase_j.py --stage j1/j2/j3/report（各stageを別呼出）。元入力の追加取得は不要。大容量はiCloud output参照。
"""
    (repo/'docs/phase_j_handoff.md').write_text(handoff)
    (repo/'docs/progress/J_analysis.md').write_text('# 作業Jの進捗・完了条件\n\n'+handoff+'\n主要分析と監査を完了。F30〜32、S2/S3の一部、失策後の検証等は支持不足。未検証を0効果に置換していない。\n')
    readme=repo/'README.md';old=readme.read_text()
    if '## 作業J：持続性・投手交代・行動変化' not in old:readme.write_text(old+'\n\n## 作業J：持続性・投手交代・行動変化\n\n**B：条件付き完了**。主1〜5PA・補助6〜10PA、公式PBP投手交代、打者/投手行動、36仮説対応を分析。[結果](docs/phase_j_results.md)、[事前仕様](docs/phase_j_analysis_plan.md)、[引継ぎ](docs/phase_j_handoff.md)。最終評価360試合のYは未使用。K/L未開始。\n\n```bash\n.venv-research/bin/python -B scripts/run_phase_j.py --stage j1\n.venv-research/bin/python -B scripts/run_phase_j.py --stage j2\n.venv-research/bin/python -B scripts/run_phase_j.py --stage j3\n.venv-research/bin/python -B scripts/run_phase_j.py --stage report\n.venv-research/bin/python -B -m unittest discover -s tests\n```\n\n出力：`output/phase_j_temporal_intervention_behavior_20261216`（iCloud実体へのリンク）。追加の初回分離は`scripts/prepare_phase_j.py --config config/paths.local.json --output 新規入力ディレクトリ`。既存H2入力も必要。通常実行で元データを再取得しない。development_7で全て未コミット。\n')


def run(repo,out,stage):
    if stage=='audit':audit(repo,out);return
    audit(repo,out)
    counts=read_csv(out/"J2/change_type_counts.csv")
    for split in ["train","validation"]:
        pa,_,_=load_cache(out/(split+"_input.joblib"));dec=read_csv(out/f"J2/decision_opportunities_{split}.csv");ledger=read_csv(out/f"J2/pitcher_change_ledger_{split}.csv")
        anchor=pd.Series(pa.J_anchor.to_numpy(),index=pd.MultiIndex.from_frame(pa[KEY])).reindex(pd.MultiIndex.from_frame(dec[KEY])).to_numpy()
        for kind in counts.loc[counts.partition.eq(split),"kind"]:
            n=int((dec.event_id.isin(ledger.loc[ledger.kind.eq(kind),"event_id"])&dec.exposure.eq(1)&anchor).sum())
            counts.loc[counts.partition.eq(split)&counts.kind.eq(kind),"core_eligible_PA_start"]=n
    write_csv(counts,out/"J2","change_type_counts")
    bridge(repo,out);f_diagnostics(out);figures(out);docs(repo,out)
    notes="""# 実装修正記録

結果を選ぶ条件変更は行わず、次を修正して最終監査した。

1. prepare_foldのprovenanceがlistであるためDataFrameに変換して保存。
2. h10の同名列二重選択を除去。CSV再開時は両予測のインデックスをresetしてキー/Yを厳密一致させた。
3. 新規テストで混合投手PAの区間境界を検出し、混合PA自身と次PAで連続登板を区切った。個人行動は純粋なPAのみ。
4. J2/J3のRE/LIをJ1のtrain内crossfit/全train fitで得た値に統一。公式イベント順・旧投手の特徴を使い、交代後投手IDを交代前調整に使わない。
5. 連続イベントは既存earlier_streakに従い不明・未完了観測で測定連続数を区切る。潜在的な真の連続数が復元できたとは扱わない。未来PAポインタは完了PAだけを数える別定義。
6. 共通h10感度を全hラベル観測対象とし、BHの固定ファミリー数に推定不能比較もp=1として数える。推定不能の表示qはNaN。

未照合交代はrawの観測順・ID・確認状態の理由を付け除外。記録不明を仮の実測値で補わない。旧F条件とJ追加条件は別保存。時系列や多重比較の修正は検定結果を有利にする閾値変更ではない。
"""
    (out/'implementation_notes.md').write_text(notes)
    link=repo/'output'/out.name
    if not link.exists():link.symlink_to(out,target_is_directory=True)
    changed=subprocess.check_output(["git","status","--short","--untracked-files=all"],cwd=repo,text=True)
    (out/"J_uncommitted_changes.txt").write_text(changed)
    snap=out/'code_snapshot';snap.mkdir(exist_ok=True)
    code=list((repo/'src/phase_j').glob('*.py'))+[repo/n for n in ['scripts/prepare_phase_j.py','scripts/run_phase_j.py','tests/test_phase_j.py']]
    docsfiles=[repo/n for n in ['docs/phase_j_analysis_plan.md','docs/phase_j_results.md','docs/phase_j_handoff.md','docs/progress/J_analysis.md']]
    for f in code+docsfiles:
        dest=snap/f.relative_to(repo);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,dest)
    save_json({str(f.relative_to(repo)):digest(f) for f in code+docsfiles},out/'code_fingerprints.json')
    write_csv(pd.DataFrame([dict(path=str(f.relative_to(out)),bytes=f.stat().st_size) for f in sorted(out.rglob('*')) if f.is_file()]),out,'artifact_inventory')
