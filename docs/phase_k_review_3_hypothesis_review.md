# K-Review-3 仮説と検証結果の整理

F36・P12・BQ10・PQ15で計**73仮説ID**。P06とP10の3追加枝を別行で保存し、K-R1・R2の11の研究上の問いを別登録したため台帳は87行。研究上の問いの索引は今回の参照用で、元の仮説IDではない。Jのイベント・介入・行動比較やKのモデル比較は統合結果表で追える。F/T/N、BV/PV、Mの採否とV01〜V18は方法・妥当性の軸として別管理した。

| 仮説 | 枝 | 内容 | 評価 | q | 後続照合 |
| --- | --- | --- | --- | --- | --- |
| F10 | — | チャンスまでの球数 | negative_association | 0.0207271326575 | [{"effect":null,"ci_low":null,"ci_high":null,"q_value":null,"status":"insufficient_overlap"}] |
| F20 | — | 連続出塁 | negative_association | 0.0207271326575 | [{"effect":0.0224401047,"ci_low":-0.0058283699,"ci_high":0.0507085794,"q_value":0.3420986257,"status":"estimated"}] |
| F21 | — | 連続奪三振 | positive_association | 0.0245648157142 | [{"effect":0.6925741372,"ci_low":0.4500605707,"ci_high":0.9350877037,"q_value":0.0000008704,"status":"estimated"}] |
| F26 | — | 本塁打後Swing% | positive_association | 0.0207271326575 | [{"effect":-0.0272880809,"ci_low":-0.0792506597,"ci_high":0.0246744979,"q_value":0.6066854694,"status":"estimated"}] |
| F27 | — | 連続凡退後Chase% | positive_association | 0.00208241393853 | [{"effect":0.0203469135,"ci_low":0.0038322922,"ci_high":0.0368615348,"q_value":0.109523407,"status":"estimated"}] |
| P07 | — | 連続無失点登板は現在状態を調整しても次回登板結果と関連する | 特定仕様の追加予測価値 | 0.9282976376541309 | K-R3-5/PQ08・12は別集団・別仕様の無失点 |
| P09 | — | 投手交代直後の成功・失敗によって試合の軌跡が異なる | 比較条件不足 | 1.0 | P01_P12_crosswalk.csv |
| P10 | A | ブローンセーブ後は後続投手や味方打者の行動が変化する | 回顧的整列で部分検証 | 0.9466965773399147 | P01_P12_crosswalk.csv |
| P10 | B | ブローンセーブ後は後続投手や味方打者の行動が変化する | 回顧的整列で部分検証 | 0.9466965773399147 | P01_P12_crosswalk.csv |
| P11 | — | RE24による期待以上の失点抑制は単純な無失点とは異なる情報を持つ | 比較条件不足 | 1.0 | P01_P12_crosswalk.csv |

Fの5件は学習内探索。F10とF20では未調整と調整後で方向が変わる。F21の投手内感度は95%区間が0を含み、Jで対応した球速は別の目的変数。F26：Jの同一イベント直後の初球Swingは−2.73pp、q=.6067。F27：Jでは+2.03pp、q=.1095。F20のJ比較は行動に対象を変更。F30〜32の厳密条件では共通支持域と分母が不足した。P07は複合昇格の予測に限った有用性があり、P07の単独関連と無失点連続の因果は別。P10は正式な前向き機会の比較が未成立。P11は連続補助を二値主の成立と数えない。

条件、帰無・対立、効果、CI、p/q、後続比較は元資料に記録された範囲で保存し、空欄を推測で補完しなかった。台帳の元文について、F/BQ/PQは登録表の記述、Pは修復工程の正式仮説文を採用し、実際に評価したr3の入口・対象・結果を別欄に残した。 [36仮説](hypotheses_36.md) · [P正式仕様](phase_k_r3_2_r_pitcher_hypothesis_specifications.md) · [hypothesis_master.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/hypothesis_master.csv) · [research_results_master.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_1_8_20261225/research_results_master.csv)
