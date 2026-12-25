# K-Review-9〜13 総合報告・成果物索引

**判定 B（条件付き完了）。** A〜Dの設計、イベント・主体・結果、39仮説候補と旧73仮説の対応、分割・評価の契約、工程案を作成した。先行研究20件のうち本文・公開著者稿を確認できた文献は16件、抄録・書誌や部分確認に限られる文献は4件。イベントの実件数・共通支持・検出力、実用差の幅、未使用年度は今後の確認事項。今回の設計から流れの存在は判定していない。

## 作業前後のGitと入力

開始時のブランチは development_22、HEAD と main はいずれも 05419ec9825ec443670d58de068cfc372def6bc0。開始時に未コミット変更はなかった。今回の納品は同ブランチの新規文書20件と本報告、外部ディレクトリへの参照。既存追跡ファイルを編集せず、Gitの書き込み・リモート操作は実施していない。直接参照・照合したローカルファイルは添付指示を含む67件。参考表にだけ現れる関連資料・全外部データの再照合は行っていない。

旧レビューの32件すべてのハッシュ、統合結果7,896行×51列の損失差が確認可能な5,938行、F36仮説の効果・CI・p・qを元資料と照合。損失差の不一致と完全重複は0。Fの支持域縮小、F26/F27のJ対応での補正後未再現、K-R3-5で連続アウト/脱出後に観測された符号差、P07/PQ08の登板間複合履歴、交代による観測率減少を設計へ反映した。再利用データの結果は独立確認に数えない。 [設計診断](phase_k_review_9_research_design_diagnosis.md)

## 研究設計

|アプローチ|比較と評価|既存との差と課題|
|---|---|---|
|A 出来事起点|同じS⁻からの別結果と、同じS⁺へ到達する別経路を別々に比較。本人・後続・攻守・相手別|S⁺はイベント後条件化を伴う。適格機会と支持のある範囲を明示|
|B 予想外度|前方較正p、Y−p、実現結果の情報量、価値残差|価値WPA/RE24、重要度LI、希少性、符号を区別|
|C 条件探索|予定条件の交互作用。残差区間から逆算した候補は帰無・探索で固定し別区画で順方向評価|逆算の発見と予測・確認の分離|
|D 行動と結果|同起点で実初球Swing等と出塁・得点を別分母で記録。采配は真の選択機会を確認|行動を心理・意図・効果に読み替えない|

一次候補A01は本塁打後の後続打者の初球Swing。F26の＋4.40ppはJ対応では補正後未再現。A05は連続アウト後の次被出塁で、K-R3-5の粗調整で＋7.02pp。A06はピンチ脱出後の投手本人の次の守備における被出塁で同じく−8.32pp。すべて新設計での成立・方向は未判定。補助に投手の投球行動、予想外度、固定hの時間曲線。探索に逆算・複雑な条件。采配の選択集合不足は保留。登板間は別時計の補助研究。

球速はX/Y・派生・適格条件・重み・探索/選定から除外する。代替に対戦・投球負荷、左右・役割、先行成績、実投球の位置やカウント。既存の供給球種分類は生成系譜を監査し、球種分類なしの感度比較も設計する。観測できなくなる理由を交代、半回・試合終了、本人の機会なし、測定欠損に分ける。固定起点の方向・強度は効果量・同時区間と支持・観測割合で評価し、孤立したhや観測率の変化で持続を確定しない。

FlowWPA・LIを用いた先行研究・MLB Hot Handには重複がある。本研究の新規性候補は、同じS⁺への異なる経路、複数主体、行動・結果、異なる時計と観測機会を、共通のMLBイベント台帳と独立確認の契約で結ぶ運用。着想・式の新規性や心理・因果は未確定。 [先行研究](phase_k_review_10_literature_review.md) · [重複と新規性](phase_k_review_10_novelty_assessment.md)

## 分割、独立性、次工程

固定分割を維持。学習1,705試合内で日付境界を使い、発見・選択・内部確認を分ける案。既使用検証364試合は再現性診断。未使用年度を独立確認の候補とし、最終360試合は試合ID等の分割メタデータで保持を照合した。最終評価用の内容アクセス0。新規実証分析・モデル学習・仮説検定0。作業K-N0以降とK-R4・Lは未着手。数式・各閾値を研究者が採用する前にK-N0の仕様合意が必要。 [分割契約](phase_k_review_12_data_split_contract.md) · [承認事項](phase_k_review_9_13_handoff.md)

## 新規資料

### Markdown（21件。本報告を含む）

- [K-Review-10 先行研究の確認](phase_k_review_10_literature_review.md)
- [K-Review-10 新規性と重複](phase_k_review_10_novelty_assessment.md)
- [K-Review-11 行動・結果・意思決定](phase_k_review_11_behavior_outcome_specifications.md)
- [K-Review-11 発生条件の順方向・逆算](phase_k_review_11_condition_discovery_specifications.md)
- [K-Review-11 現在状態・履歴・時点](phase_k_review_11_current_state_design.md)
- [K-Review-11 投打イベント・主体・機会](phase_k_review_11_event_specifications.md)
- [K-Review-11 A〜Dの統合研究設計](phase_k_review_11_integrated_research_design.md)
- [K-Review-11 帰無・疑似対照](phase_k_review_11_null_control_design.md)
- [K-Review-11 持続性・打ち切り・方向](phase_k_review_11_persistence_specifications.md)
- [K-Review-11 予想外度の仕様](phase_k_review_11_unexpected_outcome_specifications.md)
- [K-Review-11 球速非依存の特徴量設計](phase_k_review_11_velocity_free_design.md)
- [K-Review-12 データ分割・隔離契約](phase_k_review_12_data_split_contract.md)
- [K-Review-12 研究主張の採用基準](phase_k_review_12_evidence_criteria.md)
- [K-Review-12 仮説登録案](phase_k_review_12_hypothesis_specifications.md)
- [K-Review-12 統計評価・多重性・検出力案](phase_k_review_12_statistical_analysis_plan.md)
- [K-Review-13 研究開始から最終評価までのチェックリスト](phase_k_review_13_research_checklist.md)
- [K-Review-13 新しい実証工程案](phase_k_review_13_research_workflow.md)
- [K-Review-9〜13 研究設計作業計画](phase_k_review_9_13_analysis_plan.md)
- [K-Review-9〜13 研究者確認事項と引継ぎ](phase_k_review_9_13_handoff.md)
- [K-Review-9〜13 総合報告・成果物索引](phase_k_review_9_13_results.md)
- [K-Review-9 既存研究の設計診断](phase_k_review_9_research_design_diagnosis.md)

### CSV（21件）

- [actor_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/actor_registry.csv) · {count:,}行
- [condition_discovery_specifications.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/condition_discovery_specifications.csv) · {count:,}行
- [current_state_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/current_state_registry.csv) · {count:,}行
- [data_split_contract.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/data_split_contract.csv) · {count:,}行
- [event_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/event_registry.csv) · {count:,}行
- [evidence_criteria.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/evidence_criteria.csv) · {count:,}行
- [existing_new_hypothesis_mapping.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/existing_new_hypothesis_mapping.csv) · {count:,}行
- [literature_comparison.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/literature_comparison.csv) · {count:,}行
- [literature_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/literature_registry.csv) · {count:,}行
- [new_hypothesis_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/new_hypothesis_registry.csv) · {count:,}行
- [novelty_assessment.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/novelty_assessment.csv) · {count:,}行
- [null_control_specifications.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/null_control_specifications.csv) · {count:,}行
- [outcome_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/outcome_registry.csv) · {count:,}行
- [persistence_specifications.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/persistence_specifications.csv) · {count:,}行
- [research_checklist.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/research_checklist.csv) · {count:,}行
- [research_design_issues.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/research_design_issues.csv) · {count:,}行
- [research_workflow.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/research_workflow.csv) · {count:,}行
- [statistical_analysis_specifications.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/statistical_analysis_specifications.csv) · {count:,}行
- [unexpected_outcome_specifications.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/unexpected_outcome_specifications.csv) · {count:,}行
- [velocity_free_feature_inventory.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/velocity_free_feature_inventory.csv) · {count:,}行
- [artifact_manifest.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/artifact_manifest.csv) · 他のCSV20件とMarkdown21件のSHA-256

CSV実体は </Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225>。プロジェクトの output に同名の参照を配置し、これまでの保存方針を踏襲する。

## 直接参照・再照合の記録

### 分割メタデータ

- [game_split_2026.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/metric_build_20261127/game_split_2026.csv>) · SHA-256 cc2bf6efd3c741d9bbc77e3980d48e7b5c07e5457c37affbf8652cf37a2f1e3e
- [allowed_games.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/allowed_games.csv>) · SHA-256 d59dc28a02a1543e10b52208b53fe836894fc3030387f037305e30aa44703ed2

### 台帳

- [artifact_manifest.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/artifact_manifest.csv>) · SHA-256 c3765d99b0b4a887db4b23782b6ee1e8ad20a1b015ec83f0cd289e37d264fa47

### 既存レビュー台帳

- [confirmed_findings.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/confirmed_findings.csv>) · SHA-256 c036810cf4dc58e1de8076c352470ce2c5f1b02cf79f1be35e489bd11b855633
- [data_feature_inventory.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/data_feature_inventory.csv>) · SHA-256 81bc83a1ddf3a41e22d37b1fe2b7a90513046a844314ad955514d66064610a99
- [definition_alignment.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/definition_alignment.csv>) · SHA-256 1ee3bebf85bfb6c0f5414b3339dd0099492e2a0a06dbe24c70935cd49842c125
- [evidence_index.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/evidence_index.csv>) · SHA-256 3fe2087a0e6fe9021e3996d5e29f6c16af2cc98050c4eee01de36649794cc59f
- [hypothesis_master.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/hypothesis_master.csv>) · SHA-256 67876f6521ffaff5e50073cf2adb7e4f8721a3ed74491d05ef97808617cae37a
- [method_inventory.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/method_inventory.csv>) · SHA-256 3b3c0a9346c5cfc243e596e0dad68649d6457190c1258d8e7f58a67dc7bbc7c2
- [negative_results.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/negative_results.csv>) · SHA-256 6a43d7e9227ce77f77ddbc34c2d44cd847d099c391103b9b3a6cabf26408f754
- [new_approach_mapping.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/new_approach_mapping.csv>) · SHA-256 9c1991e0327539a2187d97b3da9a4a1144997998120b87e02429de7d60da091d
- [research_phase_summary.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/research_phase_summary.csv>) · SHA-256 a5d5ff7807ad3e12191bac6662351c574bc9837364c94e14562c7b7c60a33d21
- [research_results_master.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/research_results_master.csv>) · SHA-256 12f5f8e78cd38c868e922fb18e12d67a66b29215e6db905649ff84f8f389a1d4
- [unresolved_issues.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/unresolved_issues.csv>) · SHA-256 2a843a60f7fb19c62b13713c84bb67ae8c277b9c7ef4090147e6fb5e390d18f5
- [velocity_usage_inventory.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/velocity_usage_inventory.csv>) · SHA-256 985d4a6cc11ba1ffac1b477edd625e4e783d55b3938fe88581186151a1c0eb2b

### 研究資料

- [README.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/README.md>) · SHA-256 37bb33bdc2cfb859396888d6477f7dbcc72acfec1955e638740b7d70b3be4619
- [貼り付けたテキスト.txt](</Users/tenyu/.codex/attachments/439d3130-0900-4fa0-9d11-5dcbf9ee433a/貼り付けたテキスト.txt>) · SHA-256 d70aab448109920e1035b2b8e51ff106516ebc343f1b7048d62afaea46cca334
- [phase_k_review_1_8_handoff.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_1_8_handoff.md>) · SHA-256 bf28203440f0fcdf5e01fa1d3d54e96f42efeaf4c719f6755a724eb131bb6deb
- [phase_k_review_velocity_exclusion.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_velocity_exclusion.md>) · SHA-256 b59052bede570c6494bc7a0b2a2efe502605836951feeb4b2a14007fa283fa83
- [phase_k_review_event_based_analysis.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_event_based_analysis.md>) · SHA-256 41b59b49d3996ebd3e7bc88d1a4a9d61e1bf7681f7775fe3472a1dc2be29a64d
- [phase_k_review_new_approach_mapping.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_new_approach_mapping.md>) · SHA-256 c5a8fbee9984373b05a17123910e5db0ab9ef6975e3781570596d7aae9d18a6b
- [phase_k_review_3_hypothesis_review.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_3_hypothesis_review.md>) · SHA-256 9d59c98ef03e10b0030143ccba6697d467bb2ee21c848343474b82799064885c
- [phase_k_review_6_confirmed_findings.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_6_confirmed_findings.md>) · SHA-256 baa090efc06caa7125a99757bf36a235ad1e433bef0511264f95ac7093c2abc1
- [phase_k_review_unexpected_outcome_analysis.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_unexpected_outcome_analysis.md>) · SHA-256 477174f132beda83478add6271eb80167f1c23e559e5538cdaa3ae1471c391c7
- [phase_k_review_condition_discovery.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_condition_discovery.md>) · SHA-256 e69c986bb8120d2d27af7cb34673e564403405c32313b81b506dfaf5a9cadb70
- [phase_k_review_8_definition_alignment.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_8_definition_alignment.md>) · SHA-256 cb504448023e6c159af16d827bc674f6c14fc3d37bee95f292e0a8e097ed2b20
- [phase_k_review_1_8_analysis_plan.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_1_8_analysis_plan.md>) · SHA-256 c09f86add1b84b71dcaf2dc3c245a32494a97b7980c777de91d5707e333ca0fe
- [phase_k_review_1_research_purpose.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_1_research_purpose.md>) · SHA-256 0866e32b2d4a7ac42489ebb544206af88504406796559a4d4fa159087394ba45
- [phase_k_review_1_8_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_1_8_results.md>) · SHA-256 3fece6fe83294cfbd7c122ae36532b8fab89486e37f52aa5c202b3f848a4d409
- [phase_k_review_2_research_history.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_2_research_history.md>) · SHA-256 9bb7d4796eebb5736fa1eddf79d6420ddb9f7cffd6aee0c2759394c8a23e6b7f
- [phase_k_review_research_checklist.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_research_checklist.md>) · SHA-256 6183453607a6562e2d1aa51a67672cadaefe7b5e783567fb03e2090d512c9d57
- [phase_k_review_7_negative_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_7_negative_results.md>) · SHA-256 a8a86eb9032fb16bdb586a387170086e1f96463d4e49b34438a519d4ceaee1e7
- [phase_k_review_4_data_feature_validation.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_4_data_feature_validation.md>) · SHA-256 63f94ac7c6363c6ab1c25f3ac10d11c466f8cadb85896212ff3ccaa94912426d
- [phase_k_review_evidence_index.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_evidence_index.md>) · SHA-256 f0b23d172099c1d5f2969fee55ab74b47879cafc6778265e876847cf142f45fc
- [phase_k_review_unresolved_issues.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_unresolved_issues.md>) · SHA-256 f542a9109e74ab0d42272d66aba0ec8fbd25b31bde4f2fe488aafc858cc61c6e
- [phase_k_review_5_methodology_validation.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_5_methodology_validation.md>) · SHA-256 437104dbbeac66a31b71aa91f299505e7f1887b67ed84119d47221b984b1fce6
- [phase_k_review_behavior_outcome_separation.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_review_behavior_outcome_separation.md>) · SHA-256 f4ed91638d87033f10caf49186159b4ec171c8909a9b6f80376a83f4717902d1
- [phase_k_r3_5_condition_analysis.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_condition_analysis.md>) · SHA-256 d69a8460bfab423e5f26d94fef7a5a4294ea41e9746c3bc0f7476b410f140b77
- [phase_k_r3_5_research_review_materials.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_research_review_materials.md>) · SHA-256 47e522ec3f0bab4b049001bbbda70a37e5828b5a73ffa673e1af3eb08d47e212
- [phase_k_r3_5_stability_analysis.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_stability_analysis.md>) · SHA-256 3b8d80ea6d4974e70cbe0c2bc2af1868b90f055fa0f517d9b206f74335582c11
- [phase_k_r3_5_persistence_analysis.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_persistence_analysis.md>) · SHA-256 993a02215149ca4625f602f9be6f779fea0b46b4d8335f257a33eb7afead3d63
- [phase_k_r3_5_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_results.md>) · SHA-256 0c93979a3a30f1f858f4ad4fab91c1a50b7104757fcdc35fadfddb1c81d8ed1a
- [phase_k_r3_5_prediction_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_prediction_results.md>) · SHA-256 2977ca9b2ec9c1a8d9d5abbf6b4a5eafbe47c880b4da4a758233619c14f23bae
- [phase_k_r3_5_analysis_plan.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_analysis_plan.md>) · SHA-256 6af7a15041b3812f036588932a3e1eadb5fcba3cbab7c193893140b540059a20
- [phase_k_r3_5_data_audit.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_5_data_audit.md>) · SHA-256 8718b7c4cadc8e3aeb68736abf8a2805e3416c84512d33c34494e2a5d5a38c11
- [research_overview.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/research_overview.md>) · SHA-256 93af2dc0b6d0cccc990bcda440f8dfb3c17dc884a9c034d3ff9dc467e8fa955c
- [research_definition.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/research_definition.md>) · SHA-256 f296018fd4db24395f751258234fbf620e0ddbb2a3bc4d02fc9e6cb365a35593
- [phase_f_methodology.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_f_methodology.md>) · SHA-256 6acc47396c3954ed6ab25c5b386762ecee67f8d8342d73c6019989a3a3b1de80
- [phase_f_hypothesis_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_f_hypothesis_results.md>) · SHA-256 2969a1e7e3c46500c44ccc9c11c02aa01f3c3aac241f5c849aeacac42f7e60cf
- [phase_j_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_j_results.md>) · SHA-256 79139c4e7a8af97e5a26a8deef1bcfb5d0a0739699c44750af3b0cc1099a55be
- [phase_k_r3_3_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_3_results.md>) · SHA-256 6810c41233ec84eec7e10d5ecb342eef9d3e68aeca732d82dcf3386a9958dcc3
- [phase_k_r3_4_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_4_results.md>) · SHA-256 e2eceecad18b826d0faacf2b96e4fed387da124dbf7a45818b66b716ea097f1b
- [phase_k_r3_8_results.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_8_results.md>) · SHA-256 070dc50b331b0b7a2ecfd06608d43479a2e210449cfb6937274fbada62836d4a
- [phase_k_r3_8_formula_specifications.md](</Users/tenyu/未来想像プロジェクト/analytics_test2/docs/phase_k_r3_8_formula_specifications.md>) · SHA-256 6c0b74c65e24643a51584d6e71eee31ad1d8077b06218cc1e55248bbb877eb89
- [pitcher_r35_prepare.py](</Users/tenyu/未来想像プロジェクト/analytics_test2/scripts/pitcher_r35_prepare.py>) · SHA-256 64bc1a99673b68a7846759ecd16b43bcb321f12e24eb2c6ffb03c90c047a108a
- [pitcher_r35_evaluate.py](</Users/tenyu/未来想像プロジェクト/analytics_test2/scripts/pitcher_r35_evaluate.py>) · SHA-256 3ef06b20ee14c2f327c3a1d5d6aae3070808912b323046dc70c2ff9dacc8abcb
- [run_phase_k_r3_8.py](</Users/tenyu/未来想像プロジェクト/analytics_test2/scripts/run_phase_k_r3_8.py>) · SHA-256 3b99deb7475700e3395bf129dc684ff43c300264ed12eea042b1f2179194f3e9
- [design.py](</Users/tenyu/未来想像プロジェクト/analytics_test2/src/history_models/design.py>) · SHA-256 4f601e109a74596eb0cc91cdae8afb63c22ec673db8f39f94fa0a9f861ef7133

### 集計

- [f_hypothesis_uncertainty.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/eda_hypothesis_build_20261204/f_hypothesis_uncertainty.csv>) · SHA-256 e5faef661ae5403f19d835290d6243ef50891d960c5d6a6be64fc59c1ea79d09
- [J4_36_hypotheses_correspondence.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_j_temporal_intervention_behavior_20261216/J4_36_hypotheses_correspondence.csv>) · SHA-256 c81db15cf57aa7afdb5ee86cc3ef0606c30c668366fc854094ecab7c2600b582
- [matched_associations.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/matched_associations.csv>) · SHA-256 84d82cea7b55db99b0d2b5a8479dc0f97be9e5390356c023e659bad5387b047b
- [prediction_comparisons.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/prediction_comparisons.csv>) · SHA-256 06f0a7e6acef5ca6a1c4a896e37914c7f85f2e71a01da720a11c99fd15d67f6d
- [prediction_loss_comparison_final.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/prediction_loss_comparison_final.csv>) · SHA-256 3865e8b24e5ad60d4e86ec6200b619879110b326894679dd65aa00fdec2dc405
- [censoring.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/censoring.csv>) · SHA-256 6f2bd49d56eb277cf85847e45e0702f6feeb4a9e2d84a9fb6ba83aab39d9bc60
- [prediction_comparisons.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_4_vector_momentum_analysis_20261225/prediction_comparisons.csv>) · SHA-256 030c90aebc96a290b8f988de72cbc2e7f8a292814c381a7383ba01873ab23771
- [literature_method_mapping.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_2_r_reconstruction_20261219/10_literature_vector_preparation/literature_method_mapping.csv>) · SHA-256 3d8abc005103d685cfa9fb88985e5c19d1ce3dd8b85c4664ba01284d5dc125f0
- [pitcher_ability_sensitivity.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_r3_5_pitcher_vector_momentum_analysis_20261225/pitcher_ability_sensitivity.csv>) · SHA-256 5227bc75101e49d75ce9d563bf4b527084a170c7e54e4a6cf3603bcdadf02d53
