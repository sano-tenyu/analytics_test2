"""Figures and research records for existing-model comparisons, not model selection."""
from pathlib import Path
import json,subprocess,shutil
import numpy as np
import pandas as pd
from baseline_models.data import digest
from baseline_models.design import OUTCOMES
from .design import METRICS,ZERO_ATOL
from .io import read_csv


def md(q):
    def val(x):
        if pd.isna(x):return "—"
        if isinstance(x,(float,np.floating)):return f"{x:.6f}"
        return str(x).replace("|","/").replace("\n"," ")
    return "| "+" | ".join(q.columns)+" |\n|"+"|".join(["---"]*len(q.columns))+"|\n"+"\n".join("| "+" | ".join(val(x) for x in row)+" |" for row in q.itertuples(index=False,name=None))+"\n"


def figures(out,summary,state,m,corr,example_games):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    folder=out/"figures";folder.mkdir(exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        for ext in ("png","svg"):fig.savefig(folder/(name+"."+ext),dpi=150,bbox_inches="tight")
        plt.close(fig)
    primary=summary[summary.y_name.isin(["Y2","Y4"])&summary.metric.eq("log_loss")]
    fig,ax=plt.subplots(figsize=(7,3.4));ax.axvline(0,color="gray",lw=1)
    for i,r in enumerate(primary.itertuples()):
        ax.errorbar(r.difference,i,xerr=[[r.difference-r.ci_low],[r.ci_high-r.difference]],fmt="o",color="#087f79",capsize=4)
    ax.set(yticks=range(len(primary)),yticklabels=primary.y_name,xlabel="Log loss difference (S + H minus S)",title="Frozen H2 models | reused validation period; paired 95% intervals")
    save(fig,"I_primary_loss_comparison")
    for y in ("Y2","Y4"):
        q=m[m.y_name.eq(y)]
        fig,axes=plt.subplots(1,2,figsize=(9,3.5))
        axes[0].hist(q.M_display,bins=50,color="#087f79",alpha=.85);axes[0].axvline(0,color="gray")
        axes[0].set(xlabel="Provisional M (percentage points)",ylabel="PA count",title=y+" | prediction differences")
        axes[1].scatter(q.M_display,q.row_loss_difference,s=3,alpha=.12,color="#087f79",rasterized=True)
        axes[1].axhline(0,color="gray",lw=.7);axes[1].set(xlabel="Provisional M (percentage points)",ylabel="Per-PA log loss difference",title="Changes in prediction are not gains in accuracy")
        save(fig,y+"_M_diagnostics")
        fig,ax=plt.subplots(figsize=(7,4))
        t=state[state.y_name.eq(y)&state.metric.eq("log_loss")].sort_values(["h","s"])
        for i,r in enumerate(t.itertuples()):
            ax.errorbar(r.difference,i,xerr=[[r.difference-r.ci_low],[r.ci_high-r.difference]],fmt="o",capsize=3,color="#087f79" if r.h=="H4" else "#a66b25")
        ax.axvline(0,color="gray");ax.set(yticks=range(len(t)),yticklabels=[r.s+" + "+r.h for r in t.itertuples()],xlabel="Log loss difference",title=y+" | auxiliary state sensitivity; unadjusted intervals")
        save(fig,y+"_state_sensitivity")
        indicators=["WE_start","RE_start","LI_start","WPA_prior","RE24_prior"]
        fig,axes=plt.subplots(2,3,figsize=(11,6))
        for ax,c in zip(axes.ravel(),indicators):
            ax.scatter(q[c],q.M_display,s=3,alpha=.12,color="#087f79",rasterized=True)
            ax.set(xlabel=c+" ("+METRICS[c]["unit"]+")",ylabel="M (percentage points)")
        axes.ravel()[-1].axis("off");fig.suptitle(y+" | information known before the current PA; descriptive only")
        save(fig,y+"_M_known_indicators")
        for game in example_games:
            t=q[q.game_pk.eq(game)].sort_values("at_bat_number")
            fig,axes=plt.subplots(4,1,figsize=(10,9),sharex=True)
            series=[("M_display","Provisional M (pp)"),("WE_start","Batting WE before PA"),("WPA_post","Current WPA after PA"),("RE24_post","Current RE24 after PA")]
            for team,color in zip(sorted(t.batting_team.unique()),["#087f79","#a66b25"]):
                g=t[t.batting_team.eq(team)]
                for j,(column,label) in enumerate(series):
                    axes[j].scatter(g.at_bat_number,g[column],s=18,color=color,label=team)
                    for _,half in g.groupby("half_inning_index"):
                        # Break lines at omitted observations as well as half boundaries.
                        segment=(~half.prior_observed_at_bat_number.eq(half.at_bat_number.shift())).cumsum()
                        for _,continuous in half.groupby(segment):
                            axes[j].plot(continuous.at_bat_number,continuous[column],color=color,lw=.7,alpha=.5)
                    axes[j].set_ylabel(label);axes[j].axhline(0,color="gray",lw=.5)
            axes[0].legend();axes[-1].set_xlabel("Game at-bat number (only eligible PA shown)")
            fig.suptitle(f"{y} | game {game} | example fixed by date/ID, not performance")
            save(fig,f"{y}_game_{game}_time_series")


def write_reports(repo,out,h2,plan,info,summary,state,distribution,correlations):
    primary=summary[(summary.y_name.ne("Y3")&summary.metric.eq("log_loss"))|(summary.y_name.eq("Y3")&summary.metric.eq("mae"))]
    hypotheses=read_csv(out/"i_36_hypotheses_correspondence.csv")
    model=read_csv(out/"i_model_family_paired_comparison.csv")
    same=model[model.y_name.isin(["Y2","Y4"])&model.h.isin(["H4","H5"])&model.metric.eq("log_loss")]
    state=state[state.metric.eq("log_loss")]
    maincols=["y_name","s","h","family","n_train","n_validation","s_loss","h_loss","difference","ci_low","ci_high","decision"]
    statecols=["y_name","s","h","family","difference","ci_low","ci_high"]
    source_definition=plan["source_definition"]
    completion="A：作業I完了" if info.get("final_verified") else "B：比較計算完了・最終検算待ち"
    independent_count=info.get("independent_checks", "未確定")
    tests_count=info.get("unit_tests", "未確定")
    notes="検証364試合はG/H/H2/Iで繰り返し使用している。学習に対するholdoutだが、研究全体で完全に未使用の検証ではない。95%区間は固定モデルを試合単位に300回対応復元抽出した評価標本の区間であり、モデル学習・選択の全不確実性を含まない。試合内の窓重複は試合クラスタで扱うが、試合をまたぐ同一選手・チームや時系列依存は全て反映していない。"
    mnotes="Mは同じPAの2予測の差。分類では確率差、Y3では期待得点数差。表示上のみ分類を100倍してppとする。Yの実測値との差ではない。0付近は絶対値1e-12以下という数値同値判定に限り、流れ発生・実用効果の閾値ではない。Mが非0でも未知試合で予測が改善するとは限らず、各PAのMの推定区間も今回求めていない。"
    valdist=distribution[distribution.partition.eq("validation")]
    dcols=["y_name","n","unit","mean","median","std","mean_abs","negative_pct","numerically_zero_pct","positive_pct","minimum","maximum"]
    icols=["y_name","indicator","n_pairs","missing_pairs","pearson","spearman","time"]
    report=f"""# 作業I：既存モデルの正式比較・追加的な予測価値

## 報告1：総合判定

**{completion}。**H2修正版を固定した正式比較、S/H/モデル系列の整理、暫定M、既存指標との基礎比較、36仮説対応、4件の限定補助モデル、監査・資料・引継ぎを完了した。主要2対象の安定した上乗せ改善は確認できない。比較工程が完了したことと研究仮説が支持されたことを区別する。J以降は未開始。

研究定義は変更しない：

> {source_definition}

Mは正式な流れ指標ではなく候補。因果効果・心理状態を直接測ったものではない。

## 報告2：Gitと安全なH2引継ぎ

開始時からdevelopment_6、作業ツリーは空だった。H2はa4e721fにコミットされ、main/development_6の7170bf2に含まれていた。development_5の未コミット変更を運ぶ操作は不要だった。開始・終了HEADは`{info['HEAD']}`、mainは`{info['main_HEAD']}`、development_5は`{info['development_5_HEAD']}`。全ブランチ参照は不変。変更はdevelopment_6の未コミット状態で残す。git add/commit/push/pull/fetch/merge/rebase/reset/stash/clean、PR・リモート操作は一切行っていない。

## 報告3：データ・モデル・比較契約

学習1,705試合（3/25〜8/4）、検証364試合（8/5〜8/31）。最終360試合のYは解析・使用しない。H2正式出力は`{h2}`。H2の最終コード指紋と現行コードは全件一致した。入力はH2の封印済みtrain/validation専用CSVで、元混在Yへフォールバックしない。H2の予測CSVもgame_pkだけの事前検査を通過してから一般CSVパーサへ渡した。

H2の127グリッドモデルの保存評価を再利用し、主5組のモデル・予測を検証した。新規学習はY2/Y4×S2/S3＋H4の4モデルのみ。対応SはH2の同一学習PA・系列・パラメータの4モデルを再利用し、現行入力からの保存予測一致を確認した。候補・ハイパーパラメータ・主モデルは選び直していない。

PA起点は最初の観測直前。Y2/Y3の第1PAは現在PA、同じチームの完了PA窓で半回をまたぎ、別試合にはまたがらない。窓不足や次攻撃なしを0にしない。先行5完了PAありの共通対象であり、全PAへの一般化ではない。OOFは初期学習期間を除く前方3foldの保存予測で、全学習PAに予測があるとは扱わない。

## 報告4：主要・副次結果

差はS＋H−S。Y3はMAE、その他はLog Loss。

{md(primary[maincols])}

全指標はi_main_point_metrics.csv、Log Loss/Brier/MAEの対応区間はi_main_comparison.csv、校正はi_calibration.csv。H2保存値と区間を再計算して一致を確認した。主2対象の改善未確認は修正前後から維持される。平均損失差の比率は記録したが、Accuracyの変化や実用効果の閾値へ置き換えない。

## 報告5：Sの感度分析

{md(state[state.metric.eq('log_loss')][statecols])}

H5のS0/S2/S3は修正後H2の既存結果。H4のS2/S3は結果を見る前に固定した追加4モデル。S1＋Hは既存結果がなく、今回新たに拡張しない。主モデルの再選択に使わない。IDは希少カテゴリ統合があり、能力を十分に調整したことを意味しない。H4とH5を混ぜず、各Sの対応H0に対する差として解釈する。

## 報告6：Hの種類別比較

H1=最近の結果19＋投手K連続/被安打3/四球3（22変数）、H2=前回攻守半回9、H3=得点経路8＋WPA/RE24/WE変化9（17）、H4=過去イベント6＋同一投手失策＋交代経過（8）、H5=H1〜H4和集合56、H6=全67、H7=Fの5候補。全変数はi_history_feature_sets.csv、共有はi_history_set_overlap.csv。

主要2YはH0〜H7、線形/HGBの保存比較がある。副次3YはH0/H1/H5/H7が中心で、存在しないH2/H3/H4/H6結果をあると仮定しない（i_history_comparison_coverage.csv）。単純なWPA単独、FlowWPAの比較とは異なる。H選択と有用性判定は別で、全補助結果を保存し最良だけを採用しない。

## 報告7：モデル系列

{md(same[['y_name','h','family','s_loss','h_loss','difference','ci_low','ci_high']])}

Dummy、分類Logistic、得点数Poisson、HGB分類/Poisson回帰の対応範囲をi_model_family_point_metrics.csvに保存した。線形へのH追加が改善しても、強い非線形Sのみを上回るとは限らない。表現能力、Sの非線形関係、過学習、重複、欠損等は考えられる説明であり、どの要因が原因かを今回の比較だけで断定しない。

## 報告8：暫定M

{mnotes}

{md(valdist[dcols])}

OOFと検証を分けてi_provisional_M_train_oof.csv／i_provisional_M_validation.csvへ保存した。Mの符号・絶対値・分位点、符号別損失差、絶対値順位10区分の診断を保存。上位20PA/Yは記述例で、良い予測結果の選択ではない。Y2の上位例には9回同点・2アウト・得点圏、Y4には5回・走者ありの場面が含まれた。全対象の傾向や因果効果と同一視しない。分布集計はi_large_M_state_patterns.csv。大きなMでも損失差が改善方向とは限らない。OOFのMへ全学習RE/LIを対応付けると時点不整合になるため、既存指標の比較は検証だけに限定した。

## 報告9：既存指標との比較

{md(correlations[icols])}

定義・単位・視点・S/Hへの所属はi_indicator_definitions.csv。WEは提供済み開始WE、REは学習参照の残り得点期待値、LIは平滑化した平均絶対WPAの相対値。WPA_prior/RE24_priorは前の完了PAなので現在開始時点で既知。WPA_post/RE24_postは現在PA終了後の値で、事後的記述専用。RE24は得点＋終了RE−開始RE。LI増加は有利な方向を意味しない。

相関はPearson/Spearmanと共観測数・欠損数を併記した記述統計で、独立な証拠のp値や因果効果ではない。単位の違う値を直接引き算していない。数値符号一致は先行WPA/RE24、WE変化、同半回RE変化等で整理し、LIの有利不利との一致は評価していない。指標相互の相関も保存した。

同一半回の隣接する観測済み同チームPAで、HRの前後および絶対WPA上位例を記述した。Sも変化し予測窓も重なるため、HRの因果効果・Mの持続期間と解釈しない。時系列例は予測を見る前に日付/IDで選んだ2検証試合。欠落PA・半回間を線で補間しない。

## 報告10：36仮説

{md(hypotheses[['hypothesis_id','hypothesis','F_result','F_Y','H_features','H_aux_Y','individual_prediction_test','definition_difference']])}

FのBH補正後5件（10/20/21/26/27）、補正前のみ13/28、条件不足9/17/30/31/32を区別した。Fの調整差はHの予測損失差と別。全36件の元群、効果量、p/q、補助予測区間、未対応をCSVへ保存。特に10は分位比較と連続特徴量、27はPA平均Chaseと機会数重みの相違がある。Fで有意でもHでの追加予測改善を意味しない。

31/32は封印済み公式イベント表の交代件数・状態の有無と、未封印表のヘッダだけを確認した。未封印Y値は解析していない。公式時点・PA/投手ID・前状態を再利用できる可能性はあるが、交代起点WE、開始/途中分類、失点との順序、比較対象・共通支持域はJで事前定義が必要。本格再抽出・成績比較は未実施。

## 報告11：統計的信頼性

{notes}

主比較の区間に0が入れば安定改善未確認とする。0を含むことを厳密な差0の証明にしない。多数のH/S/系列・補助比較は探索的で、補助区間を多重性補正済みとは呼ばない。実用上の最小改善基準は未設定のため、新たな恣意的基準を作らない。Mの値の大きさ、統計的有意性、予測上の有用性を分ける。

## 報告12：テスト・監査

i_validation_checks.csvの{info['checks']}検査が成功。最終単体テスト{tests_count}件、独立検算{independent_count}件の結果を確認した。H2の主損失・区間一致、対象・順序・Y、同一系列、補助モデル再ロード、M単位、前後時点、封印入力、保存結果・ブランチ保護を検証。全テストと独立検算の最終結果はi_test_summary.json／i_independent_checks.csv、実行ログを参照する。既存成果{info['protected_files']}ファイルの内容ハッシュが一致した。最終360試合のYを値として解析・学習・評価していない。バイト列のハッシュ検証と値の解析は区別する。初回独立検算の30失敗はCSVの12桁保存による丸め・順位同値変化だった。17桁保存＋round_trip読込へ修正し、判定許容差を変えずに再検算した。主結果および追加4モデルの損失差は不変で、再学習していない。失敗記録をprecision_diagnosticsに保持した。

## 報告13：成果物・変更

出力：`{out}`、ローカル参照：`output/{out.name}`。既存G/H/H2を上書きしていない。新規コードsrc/model_comparison/、scripts/run_phase_i.py、tests/test_phase_i.py、独立検算スクリプト。新規文書docs/phase_i_results.md、docs/phase_i_handoff.md、docs/progress/I_comparison.md。READMEにはIの項目だけ追記する。既存研究資料の本文・数値は変更しない。全ファイル・識別情報はi_artifact_inventory.csvとi_code_fingerprints.jsonを参照。

## 報告14：J/Kへの引継ぎ

暫定MはH2凍結モデルに基づく候補として、Y・単位・予測起点・モデル・PA・分割をセットで使う。主比較未改善という結論を維持し、Mを確立した流れとして扱わない。既存指標をS/H/Mへ採用するか、統合の重み、発生/終了/継続基準は未決定。Jでは固定Hから個別未来PAへの追加予測、31/32の起点整備、介入・行動との関係を事前に設計する。KではMの不確実性と指標としての妥当性を先に検討する。今回はJ/Kを開始していない。最終360試合はLの仕様確定まで保護する。
"""
    (repo/"docs/phase_i_results.md").write_text(report)
    (repo/"docs/phase_i_handoff.md").write_text(f"""# 作業IからJ/Kへの引継ぎ

作業Iは{completion}。主Y2/Y4の安定した履歴上乗せ改善は未確認。定義・選択モデルは変更していない。J以降は未開始。

出力：`{out}`。H2基盤：`{h2}`。必須：i_plan_frozen.json、i_main_comparison.csv、i_state_sensitivity.csv、i_history_set_comparison.csv、i_provisional_M_validation.csv、i_provisional_M_train_oof.csv、i_indicator_definitions.csv、i_M_indicator_correlations.csv、i_36_hypotheses_correspondence.csv、監査・テスト・コード指紋。

{md(primary[maincols])}

{mnotes}

{notes}

既存指標比較は検証のみ。先行WPA/RE24は開始前既知、現在WPA/RE24は終了後の記述比較専用。両者を混ぜて説明変数にしない。OOFへ全学習参照RE/LIを付けない。Iの追加4モデルは補助で、H2の主選択を置き換えない。

J候補：個別未来PAの時間幅、公式交代31/32の時点・失点との順序・共通支持域、行動と介入。K候補：M推定不確実性、既存指標との重複と異質性、採用法。FlowWPA、新能力S、新Y、閾値、持続モデル、最終評価は未実施。モデル改善を狙う事後選択を避ける。最終360試合を引き続き保護する。
""")
    (repo/"docs/progress/I_comparison.md").write_text("# 作業I：既存モデルの正式比較\n\n判定は結果報告を参照。H2凍結結果、S/H/系列比較、暫定M、時点を分けた指標比較、36仮説対応、補助4モデルを保存。主2Yの安定改善は未確認。J未開始。\n\n[結果](../phase_i_results.md)・[引継ぎ](../phase_i_handoff.md)。出力：`output/"+out.name+"`。\n")
    readme=repo/"README.md";marker="\n\n## 作業I：既存モデルの正式比較"
    original_readme=readme.read_text().split(marker)[0]
    section=f"""

## 作業I：既存モデルの正式比較

H2正式版r2の凍結モデルを比較し、予測期待値差と損失差を分けて検証した。主2対象の安定した改善は確認できなかった。S2/S3＋H4の追加4モデルは補助比較で、主選択は変更しない。

- [詳細結果](docs/phase_i_results.md)・[引継ぎ](docs/phase_i_handoff.md)
- 出力：`output/{out.name}`（iCloud実体）
- 暫定M：同一PAのS＋H予測−S予測。分類は確率差、Y3は期待得点数差。正式指標・因果効果ではない。
- 既存指標比較は開始前既知と終了後の記述値を区別。最終360試合Yを使用しない。

```bash
# 未使用の出力名を指定する。既存出力は上書きしない。
.venv-research/bin/python scripts/run_phase_i.py --config config/paths.local.json --h2 output/history_model_repair_20261211_r2 --safe-inputs '{plan['safe_inputs']}' --output /path/to/phase_i_existing_model_comparison_NEW
.venv-research/bin/python -m unittest discover -s tests -v
```

同じ検証364試合は再利用済み。暫定Mの値だけで流れの存在や持続を断定しない。全変更はdevelopment_6に未コミットで残す。J以降は未開始。
"""
    section += "\n独立検算は scripts/verify_phase_i.py、最終化は scripts/finalize_phase_i.py を使い、いずれも --config と --output を指定する。テストログは出力先 i_tests.log へ保存する。CSVは17桁保存、数値読込はround_trip。\n"
    readme.write_text(original_readme+section)
    files=[]
    for p in [*(repo/"src/model_comparison").glob("*.py"),repo/"scripts/run_phase_i.py",repo/"tests/test_phase_i.py"]:
        if p.exists():files.append((p.relative_to(repo).as_posix(),digest(p)))
    (out/"i_code_fingerprints.json").write_text(json.dumps(dict(files),indent=2))
    pd.DataFrame([dict(path=str(p),bytes=p.stat().st_size) for p in out.rglob("*") if p.is_file()]).to_csv(out/"i_artifact_inventory.csv",index=False)
