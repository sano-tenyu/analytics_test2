# K-R3-4 BQ01〜BQ10

各仮説の帰無仮説・対象・起点・判定基準は `BQ_registry.csv`。以下の表は監査可能な結果への対応を示す。因果推論に必要な交換可能性は確認していない。

| BQ | 比較 | 根拠 |
| --- | --- | --- |
| 01 | 同じ粗い現在状態、異なる履歴 | matched_state_contrasts / balance |
| 02 | 直近5PAで順序を保持する増分 | matched_information_comparisons |
| 03 | W/Rの方向 | matched_state_contrasts |
| 04 | ベクトルの大きさ | condition_dynamics |
| 05 | 正負の分離 | BM06、BQ05 |
| 06 | WとRの分離・不一致 | BM03/04/05、BQ06 |
| 07 | 軌跡群 | cluster_summary、BQ07 |
| 08 | 攻撃・守備 | BM07、matched_information_comparisons |
| 09 | 固定起点の持続性 | persistence |
| 10 | 発生条件・変化 | transitions、boundary_dynamics |
