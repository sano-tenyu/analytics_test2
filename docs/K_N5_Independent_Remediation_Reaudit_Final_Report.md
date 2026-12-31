# K-N5 Gemini修正後の独立再監査結果

**総合判定 C。現行v3候補ISOの固定・実VM再検証への移行は保留。** ISOの同一性、半回境界の修正、個別の合成テストは確認できた。入力承認、曝露と測定の実効分離、出力の全体抑止には、本番前に修正すべきCriticalが3件残る。

| 審査 | 確認結果 |
|---|---|
| 前回の18項目 | 解消済み3、部分解消14、未解消1、未確認0。Critical 3、High 10に残存。解消はH09（重み付きの残差化）、M01（証拠の範囲の明示）、L01（欠測補完をしない既存動作）。M03の管理者分離・依存固定は未解消 |
| 凍結29件 | 28 PASS、1 FAIL。先行13 PASS維持、以前の不一致16件のうち15件が今回PASS。M11は削除された `opportunity_id` を旧テストが読むため `AttributeError`。旧スクリプトの凍結ケース・期待値は変更していない |
| 代替M11と新境界 | M11-A〜Cの3/3件成功。次半回の先頭PAのB一球・Take判定と、前半回の未完PAの非混入を行と投球結果の両方で確認。追加26件全体は13 PASS、13 FAIL（M11代替を含む） |
| 指摘の具体例 | 規定回の異常な走者状態、半回の攻守反転、一部行の打者/投手欠損、矛盾するZ、p時点欠損、支持の偶数セル境界に不一致 |
| 承認と入力 | 同梱未承認状態から実データ入口へは進まないことを合成で確認。ルート・年度用途・承認ハッシュ・VM隔離を独立管理で固定する設計は未完成 |
| UとY・公開 | 共通ID列を除去し、幅10と0.05の丸め・最低20試合・単体の補集合抑止を確認。同じ処理と順序にUとSwingが共存し、入れ子型・累積出力・許可出力先の制御に課題。監査書き込み失敗で集計だけが残ることを再確認 |
| QA工程分離 | QA-1はpなしでも構造出力を生成する一方、内部p処理も実行。QA-2がpなしで完走した。認証済み参照pと時点の入口検査は未完成 |
| ISO・実VM | SHA一致、UDF、16コア／全21ファイル、tar18件、ソース14件の一致を確認。同梱43/43件はホストで再実行成功。VM01〜07は全てNOT_RUN。VM07の拒否根拠とQA-2未実行、v3再実行時の証跡保持を修正条件とする |

[18項目の根拠と状態](../output/phase_k_n5_independent_remediation_reaudit_run01/K_N5_Independent_Remediation_Issue_Status.csv) · [凍結29件と追加26件の実測表](../output/phase_k_n5_independent_remediation_reaudit_run01/K_N5_Independent_Remediation_Regression_Results.csv) · [M11の代替報告](K_N5_Independent_M11_Alternative_Test_Report.md) · [アクセス・公開の評価](K_N5_Independent_Access_Disclosure_Reaudit.md) · [ISO検査](K_N5_Independent_V3_ISO_Readiness.md)

## 維持事項と次の判断

前回の8条件×2,000反復の較正はそのまま保全。試合単位CR2は有力候補、正式推論方法は未確定。IC02a、2022参照・較正、2023〜25独立確認候補、MID 2pt、等価幅±1ptを維持。G05〜G07はUNMEASURED。今回、実モデル学習・較正や新規統計検定を実施していない。残存のCritical／Highを修正した候補の再監査、研究者承認を経た実VMでの証跡取得を、記載した順序で審査する。実データ搬入と本番は別承認。 [前回の統計設計](K_N5_Statistical_Design_Pre.md) · [Geminiへの引継ぎ](K_N5_Independent_Remediation_Gemini_Handoff.md)

## 版・保護・再現

Codex側は `development_39`、開始時クリーン、作業のHEADとmainは `a49de565836ccb5b5ef29c95eaeb13ce0743daa7`。新規成果物を未コミットで保存。Gemini側は `development_gemini_17 / 43e339d7b54b42837a68679556a242658440b557` の作業ツリー上の改修を確認し、ソースと配布物のSHAを別に記録。並行作業で終了前に `development_gemini_18 / 7e983e27` へ切り替わっていたため、統合後の対象ソースと候補ISOが監査時と同じ内容であることを照合した。Gemini側への書き込み、ブランチ変更、コミット、リモート操作は実施していない。過年度2022〜25実データ・2026年検証364試合・最終評価360試合について、内容、派生値、内容ハッシュへのアクセス0件。VM操作、保護データ搬入、本番フラグ変更も0件。

合成再実行は、監査済みスナップショットが一致する場合に限り一時コピーで行う。旧スクリプトを変更せずケースを呼び、認証済みの出力先を使う。ISO照合はハッシュ一致済みの合成候補をホストで読み取り専用として扱った。本監査の資料一覧・SHAは自己参照を除いたマニフェストに保存した。

```bash
python -B scripts/phase_kn5_independent_remediation_reaudit.py --gemini ../analytics_gemini --out /tmp/kn5_reaudit_new.csv
```

[成果物とSHA-256](../output/phase_k_n5_independent_remediation_reaudit_run01/K_N5_Independent_Remediation_Artifact_Manifest.csv) · [参照元の版・ハッシュ](../output/phase_k_n5_independent_remediation_reaudit_run01/K_N5_Independent_Remediation_Reviewed_Sources.csv)
