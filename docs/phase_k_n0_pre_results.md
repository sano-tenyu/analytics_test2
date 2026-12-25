# K-Review-IntegrationとK-N0-Pre 総合報告

**全体B（条件付き完了）／Integration B／Pre B。** 固定分割と研究の定義を維持し、既存73・新規39候補を統合した。主要3件については学習用データの件数・支持・次の機会・MDE概算を出した。一部の候補で公式打順、前方能力、独立確認の設計、真の采配機会、支持・ESSとMDEが未確定。

## 工程別結果

| 工程 | 判定 | 結果 | 残る事項 |
| --- | --- | --- | --- |
| Integration-1 | B | 定義と22の研究軸・仮説の接続 | 心理・因果・一般化は別評価 |
| Integration-2 | B | 独立監査全文と旧成果ハッシュ、修復の版 | 全旧結果の再現や完全な独立封印証明なし |
| Integration-3 | A | 旧73と新39、F5の原定義と発展を保持 | 正式な主候補の決定はK-N0 |
| Integration-4 | A | A〜Dと主体、指標・観測機会を接続 | 未対応の采配機会は候補に足さない |
| Integration-5 | B | Q1/Q2と候補Y・統計評価・分割を統一 | 閾値は承認待ち |
| Integration-6 | B | 評価区分・実用差・同等性・持続の判定案 | 正式基準の確定なし |
| Pre-1 | B | 封印8入力の型・欠損・学習カバレッジ | 起用可能集合、公式打順・事前能力の構築は未確認 |
| Pre-2 | B | 主要3の起点と適格件数、Aの他候補の代理 | B/C/D個別の条件・機会は一部未算定 |
| Pre-3 | B | 主要3の厳密/粗層/主体/役割、SMD | 他候補の厳密支持とESS、能力調整未算定 |
| Pre-4 | B | S−/S＋/H/Yの区別と主候補の公式順 | 新規能力プロフィール・全候補の時点検証なし |
| Pre-5 | B | 事前pの候補と前方較正、期待と価値を分離 | 学習・較正の実施なし |
| Pre-6 | B | 実投球・結果の分母、公式采配行為 | 真の意思決定リスク集合不足 |
| Pre-7 | B | 固定起点のh追跡と交代・終了を記録 | 代打や登板間追跡などは未実施 |
| Pre-8 | B | 3主要の基準率仮定・DE・MDE感度 | 他候補、多カテゴリ/計数のMDEは未算定 |
| Pre-9 | A | 固定分割/露出状況と許可ID確認 | 未使用年度は候補のみ |
| Pre-10 | B | 39件のB/C/D判定と3件の個別票 | 採否・再定義は正式判断前 |

## 元資料・保護・Git

現行ブランチは development_23。HEADとmainは ca8f26cfa9365f4f06558ed8d3c8fef1064af8c4。開始時すでに未追跡だった独立監査報告書は内容・状態を保持。旧レビューCSVは13件/登録32件、前回レビューはMarkdown21＋CSV21/登録41件のハッシュを確認。旧統合表の7,896行は7,886比較・診断行＋補足10行。独立監査報告書を全文読んだ。K-R3-0専用資料、一部文献本文、旧分析の全本体・全予測の独立再現は確認範囲外。

学習1,705試合、公式578,457イベント、500,792物理投球、128,988完了PA。固定分割の検証364試合の値集計0、最終360試合の内容アクセス0。最終360について許可された分割メタデータのみ使用。新規学習・予測、仮説検定、未来結果の群別比較、未使用年度取得は0。既存成果物や既存コードの変更、禁止Git操作、リモート変更は実施していない。

## 主要候補

| 候補 | 起点E | 起点C | 観測E | 観測C | 支持E | 支持C | 同一主体数 | 参考MDE pp | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | 3946 | 4760 | 3903 | 4597 | 1051 | 268 | 11 | 15.08 | B |
| A05 | 17016 | 27865 | 16652 | 26237 | 15788 | 10344 | 247 | 2.72 | B |
| A06 | 5872 | 15349 | 3653 | 10099 | 3608 | 9979 | 251 | 4.24 | B |

| 候補 | 支持試合E | 支持試合C | 支持選手E | 支持選手C | 同一主体E | 同一主体C | ESS | 位置づけ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | 765 | 243 | 390 | 189 | 15 | 13 | 未算定（採用重みなし） | 条件付き候補。2〜3ppを想定する主検定からは外す案 |
| A05 | 1705 | 1703 | 712 | 708 | 802 | 716 | 未算定（採用重みなし） | 主要候補として維持・K-N0承認待ち |
| A06 | 1515 | 1705 | 552 | 585 | 1485 | 2432 | 未算定（採用重みなし） | 主要候補として維持・K-N0承認待ち |

E=イベント群、C=対照群。参考MDEは80%・α=.05/3・DE=2・基準率A01 .35、A05/A06 .32の外生仮定。主要結果はA01の空塁支持の縮小、A05のアウト状態と履歴の構造的関係、A06の継続起用に伴う選択。支持後の試合数と選手数を併記。選手内の厳密比較による一般化と採用重み後ESSは別途必要。

## 39仮説

| アプローチ | A | B | C | D | E | 未判定 |
| --- | --- | --- | --- | --- | --- | --- |
| A | 0 | 7 | 4 | 1 | 0 | 0 |
| B | 0 | 4 | 5 | 0 | 0 | 0 |
| C | 0 | 3 | 4 | 1 | 0 | 0 |
| D | 0 | 5 | 5 | 0 | 0 | 0 |

B01とC01を補助・将来昇格の候補。D01の初球はA01と同じ比較なので家族を重複させない。A11は真の采配機会、C07は別確認区間が不足。対照不成立、未来の観測不成立、必要資料未確認、未算定を区別した。A05/A06は候補維持、A01は採用する実用差と同一打者制限を判断したうえで優先度を決定。K-N0仕様審査へ渡せるが、正式確定・K-N1以降・K-R4・Lは未着手。

## 再現性・ファイル

学習・検証限定R3公式表はSHA一致済みの供給契約に限り、trainの許可列だけを値として抽出。Jは封印した物理trainファイルを入力。球速列、未来Y、学習済み予測を新規前処理から参照していない。事前監査コードは scripts/phase_k_n0_pre_feasibility.py、テストは tests/test_phase_k_n0_pre_feasibility.py。単体テスト9件（列制限、封印、最終ID、validation値非抽出、支持、仮定効果計算等）と、学習1,705試合の実行を別途確認した。

再実行はリポジトリ直下から既存の .venv-research を使用し、scripts/phase_k_n0_pre_feasibility.py に --base（固定分割と封印済み資料のある外部ディレクトリ）と --output（未作成の事前監査フォルダ）を指定。公開済みフォルダを指定した場合は入口で停止する。

マニフェストは両保存先のCSV・新規Markdown・監査コード・テストを登録する。自己参照ファイルを除外して作成し、検証後のマニフェストSHAは最終報告に控える。既存の入力は [evidence_index.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/evidence_index.csv>) と [data_availability_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/data_availability_audit.csv>) に版・確認範囲・指紋を記録。

### Markdown

- [phase_k_n0_pre_10_hypothesis_feasibility.md](phase_k_n0_pre_10_hypothesis_feasibility.md)
- [phase_k_n0_pre_1_data_availability.md](phase_k_n0_pre_1_data_availability.md)
- [phase_k_n0_pre_2_sample_size.md](phase_k_n0_pre_2_sample_size.md)
- [phase_k_n0_pre_3_common_support.md](phase_k_n0_pre_3_common_support.md)
- [phase_k_n0_pre_4_state_history_validation.md](phase_k_n0_pre_4_state_history_validation.md)
- [phase_k_n0_pre_5_unexpected_outcome_feasibility.md](phase_k_n0_pre_5_unexpected_outcome_feasibility.md)
- [phase_k_n0_pre_6_observation_opportunities.md](phase_k_n0_pre_6_observation_opportunities.md)
- [phase_k_n0_pre_7_persistence_feasibility.md](phase_k_n0_pre_7_persistence_feasibility.md)
- [phase_k_n0_pre_8_power_analysis.md](phase_k_n0_pre_8_power_analysis.md)
- [phase_k_n0_pre_9_data_independence.md](phase_k_n0_pre_9_data_independence.md)
- [phase_k_n0_pre_analysis_plan.md](phase_k_n0_pre_analysis_plan.md)
- [phase_k_n0_pre_handoff.md](phase_k_n0_pre_handoff.md)
- [phase_k_n0_pre_priority_hypotheses.md](phase_k_n0_pre_priority_hypotheses.md)
- [phase_k_n0_pre_research_checklist.md](phase_k_n0_pre_research_checklist.md)
- [phase_k_n0_pre_researcher_decision_sheet.md](phase_k_n0_pre_researcher_decision_sheet.md)
- [phase_k_n0_pre_results.md](phase_k_n0_pre_results.md)
- [phase_k_n0_pre_unresolved_issues.md](phase_k_n0_pre_unresolved_issues.md)
- [phase_k_review_integrated_research_design.md](phase_k_review_integrated_research_design.md)
- [phase_k_review_integration_1_definition_alignment.md](phase_k_review_integration_1_definition_alignment.md)
- [phase_k_review_integration_2_audit_resolution.md](phase_k_review_integration_2_audit_resolution.md)
- [phase_k_review_integration_3_hypothesis_integration.md](phase_k_review_integration_3_hypothesis_integration.md)
- [phase_k_review_integration_4_approach_integration.md](phase_k_review_integration_4_approach_integration.md)
- [phase_k_review_integration_5_analysis_specifications.md](phase_k_review_integration_5_analysis_specifications.md)
- [phase_k_review_integration_6_evaluation_criteria.md](phase_k_review_integration_6_evaluation_criteria.md)
- [phase_k_review_integration_analysis_plan.md](phase_k_review_integration_analysis_plan.md)
- [phase_k_review_integration_results.md](phase_k_review_integration_results.md)

### CSV

- [approach_integration_mapping.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/approach_integration_mapping.csv>)
- [audit_resolution_status.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/audit_resolution_status.csv>)
- [evaluation_criteria_candidates.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/evaluation_criteria_candidates.csv>)
- [existing_new_hypothesis_mapping_integrated.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/existing_new_hypothesis_mapping_integrated.csv>)
- [historical_result_version_inventory.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/historical_result_version_inventory.csv>)
- [integrated_analysis_specifications.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/integrated_analysis_specifications.csv>)
- [integrated_audit_issues.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/integrated_audit_issues.csv>)
- [integrated_hypothesis_master.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/integrated_hypothesis_master.csv>)
- [primary_endpoint_candidates.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/primary_endpoint_candidates.csv>)
- [research_definition_alignment.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/research_definition_alignment.csv>)
- [censoring_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/censoring_audit.csv>)
- [common_support_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/common_support_audit.csv>)
- [covariate_balance_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/covariate_balance_audit.csv>)
- [data_availability_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/data_availability_audit.csv>)
- [data_split_independence_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/data_split_independence_audit.csv>)
- [decision_risk_set_feasibility.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/decision_risk_set_feasibility.csv>)
- [event_count_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/event_count_audit.csv>)
- [evidence_index.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/evidence_index.csv>)
- [feature_availability_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/feature_availability_audit.csv>)
- [hypothesis_feasibility.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/hypothesis_feasibility.csv>)
- [minimum_detectable_effect.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/minimum_detectable_effect.csv>)
- [observation_opportunity_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/observation_opportunity_audit.csv>)
- [persistence_followup_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/persistence_followup_audit.csv>)
- [power_analysis.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/power_analysis.csv>)
- [priority_hypothesis_assessment.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/priority_hypothesis_assessment.csv>)
- [researcher_decision_items.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/researcher_decision_items.csv>)
- [same_player_comparison_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/same_player_comparison_audit.csv>)
- [sample_attrition_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/sample_attrition_audit.csv>)
- [sample_size_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/sample_size_audit.csv>)
- [state_history_timing_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/state_history_timing_audit.csv>)
- [unexpected_outcome_feasibility.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/unexpected_outcome_feasibility.csv>)
- [unresolved_issues.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/unresolved_issues.csv>)
- [velocity_exclusion_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/velocity_exclusion_audit.csv>)
- [artifact_manifest.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/artifact_manifest.csv>)

[引継ぎ](phase_k_n0_pre_handoff.md) · [研究者の判断シート](phase_k_n0_pre_researcher_decision_sheet.md)
