# K-N5独立監査・統計設計の準備結果

**準備工程は完了。実データ搬入・Blind-QA本番・独立確認は保留。** GeminiのSetup条件付き完了と矛盾しない。新たに入力区画の強制、UとSwingの権限分離、出力の盲検性までを本番前の修正条件とした。測定の独立確認と正式区間法は未確定。

## 引継ぎの確認

| 既存成果 | 独立レビューでの取り扱い |
|---|---|
| K-N5-GateとGate-1第三者再監査追補 | 再監査の指摘台帳と開封判定を参照。既存の修正評価から公式一致・正式実行の承認を推定しない |
| Gate-2申告と独立性再判定 | 既存76組のA48、B24、C0、U4を維持。IC02aは4年度A。2022〜25の9,719試合は既存台帳の名目母数 |
| Blind-QA-Pre-1〜8・事前登録案 | IC02a、2022参照／2023〜25確認案、先頭PAの初物理球、品質ゲート、必要量案を維持。旧事前登録を更新せず独立レビュー案を追加 |
| 既存較正・仮説台帳 | 事前シミュレーションの比較を参照してCR2と参照誤差の穴を補った。Codex既存142項目・19候補の台帳は維持 |
| Gemini Setup・Production・Transfer/ISO v2・Setup最終監査 | 研究者／Gemini報告ではUTM・QEMU、Ubuntu Server 24.04.3 LTS ARM64（4コア・6GB・40GB）、uv 0.14.0・Python 3.12.16、ネットワークデバイス・クリップボード・共有設定無効、UDF v2。61ホスト／40 VMテスト、VM01〜07総合表示、DUMMY_QA_PASS、本番未承認拒否を報告。独立側は直接実行していない |
| Gemini K-N6-Pre・G-Representation-Review | 暫定130項目のスコープと、表現候補の開発上の根拠を確認。本工程での独立予測性能・再現性には加算しない |

[Gate総合報告](K_N5_Gate_Final_Report.md) · [第三者再監査追補](K_N5_Gate1_Reaudit_Addendum.md) · [Gate-2再判定](K_N5_Gate2_Independence_Reassessment_Addendum.md) · [Blind-QA-Pre](K_N5_Blind_QA_Pre_Final_Report.md) · [候補台帳の説明](K_N5_Pre7_Hypothesis_Selection_Report.md)

## 独立確認の結果

- **コード監査18項目**（Critical 3、High 11、Medium 3、Low 1）。本番承認と入力区画の拘束、同一処理に共存するUとSwing、精密集計・標準出力・入れ子フィールドの露出が優先。前二つは独立に発見。出力はGemini UI-01に補集合と本番境界を加えた。VM個別ログ、ドラッグ＆ドロップ、経路・マウントの実設定は未確認。証拠の状態と具体的な修正内容は台帳へ記録した。 [コード監査](../output/phase_k_n5_independent_audit_run01/K_N5_Independent_Code_Audit.csv)
- **測定合成29件は13 PASS、16 FAIL**。通常ケースの非投球扱い、厳格5PAの穴埋め禁止、隣接しない攻撃への繰り上げ禁止を確認。境界欠損、未完PAの混入、pの未来利用・有限性、分類不能Z・純粋PAの分母、支持と抑止に再現可能な不一致。統計コードの独立単体テスト5件と既存fixture契約の対象テスト24件が成功。 [測定監査](K_N5_Independent_Measurement_Audit.md) · [合成結果](../output/phase_k_n5_independent_audit_run01/K_N5_Independent_Synthetic_Test_Results.csv)
- **統計較正は8条件×2,000反復、3推論方式の対応比較**。交差依存の合成帰無で試合CR1とCR2はいずれも棄却5.70%、95%区間被覆94.30%。試合×チームCR1の棄却は6.30%でWilson上限7.45%、事前条件7%を超えた。p誤差と選択欠測を同時に加えた条件で潜在勾配から−1.93〜−2.54ppの偏り。試合CR2は条件付き候補、交差依存を想定した較正後に一次区間を固定する。 [統計設計と全結果の索引](K_N5_Statistical_Design_Pre.md)
- **期待値モデルと公式照合**。2022年を日付ブロック分割して学習・較正する案、利用可能日、厳密なZ、対象年への適用、生成曝露の不確実性、重複防止を明記。公式候補の公開定義は確認し、各年の実レコードの可用性と照合、MLB資料の取得・保管・二次利用許諾は未確認。G05〜G07はUNMEASURED。 [期待値モデル詳細案](K_N5_Reference_Model_Detailed_Specification.md) · [公式資料・照合仕様](K_N5_Official_Source_Review.md)
- **事前登録・承認**。主比較をIC02a一件に限る現案、2ppの最小実用差、±1ppの等価幅、年度・支持・推論法の固定順と停止条件を示した。研究者判断が必要なのは許諾とアクセス、2022参照の時点証拠、実用差と等価幅、補助族、独立監査後の個別リリース。最終推論方式・必要量は盲検の品質・情報量確認後に審査する。 [事前登録の独立レビュー](K_N5_Preregistration_Independent_Review.md) · [未解決一覧](../output/phase_k_n5_independent_audit_run01/K_N5_Independent_Audit_Unresolved_Issues.csv)
- **Geminiへの引継ぎ**。修正候補をUI-01〜07と対応付け、同梱コードへの直接編集は行っていない。参照版は監査開始時の `development_gemini_16 / 54db6157`。並行作業で `development_gemini_17 / 43e339d7` へ移ったため、対象コード・契約のSHAと該当差分を再確認した。Setup最終監査の記録は参照先台帳の終了時点版を記録。 [引継ぎ](K_N5_Independent_Audit_Gemini_Handoff.md)

## 再現・保護・成果物

`analytics_test2` は `development_38`。開始時の作業ツリーはクリーン、開始・終了のHEAD／mainは `055324bc9ac6c17b7d65a3cbaf49d246ca2e07e1`。作業は未コミットの新規成果物で保全。既存の成果物、両リポジトリのブランチ・履歴・リモートは更新していない。2022–25実データ、2026検証364試合・最終評価360試合の内容・派生値・内容ハッシュへのアクセスは今回0件。既存の報告と仮説独立性の台帳、コード・契約の版、完全合成資材のみを使用。VM操作、実モデル学習、正式検定、本番搬入は0件。

再現にはPython 3.12、統計較正には今回使用したNumPy 2.3.5、SciPy 1.18.1。再実行の出力先は新規パスを指定する。

```bash
python -B scripts/phase_kn5_independent_measurement_audit.py --gemini ../analytics_gemini --out /tmp/kn5_boundary_new.csv
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python -B scripts/phase_kn5_independent_calibration.py --out /tmp/kn5_calibration_new.csv
python -B -m unittest discover -s tests -p 'test_phase_kn5_independent_calibration.py'
```

文書・コード・設定、CSVのSHA-256は成果物マニフェストに記録。マニフェスト自身は自己参照を避けて対象外。参照した既存資料の版・ハッシュは補助台帳へ記録。独立測定の実行は固定スナップショットと一致するコードを一時ディレクトリに写して行い、将来のGeminiコードに無条件で同じ判定を適用しない。

[成果物一覧・SHA-256](../output/phase_k_n5_independent_audit_run01/K_N5_Independent_Audit_Artifact_Manifest.csv) · [参照先の版とSHA-256](../output/phase_k_n5_independent_audit_run01/K_N5_Independent_Reviewed_Source_Inventory.csv)
