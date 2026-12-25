# K-N0-Pre-11〜16 総合報告・成果物索引

**B（条件付き完了）**。39候補の課題、同じ2026学習1,705試合での比較設計、群別ESSと検出力、年度利用・隔離の候補を再評価した。追加年度は未取得、利用許諾・制度差の具体的影響・実収率は未確認。主要仮説を正式確定していない。

| 工程 | 判定 | 成果 | 残る判断 |
| --- | --- | --- | --- |
| Pre-11 | B | 39件の問題を多重分類、同種追加37・設計39 | 心理・真の起用可能性・独立性は別条件 |
| Pre-12 | B | A01/05/06の28仕様を支持監査、B/C/D候補を整理 | 構造的ゼロ、前方能力・相手・味方攻撃は未構築 |
| Pre-13 | B | 旧3値再現、重みと依存の感度、標本・試合数の計画 | 36候補の必要量、実測ICC、採用すべき重みは未確定 |
| Pre-14 | B | 年度仕様・2026測定境界・許諾・参照値・容量案 | 未取得年度の実スキーマ/欠測と取得許諾を再確認 |
| Pre-15 | B | 役割分割、同じ年度の前方/過去確認、Cの凍結 | 年度・区画は未採用、独立用に必要な精度は要承認 |
| Pre-16 | B | 39再評価と2年度案、判断票 | 正式K-N0と取得には研究者の判断が必要 |

## 作業前後・範囲

ブランチ development_24 は開始から変更なし。HEADとmainは f81bcd0c1cb17b2e2dc8bf091ebeffb3b0aa127c。開始時の追跡変更・未追跡は0。前回Markdown26件・CSV34件・監査コード・テストを確認し、成果マニフェストの61件を再照合した。固定の1,705/364/360分割を維持。新規入力は学習の許可列のみ。検証364の値集計0、最終360の試合内容/X/Y読込0、新規年度データ取得0、球速使用0、未来結果の群比較・学習・予測・検定0。Git禁止操作や旧ファイルの上書きは行っていない。

## 39候補と主要比較

同種データ追加で改善する可能性があるのは37件、設計または方法の改善が必要なのは39件（重複あり）。A11の真の起用可能集合、C07の未使用確認、心理や因果、計測の同等性、構造的にあり得ない組合せは、同じ種類の試合を単に足しても解消しない。

| 仕様 | イベント群 | 対照群 | ESS E | ESS C | 無重みMDE pp | プール重みMDE pp |
| --- | --- | --- | --- | --- | --- | --- |
| A01-01 | 1051 | 268 | 1015.81 | 168.57 | 14.97 | 18.18 |
| A01-03 | 2080 | 286 | 2048.65 | 115.94 | 13.79 | 20.85 |
| A01-04 | 0 | 0 | 未算定 | 未算定 | 未算定 | 未算定 |
| A01-06 | 0 | 0 | 未算定 | 未算定 | 未算定 | 未算定 |
| A01-08 | 15 | 13 | 14.79 | 12.65 | 未算定 | 未算定 |
| A01-09 | 626 | 1011 | 430.55 | 864.04 | 11.18 | 12.98 |
| A05-01 | 15788 | 10344 | 7784.63 | 1859.0 | 2.71 | 5.52 |
| A05-03 | 12529 | 7789 | 6525.14 | 1225.37 | 3.09 | 6.66 |
| A05-04 | 802 | 716 | 739.63 | 635.87 | 11.06 | 11.63 |
| A06-01 | 3608 | 9979 | 3427.54 | 9904.45 | 4.17 | 4.26 |
| A06-04 | 3405 | 7948 | 1396.52 | 7358.93 | 4.40 | 6.29 |
| A06-05 | 1485 | 2432 | 1190.31 | 2260.9 | 7.08 | 7.71 |

A01は粗い層で対照件数が増えるが、プール対照ESSはむしろ低下。同じ選手では11人。小さな差の主検定は補助へ回す案。A05・A06は主要候補を維持する。A05はアウトの構造制約、A06は続投による選択が残る。B01はp較正、C01は四つのセルの支持、D02は制度内の分母が条件。D01はA01と同じ検定を数えない。

## 検出力・必要量

旧15.08／2.72／4.24ppは丸め前まで一致した。次表の参照は例として3pp、80%、α=.05/3、DE=2、プール重み、両方向の厳しい方。代替仕様の年相当は概算、独立年度は別に確保する。全39件の比較表は [Pre-16の本文](phase_k_n0_pre_16_feasibility_reassessment.md) を参照。B/C/Dのp・交互作用・多項や時間幅を二値の単純計画式に無理に当てなかった。

| ID | 旧MDE pp | 代替仕様 | 代替MDE pp | 目標 | 必要E | 必要C | 必要試合数 | 年度相当 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | 15.08 | A01-03 | 20.85 | 3（例示） | 100381 | 13803 | 82283 | 33.86 |
| A05 | 2.72 | A05-03 | 6.66 | 3（例示） | 61597 | 38294 | 8383 | 3.45 |
| A06 | 4.24 | A06-04 | 6.29 | 3（例示） | 14831 | 34618 | 7427 | 3.06 |

2年度を追加する案では、2024開発＋2026学習約4,135試合と、2025を未使用確認約2,430試合の候補に置く。1年確認の数学的な容量はA05約4.62pp、A06約3.56ppのMDE（厳密S＋）。3ppを検証できると前提にせず、年度の制度・分母と実用幅を決める。2026のABSと位置測定面・上下端変更のため、Zone/Chaseは制度を跨いで同列に合算しない。 [Baseball Savant CSV項目定義](https://baseballsavant.mlb.com/csv-docs) · [2026 ABSの正式発表](https://www.mlb.com/press-release/press-release-mlb-announces-abs-challenge-system-coming-to-the-major-leagues-beginning-in-the-2026-season)

## 次工程・検証

追加方針の審査に進める。実際の取得は、許諾範囲・年度別の用途・分割の隔離と監査手順を研究者が承認した後。K-N0、K-N1〜10、K-R4、Lは未着手。過去年度を独立確認にした場合、未来年度への前向き予測とは別の検証となる。

新規の監査スクリプト（scripts/phase_k_n0_pre_11_16_audit.py）と合成テスト（tests/test_phase_k_n0_pre_11_16_audit.py）を既存コードと分離。再実行は既存の.venv-researchから、未作成の--outputと固定入力を含む--baseを指定する。算定対象は許可済み学習の集計と期待値の仮定のみ。成果マニフェストは自分自身を除く37件を登録し、自己SHAは最終メッセージに控える。

### Markdown（12件、本報告を含む）

- [phase_k_n0_pre_11_16_analysis_plan.md](phase_k_n0_pre_11_16_analysis_plan.md)
- [phase_k_n0_pre_11_16_handoff.md](phase_k_n0_pre_11_16_handoff.md)
- [phase_k_n0_pre_11_16_research_checklist.md](phase_k_n0_pre_11_16_research_checklist.md)
- [phase_k_n0_pre_11_problem_classification.md](phase_k_n0_pre_11_problem_classification.md)
- [phase_k_n0_pre_12_comparison_redesign.md](phase_k_n0_pre_12_comparison_redesign.md)
- [phase_k_n0_pre_13_required_sample_size.md](phase_k_n0_pre_13_required_sample_size.md)
- [phase_k_n0_pre_14_multiyear_data_plan.md](phase_k_n0_pre_14_multiyear_data_plan.md)
- [phase_k_n0_pre_15_data_split_redesign.md](phase_k_n0_pre_15_data_split_redesign.md)
- [phase_k_n0_pre_16_feasibility_reassessment.md](phase_k_n0_pre_16_feasibility_reassessment.md)
- [phase_k_n0_pre_multiyear_recommendation.md](phase_k_n0_pre_multiyear_recommendation.md)
- [phase_k_n0_pre_updated_researcher_decision_sheet.md](phase_k_n0_pre_updated_researcher_decision_sheet.md)

### CSV（24件）

- [comparison_redesign_candidates.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/comparison_redesign_candidates.csv>)
- [data_split_candidates.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/data_split_candidates.csv>)
- [discovery_confirmation_sample_requirements.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/discovery_confirmation_sample_requirements.csv>)
- [effective_sample_size_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/effective_sample_size_audit.csv>)
- [evidence_index.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/evidence_index.csv>)
- [existing_power_calculation_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/existing_power_calculation_audit.csv>)
- [hypothesis_feasibility_reassessment.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/hypothesis_feasibility_reassessment.csv>)
- [hypothesis_problem_classification.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/hypothesis_problem_classification.csv>)
- [hypothesis_problem_resolution_mapping.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/hypothesis_problem_resolution_mapping.csv>)
- [multiyear_data_acquisition_plan.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/multiyear_data_acquisition_plan.csv>)
- [multiyear_recommendation_comparison.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/multiyear_recommendation_comparison.csv>)
- [multiyear_reference_value_design.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/multiyear_reference_value_design.csv>)
- [multiyear_sample_size_scenarios.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/multiyear_sample_size_scenarios.csv>)
- [power_sensitivity_analysis.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/power_sensitivity_analysis.csv>)
- [priority_hypothesis_candidates.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/priority_hypothesis_candidates.csv>)
- [redesigned_common_support_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/redesigned_common_support_audit.csv>)
- [required_games_by_hypothesis.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/required_games_by_hypothesis.csv>)
- [required_sample_size_by_hypothesis.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/required_sample_size_by_hypothesis.csv>)
- [researcher_decision_items.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/researcher_decision_items.csv>)
- [unresolved_issues.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/unresolved_issues.csv>)
- [yearly_data_availability.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/yearly_data_availability.csv>)
- [yearly_feature_compatibility.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/yearly_feature_compatibility.csv>)
- [yearly_rule_changes.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/yearly_rule_changes.csv>)
- [artifact_manifest.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_11_16_20261225/artifact_manifest.csv>)
