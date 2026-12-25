# K-R3-4 総合結果

**B（条件付き完了）**。主要150比較で補正後の改善2件、悪化2件、判定保留146件。 固定起点の1〜5PAは改善0件、6〜10PAは改善1件。 実証上の評価は **R2候補（限定された追加予測価値）**。

| dataset_split | rows | games | score | reach |
| --- | --- | --- | --- | --- |
| train | 62444 | 1376 | 62433 | 62444 |
| validation | 17240 | 364 | 17236 | 17240 |

| domain | family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | linear | BM00 | BM05 | 7.90683e-05 | -0.000230113 | 0.000398942 | 0.837175 | unconfirmed |
| score | hist | BM00 | BM05 | 7.76749e-05 | -0.000131976 | 0.000285366 | 0.759568 | unconfirmed |
| reach | linear | BM00 | BM05 | 5.13444e-05 | -7.04496e-05 | 0.000188535 | 0.737651 | unconfirmed |
| reach | hist | BM00 | BM05 | -0.000117255 | -0.000315344 | 8.40357e-05 | 0.654146 | unconfirmed |
| strikeout | linear | BM00 | BM05 | 3.55987e-05 | -3.17758e-05 | 0.000106168 | 0.671937 | unconfirmed |
| strikeout | hist | BM00 | BM05 | 0.000158185 | -0.000146654 | 0.00045292 | 0.671937 | unconfirmed |
| batter_action | linear | BM00 | BM05 | -0.000126199 | -0.00040418 | 0.00014073 | 0.715654 | unconfirmed |
| batter_action | hist | BM00 | BM05 | -0.000248957 | -0.000618913 | 9.86108e-05 | 0.576874 | unconfirmed |
| pitcher_action | linear | BM00 | BM05 | 0.000113924 | -0.000181893 | 0.000410684 | 0.737651 | unconfirmed |
| pitcher_action | hist | BM00 | BM05 | 0.00404142 | 0.000776855 | 0.00736374 | 0.20466 | unconfirmed |

独立監査 19/19。既存を含むテスト 243件、失敗・エラー 0件、スキップ 16件。K-R3-4の数学テストの個別結果は `vector_tests.log`。

最終360試合のY内容アクセス0。成果物は `output/phase_k_r3_4_vector_momentum_analysis_20261225/`。正式な強度や発生閾値の採用は保留。残存事項は[引継ぎ](phase_k_r3_4_handoff.md)。

### 解釈上の要点

- 平均球速の改善はBM09を基準とした結果。BM11とBM00の損失差は0で、Sへの増分は得られなかった。
- 得点h6のスカラーに対する増分は孤立した結果。FはW/R平均なので、BM14は基礎情報に線形従属があり、線形正則化の違いも候補となる。
- 攻守の探索的比較で補正後改善 3/10 件。次の守備PAの選択とその時点の状況変化を含み、効果の識別には新しい比較が必要。
- 出力先移動による再構築テストのスキップ16件は、実体の指定後に16/16件が成功。
- 固定起点の3目的変数×10予測先を元の完了PA順と照合し、2,234,521件で不一致0。
- 作業ブランチ `development_19`。HEAD と main は `07bed92`、引継ぎ元 `development_18` は `0a53023`。変更は未コミット。

### 資料索引

- [事前分析仕様](phase_k_r3_4_analysis_plan.md)
- [前工程との接続](phase_k_r3_4_previous_results_review.md)
- [BQ01〜BQ10](phase_k_r3_4_hypothesis_specifications.md)
- [データ監査](phase_k_r3_4_data_audit.md)
- [BV01〜BV11の仕様](phase_k_r3_4_vector_specifications.md)
- [数学的検証](phase_k_r3_4_mathematical_validation.md)
- [軌跡と同状態の比較](phase_k_r3_4_trajectory_analysis.md)
- [距離と類似性](phase_k_r3_4_distance_similarity_analysis.md)
- [PCAとUMAP](phase_k_r3_4_dimension_reduction.md)
- [クラスタと将来結果](phase_k_r3_4_clustering_analysis.md)
- [情報衝突](phase_k_r3_4_information_loss_analysis.md)
- [現在状態調整後の関連](phase_k_r3_4_history_dependence_analysis.md)
- [評価・多重性・検出限界](phase_k_r3_4_statistical_analysis.md)
- [対応予測](phase_k_r3_4_prediction_results.md)
- [条件・強度・攻守](phase_k_r3_4_condition_analysis.md)
- [固定起点の持続性](phase_k_r3_4_persistence_analysis.md)
- [蓄積・増幅・減衰・反転](phase_k_r3_4_momentum_dynamics.md)
- [情報量を揃えたアブレーション](phase_k_r3_4_ablation_analysis.md)
- [学習標本への感度](phase_k_r3_4_stability_analysis.md)
- [合成データと対照](phase_k_r3_4_synthetic_validation.md)
- [限界と原因の切り分け](phase_k_r3_4_failure_diagnosis.md)
- [研究定義への適合性](phase_k_r3_4_definition_validation.md)
- [K-R3-5への引継ぎ](phase_k_r3_4_handoff.md)
