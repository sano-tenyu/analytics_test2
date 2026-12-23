# 既存結果との比較

| domain | conclusion | n |
| --- | --- | --- |
| batter_behavior | lower_loss | 2 |
| batter_behavior | not_confirmed | 16 |
| pitcher_behavior | not_confirmed | 18 |
| reach | not_confirmed | 18 |
| score | not_confirmed | 18 |
| strikeout | not_confirmed | 18 |

R2の得点・出塁・三振の主要54比較は改善0。打者行動18比較中2改善、投手行動18比較では改善0。今回P07の登板間履歴による予測改善は独立最終試合で未確認。P12の悪化は履歴の一律追加の難しさを示す。Fの36仮説の再実行やK-R3-0の原資料との直接比較は未実施。J/K/R2でのPA・投球の結果との対象・時点の違いを考慮。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。
