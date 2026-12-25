# Integration-3 73仮説と39候補の統合

F36・P12・BQ10・PQ15とA12・B9・C8・D10を台帳のIDで照合した。旧仕様の変種や元の記録を維持し、新しい比較に対して「同一仕様」「改善」「Y変更」「主体変更」「条件追加」「統合」「既存利用」「新仕様」「保留」「対応なし」の10区分を付けた。Fの5件だけ優先選択せず、原Y・分母を用いる再検証、修復後の同一定義、能力・相手を追加した比較、新しい目的への発展を別計画とする。

下表の数値は旧Fの標準化結果で、今回の推定や候補選択の判定値ではない。F26/27はJで対応比較したが、補正後の再現は確認されていない。F10/20/21は目的変数が異なる仕様を元の再現として数えない。P07とPQ08/PM13の無失点予測は別コホート・複合履歴として扱う。

| 旧ID | 原仮説 | 原Y | A | B | 旧差 pp | 旧q |
| --- | --- | --- | --- | --- | --- | --- |
| F10 | チャンスまでの球数 | Y_current_half_inning_score_flag | 864 | 885 | -7.46 | 0.02073 |
| F20 | 連続出塁 | Y_h1_reached | 5969 | 37258 | -3.67 | 0.02073 |
| F21 | 連続奪三振 | Y_h1_strikeout | 3977 | 38982 | 2.12 | 0.02456 |
| F26 | 本塁打後Swing% | Y_first_pitch_swing | 1893 | 26500 | 4.4 | 0.02073 |
| F27 | 連続凡退後Chase% | Y_chase_pct | 12581 | 10889 | 1.82 | 0.00208 |

[integrated_hypothesis_master.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/integrated_hypothesis_master.csv>) · [existing_new_hypothesis_mapping_integrated.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/existing_new_hypothesis_mapping_integrated.csv>)
