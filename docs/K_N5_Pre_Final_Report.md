# K-N5-Pre 最終報告

**B（条件付き完了）。K-N5・G-Validationのデータ開封と独立確認は保留です。** 研究設計、既存根拠の統合、候補の事前登録案、停止条件を整理しました。現時点では初球スイングに探索的な候補があります。得点・出塁・三振に及ぶ一般的な関連、持続期間、心理や因果を確立した段階ではありません。

| 工程 | 今回の結論 | 資料 |
|---|---|---|
| Pre-1 | 原本7件の版とQ01〜Q21を照合。Codexの対応は解決9、部分11、未解決1。第三者最新3原本は未取得。新指摘Q22〜Q26を登録 | [監査報告](K_N5_Pre1_Audit_Resolution_Report.md) |
| Pre-2 | CodexとGeminiの方向の揃う候補を確認。異なる曝露・分母・時計を区別し、実測区間・qとCR1合成較正を分離 | [統合報告](K_N5_Pre2_Codex_Gemini_Integration_Report.md) |
| Pre-3 | 4年度9,719試合はすべてU、全年度保留。同一OSユーザーからの強制分離は未確認 | [独立性](K_N5_Pre3_Data_Independence_Report.md) |
| Pre-4 | 実投球の初球・終端、全イベント公式対照・Uの分母・時計を分離。厳格脱出対照0件 | [測定仕様](K_N5_Pre4_Measurement_Report.md) |
| Pre-5 | 加重FEと標準化は点推定候補。CR1はS01の単独条件のみ合格。全候補の採用方法は未確定 | [統計審査](K_N5_Pre5_Statistical_Method_Report.md) |
| Pre-6 | 旧試算を族・収率・分散・単位で比較。正式必要試合数と実用幅は未承認 | [必要量](K_N5_Pre6_Power_Report.md) |
| Pre-7 | 142仮説、555仕様、637結果、639リンクを保全。主要1枠はIC02aの提案、正式A05/A06は留保 | [候補審査](K_N5_Pre7_Hypothesis_Selection_Report.md) |
| Pre-8 | 開封後の手順と独立→総合→数式→表現→可視化→最終評価→Lを設計。元K-N0との対応を保全 | [実行手順](K_N5_Pre8_Confirmation_Execution_Plan.md) · [ロードマップ](K_N5_Pre8_Final_Research_Roadmap.md) |
| Pre-9 | 19の別仕様候補を審査。適格Aは0（B 9、C 8、D 2）。版付き承認欄と保留条件を保存 | [承認票](K_N5_Pre_Researcher_Approval.md) · [次工程](K_N5_Pre_Next_Task.md) |

守備半回の全履歴Uと初球Swingは+1.241pp／0.10 U、補正後q=.6054。出塁+0.252ppと非core+0.153ppの区間は両方0を含みました。Gemini G-H08の+1.182pp／1 SDは同一攻撃半回内のRE24履歴、G-H06の−2.534ppはPAスナップショットによる別対照です。実測区間は旧試合ブートストラップ、qの計算7件には固定値5件が含まれます。既存検証は同じ2026年の開発区画を利用しているため、独立確認の件数には含めません。

G-H06の必要試合2,135、G-H08の485、出塁456、G-H12の8,479はいずれも旧試算です。修正後の独立性・測定・支持・収率・族検出力が揃うまでは開封を承認できません。過去の候補と同方向の結果を成功の条件とせず、反対方向、区間が広い、不成立も同じ手順で保存します。

## 研究者が判断する事項

先に、独立性が証明できた区画の採否、主要1件と副次、1/2/3/5ppの感度とは別の最小実用差、区間・族・停止条件を承認してください。最新第三者再監査、厳格測定の可能性、合成較正を確定後に、K-N5とG-Validationの開封を別々に審査します。最終360試合は全仕様凍結後の別承認です。

## 再現・保全

今回の生成は、既存集計を実ファイルと照合し、別の空フォルダで実行します。研究データの取得や学習は不要です。

```bash
mkdir -p /tmp/kn5-pre-rebuild
python3 scripts/phase_kn5_pre.py --repo "$PWD" --gemini ../analytics_gemini \
  --downloads ~/Downloads --docs docs --tests tests/test_phase_kn5_pre.py \
  --instruction /path/to/K-N5-Pre-instructions.txt --out /tmp/kn5-pre-rebuild
python3 -B -m unittest discover -s tests -p test_phase_kn5_pre.py
```

[事前登録案](K_N5_Pre7_Preregistration_Draft.md) · [全仮説審査](../output/phase_k_n5_pre_run01/K_N5_Pre_Hypothesis_Readiness.csv) · [統合証拠](../output/phase_k_n5_pre_run01/K_N5_Pre2_Unified_Evidence.csv) · [全成果物・ハッシュ](../output/phase_k_n5_pre_run01/K_N5_Pre_Artifact_Manifest.csv) · [品質監査](K_N5_Pre_Final_Checklist.md)
