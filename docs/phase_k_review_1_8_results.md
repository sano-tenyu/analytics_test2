# K-Review-1〜8 総合報告

## 判定 B（条件付き完了）

研究全体を通じて、限定された条件で打者行動・投手登板結果に関連や予測改善が見られた。**現在状態を超える得点・出塁・三振の安定した予測改善、流れの一般的な持続、采配の効果、選手心理や因果の裏付けは確立していない。** 証拠の種類と適格条件を分けると、履歴をより詳しく表現できることと、研究定義を支持することの境界が明確になる。K-R3-0単独資料と当初の計画全文が未確認で、先行研究との原式・原条件レベルの比較は保留。圧縮して保管された仕様の欠欄は根拠に限って記録した。

既存資料274ファイル、26工程（K-R3-0は所在まで）、73仮説ID、K-R1/R2に関する11の問い、32既存結果表から重複を保持した比較・診断7,886行と工程補足10行を整理。複数の結果行は同じ検証データを使用し、独立な証拠数には数えない。

### 事実と限界

- Fの5件の探索関連はF10・20・21・26・27。初球Swing F26とChase F27は後続Jの対応仕様で補正後未確認。
- K-R3-4の初球SwingとK-R3-3/R3-5の無失点予測は、モデル・対象を限定した改善。無失点の複合履歴を連続無失点単独の効果へ読み替えない。
- K-R3-5の球速改善は同一23,198球で0.395→0.034 mph。丸め値で約91.4%、精密値で約91.5%縮小。今後の予測Y・X、派生列と流れの判断根拠から球速を除外する。
- 投手個人差と選ばれた観測、採用条件の未実施項目、再利用検証、同等性の最小幅が残る。結果を見て条件を抽出しても、そのデータで同条件を確認しただけでは独立の発生条件の証拠にならない。

### 4案

Aは既存イベント比較を、本人・後続・相手と適格対照まで整理する。Bは時点前の較正済み期待からの乖離を、WPA/RE24・LIとは別に捉える。Cは条件付き・逆算探索と事前登録した検証の分離。Dは投打の観測行動と結果、選択可能な意思決定を分母から切り分ける。採用や実行は研究者の確認後。

### 作業状態

既存 `development_21` の `c8a527e`（`main`も同一）からレビュー資料だけを追加。開始時はクリーン。研究コード・モデル・既存結果、分割を保持した。最終360試合の内容アクセス0件。新規モデル学習と仮説検定は0件。K-Review-9以降・K-R4・Lは未着手。

## 資料索引

- [分析計画](phase_k_review_1_8_analysis_plan.md)
- [研究目的・定義](phase_k_review_1_research_purpose.md)
- [全工程と修復範囲](phase_k_review_2_research_history.md)
- [仮説台帳の読み方](phase_k_review_3_hypothesis_review.md)
- [データ・指標の妥当性](phase_k_review_4_data_feature_validation.md)
- [方法の妥当性](phase_k_review_5_methodology_validation.md)
- [確認できた結果](phase_k_review_6_confirmed_findings.md)
- [未確認・検証不能](phase_k_review_7_negative_results.md)
- [研究定義との整合性](phase_k_review_8_definition_alignment.md)
- [球速除外](phase_k_review_velocity_exclusion.md)
- [A 出来事起点](phase_k_review_event_based_analysis.md)
- [B 予想外度](phase_k_review_unexpected_outcome_analysis.md)
- [C 条件と逆算](phase_k_review_condition_discovery.md)
- [D 行動と結果](phase_k_review_behavior_outcome_separation.md)
- [4案と既存研究](phase_k_review_new_approach_mapping.md)
- [未解決事項](phase_k_review_unresolved_issues.md)
- [根拠・既存文献](phase_k_review_evidence_index.md)
- [研究進行チェックリスト案](phase_k_review_research_checklist.md)
- [引継ぎ](phase_k_review_1_8_handoff.md)

### CSV

- [research_phase_summary.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/research_phase_summary.csv)
- [hypothesis_master.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/hypothesis_master.csv)
- [research_results_master.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/research_results_master.csv)
- [data_feature_inventory.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/data_feature_inventory.csv)
- [method_inventory.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/method_inventory.csv)
- [confirmed_findings.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/confirmed_findings.csv)
- [negative_results.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/negative_results.csv)
- [unresolved_issues.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/unresolved_issues.csv)
- [definition_alignment.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/definition_alignment.csv)
- [new_approach_mapping.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/new_approach_mapping.csv)
- [velocity_usage_inventory.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/velocity_usage_inventory.csv)
- [evidence_index.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/evidence_index.csv)
- [artifact_manifest.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/artifact_manifest.csv)
