"""Build the H2 research record from completed, verified outputs; no model fitting."""
import argparse,json,os,sys,subprocess,hashlib,shutil,platform
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import write_csv,digest
from baseline_models.design import KEY,OUTCOMES
from history_models.design import HSETS
from history_models.data import HistorySource
from history_models.run import population
from history_models.missingness import reasons
from history_models.repair import compare_saved_H


def md(q):
    def value(x):
        if pd.isna(x):return "—"
        if isinstance(x,(float,np.floating)):return f"{x:.6f}"
        return str(x).replace("|","/").replace("\n"," ")
    return "| "+" | ".join(q.columns)+" |\n|"+"|".join(["---"]*len(q.columns))+"|\n"+"\n".join("| "+" | ".join(value(x) for x in row)+" |" for row in q.itertuples(index=False,name=None))+"\n"


def build(root,out,safe):
    repo=Path(__file__).resolve().parents[1]
    for name,count in [("h2_validation_checks.csv",777),("h2_independent_feature_checks.csv",295),("h_independent_validation.csv",126)]:
        q=pd.read_csv(out/name)
        if len(q)!=count or not q.passed.all():raise ValueError("Required audits incomplete: "+name)
    log=(out/"h2_tests.log").read_text()
    if "Ran 62 tests" not in log or not log.rstrip().endswith("OK"):raise ValueError("Final tests not successful")
    preserved=json.loads((out/"h2_preservation_verification.json").read_text())
    if not preserved["passed"]:raise ValueError("Previous artifacts changed")
    previous=Path(json.loads((out/"h2_plan_frozen.json").read_text())["previous"])
    old=pd.read_csv(previous/"h_summary.csv");new=pd.read_csv(out/"h_summary.csv")
    oldsel=json.loads((previous/"h_selection_frozen.json").read_text())["selected"]
    newsel=json.loads((out/"h_selection_frozen.json").read_text())["selected"]
    # Validate saved fixed-spec comparison after the report-only refactoring.
    before_hash=digest(out/"h2_H_before_after_fixed_spec.csv")
    compare_saved_H(previous,out,newsel)
    if digest(out/"h2_H_before_after_fixed_spec.csv")!=before_hash:raise ValueError("Comparison changed on report-only refactoring")
    s=HistorySource(root);s.validation_open=True
    quality=[];impact=[];semantics=[]
    definitions={"h_error_1":("直前完了PAの失策出塁","直前の確認済み結果が失策出塁以外","先行PAなし／結果不明"),
      "h_bunt_1":("直前完了PAの犠牲バント","直前結果が犠牲バント以外","先行PAなし／結果不明"),
      "h_cs_prior_interval":("同一攻撃チームの先行観測PA区間の盗塁死","公式記録と照合で未発生を確認","先行区間なし／PBP・ID・時点不明"),
      "h_wp_prior_interval":("同区間の暴投","公式記録と照合で未発生を確認","先行区間なし／PBP・ID・時点不明"),
      "h_pitch_change_prior":("先行観測PAで検知した投手ID交代","当該観測間に交代を検知しない","先行観測なし"),
      "h_pitch_change_mid_half_prior":("先行観測PAで検知した半回途中交代","当該種別の交代を検知しない","先行観測なし"),
      "h_pitcher_last_error":("同一投手の先行PAの失策出塁","先行結果が失策出塁以外","同一投手の先行PAなし／結果不明"),
      "h_age_pitch_change":("観測先行交代からの完了PA経過数","直前に交代を観測した","観測された先行交代なし。実際の未発生の保証ではない")}
    for split in ("train","validation"):
        p=s.inputs(split);population(s,p,split)
        q=p[KEY+HSETS["H4"]+["common_Y2","common_Y4"]].copy()
        for c in HSETS["H4"]:
            q[c+"_reason"]=reasons(p,c).where(p[c].isna(),np.where(p[c].eq(0),"observed_zero","observed_value"))
            if c in ("h_cs_prior_interval","h_wp_prior_interval"):
                q[c+"_reason"]=p["h_cs_reason" if "_cs_" in c else "h_wp_reason"]
            for y in ("Y2","Y4"):
                t=p[p["common_"+y]];o=t["old_"+c] if "old_"+c in t else t[c]
                d,z,m=definitions[c]
                semantics.append(dict(partition=split,y_name=y,feature=c,definition=d,zero_meaning=z,missing_meaning=m,n=len(t),old_missing=int(o.isna().sum()),new_missing=int(t[c].isna().sum()),processing="primary: fold median + missing indicator; cause indicators auxiliary C only"))
        q["missing_H4_count"]=p[HSETS["H4"]].isna().sum(axis=1)
        write_csv(q,out,"h2_h4_pa_quality_"+split)
        a=pd.read_csv(out/("h2_repaired_features_"+split+".csv"))
        mask=pd.Series(False,index=a.index)
        for c in ("h_cs_prior_interval","h_wp_prior_interval"):
            mask |= ~(a[c].eq(a["old_"+c])|(a[c].isna()&a["old_"+c].isna()))
        impact.append(dict(partition=split,n=len(a),changed_PA=int(mask.sum()),changed_games=a.loc[mask,"game_pk"].nunique()))
    write_csv(pd.DataFrame(semantics),out,"h2_feature_semantics")
    write_csv(pd.DataFrame(impact),out,"h2_changed_PA_union")
    cov=pd.read_csv(out/"h2_pbp_availability.csv")
    coverage=[]
    for split,t in cov.groupby("partition"):
        coverage.append(dict(partition=split,games=len(t),old_available=int(t.kind.eq("feed").sum()),new_available=int(t.available.sum()),reused_old_PBP=int((t.kind.eq("boxscore")&t.available).sum()),unknown=int((~t.available).sum())))
    coverage=pd.DataFrame(coverage);write_csv(coverage,out,"h2_pbp_before_after")
    comparison=[];selection=[]
    for y,d in OUTCOMES.items():
        metric="mae" if d["kind"]=="count" else "log_loss"
        a=old[(old.y_name==y)&(old.metric==metric)].iloc[0];b=new[(new.y_name==y)&(new.metric==metric)].iloc[0]
        comparison.append(dict(Y=y,n_train=int(b.n_train),n_validation=int(b.n_validation),old_S=a.G_refit,old_H=a.H,new_S=b.G_refit,new_H=b.H,delta=b.delta,CI_low=b.ci_low,CI_high=b.ci_high))
        a,b=oldsel[y]["selected"],newsel[y]["selected"]
        selection.append(dict(Y=y,old_S=a["s"],old_H=a["h"],old_model=a["family"],new_S=b["s"],new_H=b["h"],new_model=b["family"],reason="same fixed CV rule; selected specification unchanged" if a==b else "changed by fixed forward-CV rule"))
    comparison=pd.DataFrame(comparison);selection=pd.DataFrame(selection)
    write_csv(comparison,out,"h2_main_before_after");write_csv(selection,out,"h2_selection_before_after")
    sens=pd.read_csv(out/"h2_h4_sensitivity.csv");a=new[new.y_name.isin(["Y2","Y4"])&new.metric.eq("log_loss")]
    extra=[]
    for row in a.itertuples():extra.append(dict(y_name=row.y_name,condition="A",n_train=row.n_train,n_validation=row.n_validation,train_games=1705,validation_games=364,s_loss=row.G_refit,h_loss=row.H,difference=row.delta,ci_low=row.ci_low,ci_high=row.ci_high))
    sens=pd.concat([pd.DataFrame(extra),sens[sens.metric.eq("log_loss")]],ignore_index=True).sort_values(["y_name","condition"])
    write_csv(sens,out,"h2_h4_sensitivity_main_table")
    allmetrics=pd.read_csv(out/"h_g_vs_h_validation_comparison.csv")
    same=allmetrics[allmetrics.y_name.isin(["Y2","Y4"])&allmetrics.h.isin(["H4","H5"])&allmetrics.s.eq("S0")&allmetrics.cohort.eq("common")&allmetrics.tune.eq("base")&allmetrics.metric.eq("log_loss")]
    same=same[["y_name","h","family","s_loss","h_loss","difference","ci_low","ci_high"]]
    write_csv(same,out,"h2_same_H_model_comparison")
    jobs=pd.read_csv(out/"h2_experiment_impact.csv");counts=jobs.groupby(["fold","action"]).size().rename("models").reset_index()
    full=pd.concat([pd.read_csv(out/("h2_feature_comparison_"+split+".csv")) for split in ("train","validation")],ignore_index=True)
    changed=full[full.changed.gt(0)]
    missing=pd.DataFrame(semantics);missing=missing[missing.y_name.eq("Y4")][["partition","feature","n","old_missing","new_missing","missing_meaning"]]
    olddocs=out/"original_document_versions";olddocs.mkdir(exist_ok=True)
    for n in ("phase_h_results.md","phase_h_handoff.md"):
        target=olddocs/n
        if not target.exists():shutil.copyfile(repo/"docs"/n,target)
    git=lambda *args:subprocess.check_output(["git",*args],cwd=repo,text=True).strip()
    if git("branch","--show-current")!="development_5":raise ValueError("Wrong work branch")
    if git("diff","--cached","--name-only"):raise ValueError("Unexpected staged changes")
    # Record every relevant source, including reused G helpers and H2 finalization.
    code=[* (repo/"src/baseline_models").glob("*.py"),*(repo/"src/history_models").glob("*.py"),*(repo/"scripts").glob("*h2*.py"),repo/"scripts/prepare_h2_inputs.py",repo/"tests/test_phase_h2.py",repo/"tests/test_phase_g.py"]
    snapshot=out/"code_snapshot";snapshot.mkdir(exist_ok=True)
    hashes={}
    for p in dict.fromkeys(code):
        rel=p.relative_to(repo);target=snapshot/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target);hashes[str(rel)]=digest(p)
    (out/"h2_final_code_fingerprints.json").write_text(json.dumps(hashes,indent=2))
    initial=json.loads((out/"h_run_spec.json").read_text())["analysis_code"]
    changes=[dict(file=n,initial_sha=v,final_sha=digest(repo/"src/history_models"/n),changed=v!=digest(repo/"src/history_models"/n)) for n,v in initial.items()]
    write_csv(pd.DataFrame(changes),out,"h2_fit_vs_finalization_code")
    env=dict(python=platform.python_version(),branch=git("branch","--show-current"),HEAD=git("rev-parse","HEAD"),main_HEAD=git("rev-parse","main"),tests=62,failed_tests=0,skipped_tests=0,
        audits=dict(pipeline_H2=777,independent_features=295,independent_predictions=126),old_artifacts_verified=preserved["files"],final_test_Y_value_parses=0,
        model_counts=dict(grid_refit=42,grid_reuse=85,grid_unperformed=0,sensitivity_new=12,independent_clean_fit_checks=4),safe_input_root=str(safe),output=str(out),
        execution_notes=["First model attempt stopped for wrong relative PBP base; it had entered validation; invalid results never adopted/reused. Input partitioning itself remains valid.","Final report aggregation missing joblib import fixed; resumed without model refits; serialized-comparison regression test added.","One independent verifier started before outputs complete; fail-fast prerequisite added and final completed outputs passed."],
        result="H2 A: repair/reevaluation complete; H remains conditionally interpretable, no stable primary predictive gain; I not started")
    (out/"h2_execution_record.json").write_text(json.dumps(env,indent=2))
    # No data values from the test partition are read for this integrity comparison.
    raw_audit=json.loads((repo/"data/research_pa_2026_build/audit_metrics.json").read_text())
    raw_hash=digest(Path(raw_audit["input_path"]))
    (out/"h2_raw_integrity.json").write_text(json.dumps(dict(matches_saved_original=raw_hash==raw_audit["input_sha256"],sha256=raw_hash,method="byte fingerprint only; no Y value parsing"),indent=2))
    if raw_hash!=raw_audit["input_sha256"]:raise ValueError("Raw differs from original audit")
    status=subprocess.check_output(["git","status","--porcelain","--untracked-files=all"],cwd=repo,text=True)
    changed_files=[line[3:] for line in status.splitlines()]
    # These three reports and README/referrals are created immediately below.
    expected=["docs/phase_h2_results.md","docs/phase_h2_handoff.md","docs/progress/H2_repair.md","README.md","docs/phase_h_results.md","docs/phase_h_handoff.md"]
    files=pd.DataFrame(dict(file=sorted(set(changed_files+expected))))
    write_csv(files,out,"h2_changed_files")
    report=f"""# 作業H2：実装修正・影響範囲・再評価報告

## 報告1：総合評価

**H2はA：修正工程完了。**P0の2問題、欠損理由誤分類、H4感度分析、影響確認、必要な再学習・再利用、再発防止テスト、引継ぎを実施した。予測改善は完了条件にしていない。研究としてのHの解釈条件は残り、主要得点予測の安定した上乗せは確認できない。作業Iに利用できる修正版を保存したが、Iは開始していない。

## 報告2：環境・Git

対象：`{repo}`。開始・終了ブランチはdevelopment_5、開始HEADと現在HEADは`{env['HEAD']}`、mainは`{env['main_HEAD']}`。開始時は変更なし。終了時は本報告の全変更を未コミットで残した。開始時からorigin/development_5を追跡していたが、git add/commit/push/fetch/pull/PR等は一切行っていない。mainと他ブランチの参照・内容は変更していない。

## 報告3：修正内容・ファイル

- R1：`baseline_models/safe_input.py`と`Source.read`。混在CSVへの通常解析を廃止し、分割検証済み専用入力を必須化。未知ID、未登録ファイル、分割不一致、改変、test指定で停止。
- R2：`history_models/official.py`、`HistorySource.inputs`。取得kindではなく実ファイル・ハッシュ・JSON構造・PA・イベントID/順序・E2照合で判断。相対パスはE2基準で解決。元manifestは変更していない。
- R3：`missingness.reasons`とreporting。盗塁死・暴投を完全一致で分類し、WPA/RE24/WEは必要窓長別に区別。
- R4：`repair.py`。主比較の中央値補完を維持し、原因区分・H4全8列完全ケースを別枠で評価。
- グリッド、S/Y、固定分割、候補、選択規則、seed、300回試合bootstrapは維持。影響のないモデルは保存物を再利用。

変更ファイル全一覧：

{md(files)}

## 報告4：最終評価Yの保護

修正前は全試合CSVをpandasで解析してからフィルタした。修正後は、明示的準備段階で物理バイト列を読み、CSVの境界を走査してgame_pkだけを判定し、許可行を元のバイト列のまま専用CSVへコピーする。test行のYを文字列や数値として復号・解釈せず、test出力も作らない。通常G/H/H2のSourceはこの封印入力のみを解析する。元CSVへフォールバックしない。

保証：最終360試合のYを分析DataFrame・特徴量生成・指標推定・前処理・学習・選択・校正・性能評価・可視化へ渡していない。合成の非UTF-8 testペイロード、改変された封印ファイル、未知ID、test指定等で再発防止を確認した。分離された学習・検証レコードは順序を保った原文コピーであり、内容ハッシュを保存した。

保証の範囲：入力分離とハッシュ検証では、元CSV内のtest行を含むバイト列がディスクから読み出される。物理I/Oまで未読とは主張しない。Yの値解析・分析利用の遮断であり、OS権限による研究者の任意コードのアクセス禁止ではない。将来Lの専用経路は未実装で、今回testを開くスイッチは追加していない。複数物理行にまたがる想定外CSV等は安全側に停止する。

入力：`{safe}`。`index.json`に元ファイル・分割ファイルのSHA256、件数、ポリシーを保存。元rawの保存済みSHA256との一致も確認した。

## 報告5：公式PBP可用性

manifest全体は2,429試合（旧PBP551、新規feed1,878）。実際のPBP内容検査は学習・検証2,069試合だけで行い、全件利用可能だった。最終360試合のPBP内容は解析しないため、可用性の実体検査済み件数へ加算しない。

{md(coverage)}

Y4共通対象の欠損（新規・再利用別の詳細はh2_h4_missing_by_acquisition.csv）：

{md(missing)}

学習129,289PA・検証27,640PAでPBP区間と観測投球数・イベント順序も検査し、PBPの投球数不足0、PA欠落0、順序異常0だった（h2_interval_coverage_audit.csv）。不足区間は通常処理でも不明として扱うガードと合成テストを追加した。イベント未発生の0にはPBPとPA照合を要求する。イベントが記録されていてもcanonical ID・順序・確認状態が不十分ならNaNを維持する。新規か再利用かだけで値は変わらない。

## 報告6：特徴量・対象PAの前後照合

{md(pd.DataFrame(impact))}

実際に値が変わったモデル特徴量は2列のみ：

{md(changed)}

旧コミット5fce9f8の特徴量生成を、修正版の安全な読み込みに接続して独立比較した。S0〜S3、Y1〜Y5、core、共通対象、順序、非修正H、fold別RE/LI・RE24は一致。変更には欠損から0/非0への回復と、旧処理が0等としていたが時点・照合確認が不足する記録をNaNへ戻したものの両方がある。意図しない変化は検出しなかった。

## 報告7：再学習・再利用

{md(counts)}

主グリッドの最終保存127モデル：42を再学習、85を再利用、未実施0。前方CVは各fold同じ42を再学習し、85を再利用した。学習ジョブでは126 CV＋42全学習＝168再学習。H4感度分析に追加12モデル。保存総数139。独立検算で別途4回の代表fold clean refitを行い一致した。暫定中止試行は正式結果・これらの件数に含めず、そこからモデルを再利用していない。

全508行の実験ID、Y、S、H、系列、再学習/再利用理由はh2_experiment_impact.csv。再利用85モデルは元ファイルとバイト一致し、全127モデルで修正後入力からの保存予測再現も確認した。

## 報告8：主要・副次結果

Y3はMAE、その他はLog Loss。差はS＋H−S。

{md(comparison)}

Brier等を含む全主結果：

{md(new[['y_name','metric','G_refit','H','delta','ci_low','ci_high','G_ece','H_ece','G_auc','H_auc','G_rmse','H_rmse']])}

主要2対象は両方、Log Loss差の95%区間が0を含む。修正後のHは修正前より僅かに損失が小さいが、Sのみを安定して上回ったとは判断できない。Sのみの保存予測は不変。副次3対象の選択モデルは未影響で、結果も不変だった。

固定した同じHモデルの修正前後差：

{md(pd.read_csv(out/'h2_H_before_after_fixed_spec.csv'))}

## 報告9：モデル選択

{md(selection)}

選択規則はH0を除くH1〜H7から比較用Hを選ぶ既存方式を維持。採用Hは有用性を意味しない。全候補の学習CVを再比較してから検証を開いた。選択仕様は全5Yで不変だったが、候補Hの値・CV損失が不変だったという意味ではない。

## 報告10：H4欠損感度

A：修正後従来方式。B：先行区間の公式記録・照合が確認できる対象。交代未観測という構造的欠損は除かない。C：共通対象に未先行区間・記録不明・先行同一投手なし・観測先行交代なしの4指示列を追加。D：H4全8列完全ケース。B〜Dはそれぞれの同一学習対象でSを再学習した。Cは補助で、主仕様に採用していない。

{md(sens[['y_name','condition','n_train','n_validation','train_games','validation_games','s_loss','h_loss','difference','ci_low','ci_high']])}

B/Cも主要損失の上乗せ改善を確認できない。Dは交代後・同一投手履歴あり等へ偏る集団で、両Yとも損失悪化方向の区間になった。Dと全PAを同一視しない。分布はh2_h4_sensitivity_population.csv、PAごとの欠損状態と理由はh2_h4_pa_quality_*.csv。年齢型NaNを0へ置換していない。h_age_pitch_changeの未観測は、実際に交代がなかったことの完全な証明ではない。

## 報告11：監査・テスト

- 最終単体テスト62件：成功62、失敗0、未実施/skip 0。既存34＋追加28。実行前に既存テストが合成fixture・一時出力であることを確認。
- 既存Hの759検査を維持。感度モデル再ロード等を含むH2検査777件成功。
- 旧コード・非修正特徴量・RE/LI・入力・再利用ファイル等の独立検算295件成功。
- 既存方式の保存予測・正解・代表fold再学習の独立検算126件成功。
- F/G/Hの既存成果物{preserved['files']}ファイルの前後ハッシュ一致。rawも元監査ハッシュと一致。
- 報告集約の再実行は保存予測のみを用い、同一CSVハッシュであることを確認。

試行中の停止：初回の相対パス基準誤りで暫定モデル計算を停止した。停止までに検証処理へ入っており、未読の検証だったとは扱わない。最終採用は修正版r2のみ。別途、報告集約の不足importを修正して学習を繰り返さず集約だけ再開し、回帰テストを追加した。出力完成前に開始した検算も前提条件を追加し、完成後に再実行して成功した。これらは最終テスト62件の失敗を隠したものではなく、実装・実行過程の修正記録である。

## 報告12：研究上の考察

同じHを揃えた系列比較：

{md(same)}

線形モデルに履歴を足した改善と、より強い非線形基準への上乗せは別。今回も主要HGBの安定した上乗せは確認できない。バグ修正で情報可用性が改善したこと、予測損失が僅かに変わったこと、追加予測価値の実証は区別する。流れ不存在、心理状態、采配の因果効果は結論しない。

同じ364試合の検証期間はG/H/H2で再利用済みであり、未知の最終評価とは呼ばない。区間は固定モデルの評価標本の不確実性で、モデル選択全体や多数比較を含まない。選手・チーム能力等のS不足、先行5PAありの対象、提供元WE、観測交代と実際の交代の違い等の既存制限は残る。

## 報告13：保存先・版

正式H2出力：`{out}`。ローカル参照：`output/{out.name}`。入力分離：`{safe}`。最初のフォルダは入力分離を保持するが、モデル試行はABORTED.jsonで無効化。旧F/G/H、旧モデル、元データ、split、manifestは上書きしていない。

主要成果：h2_main_before_after.csv、h2_selection_before_after.csv、h2_H_before_after_fixed_spec.csv、h2_experiment_impact.csv、h2_pbp_availability.csv、h2_pbp_before_after.csv、h2_feature_comparison_*.csv、h2_feature_semantics.csv、h2_h4_pa_quality_*.csv、h2_h4_missing*.csv、h2_h4_sensitivity*.csv、h_summary.csv、h_predictions_*.csv、h_model_registry.csv、models/、監査CSV、h2_tests.log、h2_execution_record.json、code_snapshot/。

h_run_spec.jsonはfit時点のハッシュを保持。集約修正後の全コードはh2_final_code_fingerprints.jsonとcode_snapshot/に保存。差はh2_fit_vs_finalization_code.csvで示し、repair.pyの集約・再確認修正をモデル生成コードの不変と混同しない。fit・選択の本体は不変。PBP判定には後から区間投球不足ガードを追加したが、学習・検証156,929PAで不足0を確認し、保存されたfit時のH2値との完全一致も独立検算した。したがってこのガード追加による再学習は行っていない。

## 報告14：Iへの引継ぎ

採用はr2のh_selection_frozen.json、h_handoff_to_i.csv、h_common_comparison_sample.csv、h_predictions_train_oof.csv、h_predictions_validation.csv、models/、h_summary.csvを同一版で利用。修正前と混ぜない。Sは全5YでS0、Y2/Y4はH4＋HGB、Y1はH7＋Logistic、Y3/Y5はH7＋HGB。目的変数、起点、分割、seed、対応評価条件を維持する。

H2は修正工程として完了。作業Iでは既存の研究計画に従い正式比較の設計を固める。FlowWPA、新S、36仮説再分析、履歴探索、新Y、介入・持続性の本格分析、閾値、最終360試合評価は今回実施していない。最終360試合はLの設計確定まで引き続き保護する。
"""
    (repo/"docs/phase_h2_results.md").write_text(report)
    handoff=f"""# 作業H2からIへの引継ぎ

H2判定A（修正工程完了）。研究Hの主要得点予測の安定改善は未確認。Iは未開始。

正式出力：`{out}`。ローカル参照：`output/{out.name}`。
入力封印：`{safe}`。G/H/H2通常読み込みには`MLB_SAFE_INPUTS_ROOT`を必須とし、test指定は停止する。

使用ファイル：h_selection_frozen.json、h_handoff_to_i.csv、h_common_comparison_sample.csv、h_predictions_train_oof.csv、h_predictions_validation.csv、h_model_registry.csv、models/、h_summary.csv。H2の同じ版を組み合わせ、旧Hの予測・対象と混在させない。

Y2/Y4はS0・H4・HGB、Y1はS0・H7・Logistic、Y3/Y5はS0・H7・HGB。42モデル再学習、85再利用、補助12モデル。h2_experiment_impact.csvに全実験の系譜がある。

主結果：

{md(comparison)}

H4補助B/C/Dは主仕様ではない。完全ケースは偏った集団。H0を含む再選択、文献比較、新S、個別h比較、M・采配・継続性はI以降で事前に設計する。今回の修正を性能改善の証明と扱わない。

最終評価360試合のYは値解析・分析利用していない。入力分離・ハッシュ検証の物理バイトI/OとY値解析を区別する。同じ364試合の検証は再利用済み。WE由来、能力調整、試合間依存、固定モデル区間等の制限は結果報告を参照。

62テスト、H2監査777、独立特徴量295、独立予測126が成功。旧成果1,380ファイルとrawはハッシュ一致。全変更はdevelopment_5の未コミット状態。詳細はphase_h2_results.md。
"""
    (repo/"docs/phase_h2_handoff.md").write_text(handoff)
    (repo/"docs/progress/H2_repair.md").write_text("# 作業H2：実装修正・再評価\n\n判定A：修正工程完了。P0の最終Y解析遮断と公式PBP判定、P1の欠損理由・H4感度分析、影響範囲と再現性を確認した。主要予測改善は未確認。\n\n[詳細結果](../phase_h2_results.md)・[I引継ぎ](../phase_h2_handoff.md)を参照。旧F/G/Hは保持。正式出力は`output/"+out.name+"`。62テスト、777監査、295特徴量独立検算、126予測独立検算。作業Iは未開始。\n")
    for n in ("phase_h_results.md","phase_h_handoff.md"):
        p=repo/"docs"/n;note="\n\n## H2による更新版\n\nこの文書は修正前のH記録として数値を保持する。以後は[H2結果](phase_h2_results.md)と[H2引継ぎ](phase_h2_handoff.md)の同一版を参照する。\n"
        if "## H2による更新版" not in p.read_text():p.write_text(p.read_text()+note)
    readme=repo/"README.md"
    section=f"""

## 作業H2：実装修正・影響確認・再評価

最終評価Yの値解析を遮断する専用入力、既存PBPのkind非依存検証、欠損理由修正、H4感度分析を追加した。development_5の未コミット変更。旧F/G/H出力は保持。

- [H2結果・14項目の報告](docs/phase_h2_results.md)
- [Iへの引継ぎ](docs/phase_h2_handoff.md)
- 正式出力：`output/{out.name}`（iCloud実体）
- 入力封印：`{safe}`
- 42/127モデル再学習、85再利用、感度分析12モデル追加。62テストと各監査成功。
- 主要Y2/Y4で安定改善は確認されなかった。H2は修正工程としてA、I未開始。

### 実行方法

`.venv-research`と既存requirements-phase-g.txtを使用する。既存出力を上書きしないため、新しい一意な出力名を指定する。

```bash
# 以下の出力名は実行ごとに未使用の名前へ変更する
.venv-research/bin/python scripts/prepare_h2_inputs.py --config config/paths.local.json --output /path/to/new_inputs
.venv-research/bin/python scripts/run_phase_h2.py --config config/paths.local.json --safe-inputs /path/to/new_inputs --previous output/history_model_build_20261204 --output /path/to/history_model_repair_NEW
MLB_SAFE_INPUTS_ROOT=/path/to/new_inputs .venv-research/bin/python scripts/verify_phase_h.py --config config/paths.local.json --output /path/to/history_model_repair_NEW
.venv-research/bin/python scripts/verify_phase_h2.py --config config/paths.local.json --safe-inputs /path/to/new_inputs --output /path/to/history_model_repair_NEW
.venv-research/bin/python -m unittest discover -s tests -v
```

G/Hの通常読み込みも`MLB_SAFE_INPUTS_ROOT`を必須化した。元の全試合CSVをそのまま解析する経路へのフォールバックはない。分離段階とハッシュ検証は元CSVのバイト列を読むが、最終評価Yを値として解析・分析利用しない。test用の入力ファイル・実行スイッチは作成していない。

比較用Hの選択と有用性判定を区別する。H4感度分析B/C/Dを性能を理由に主仕様へ採用しない。旧結果は書き換えず、H2の対象・予測・モデル・評価をセットでIへ渡す。
"""
    marker="\n\n## 作業H2：実装修正・影響確認・再評価"
    readme.write_text(readme.read_text().split(marker)[0]+section)
    print("H2 reports written",out,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);ap.add_argument("--safe-inputs",required=True,type=Path);a=ap.parse_args()
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(a.safe_inputs)
    build(Path(json.loads(a.config.read_text())["data_root"]),a.output,a.safe_inputs)
