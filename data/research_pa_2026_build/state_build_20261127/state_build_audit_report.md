# 作業C　現在状態S

判定B。作業D-1へ進めます。基準は各打席で最初に観測した投球・自動判定の直前。初球前の走者移動はすでに反映されます。

| 項目 | 件数または値 |
|---|---|
| added | 46.0 |
| rows | 184288.0 |
| completed | 183849.0 |
| normal | 183781.0 |
| regulation | 181941.0 |
| extra | 2347.0 |
| large | 17147.0 |
| extreme | 32024.0 |
| near50 | 35468.0 |
| role_known | 74.0 |
| position_positive | 0.0 |
| eligible | 38.0 |
| pending | 148700.0 |
| excluded | 35550.0 |
| candidates | 148738.0 |
| missing | 0.0 |
| we_diff_rows | 0.0 |
| we_max_diff | 0.0 |
| venue_known | 74.0 |
| auto_rows | 2309.0 |
| unmeasured_actual | 369.0 |
| samples | 29.0 |

作業Bの9項目と完了部分表が一致。元列・品質・時系列は再読込で全件一致。得点補完41区間の前後をrawスコアと照合し、打席開始得点へ二重加算していません。8走者状態、24アウト走者状態を確認。主要列・派生値・先行実投球の照合詳細はstate_validation、各状態の母集団別件数はstate_summaryに収録。

攻撃WEはホームWEを攻守で変換し、保存値bat_win_expはwe_beforeに保持。WE校正、RE・LIは作業E。投球数は自動判定を除いたStatcast観測数で、公式投球数との一致は未検証。複数投手が担当した完了打席は、各投手の観測対戦数へ1回ずつ加算。公式の個人成績帰属とは別の定義です。

登録主守備位置と球場はローカルの試合別full feedを使った範囲のみ。守備位置不明は保留、ほかに確定除外条件があれば0。判定保留も履歴の打席順を構成します。用途別フラグ、完了・結果、未来参照列をモデルへ渡さず、feature_listの候補列を使います。投手負荷の有無は後で選択できます。

| check | checked | mismatches |
|---|---|---|
| raw_first/inning | 184288 | 0 |
| raw_first/inning_topbot | 184288 | 0 |
| raw_first/batter_start | 184288 | 0 |
| raw_first/pitcher_start | 184288 | 0 |
| raw_first/stand | 184288 | 0 |
| raw_first/p_throws | 184288 | 0 |
| raw_first/outs_before | 184288 | 0 |
| raw_first/home_score_before | 184288 | 0 |
| raw_first/away_score_before | 184288 | 0 |
| raw_first/bat_score_before | 184288 | 0 |
| raw_first/fld_score_before | 184288 | 0 |
| raw_first/home_we_before | 184288 | 0 |
| raw_first/we_before | 184288 | 0 |
| raw_first/balls_before | 184288 | 0 |
| raw_first/strikes_before | 184288 | 0 |
| raw_first/n_thruorder_pitcher_before | 184288 | 0 |
| raw_first/first_pitch_number | 184288 | 0 |
| raw_first/on_1b_before | 184288 | 0 |
| raw_first/on_2b_before | 184288 | 0 |
| raw_first/on_3b_before | 184288 | 0 |
| score perspective | 184288 | 0 |
| known runner state | 184288 | 0 |
| 24 states | 1 | 0 |
| WE range | 184288 | 0 |
| score interval home_score | 41 | 0 |
| score interval post_home_score | 41 | 0 |
| score interval versus start home | 41 | 0 |
| score interval away_score | 41 | 0 |
| score interval post_away_score | 41 | 0 |
| score interval versus start away | 41 | 0 |
| preserved B fields | 1 | 0 |
| dedicated state equals full table | 1 | 0 |
| export/raw/inning | 184288 | 0 |
| export/raw/inning_topbot | 184288 | 0 |
| export/raw/batter_start | 184288 | 0 |
| export/raw/pitcher_start | 184288 | 0 |
| export/raw/stand | 184288 | 0 |
| export/raw/p_throws | 184288 | 0 |
| export/raw/outs_before | 184288 | 0 |
| export/raw/home_score_before | 184288 | 0 |
| export/raw/away_score_before | 184288 | 0 |
| export/raw/bat_score_before | 184288 | 0 |
| export/raw/fld_score_before | 184288 | 0 |
| export/raw/home_we_before | 184288 | 0 |
| export/raw/we_before | 184288 | 0 |
| export/raw/balls_before | 184288 | 0 |
| export/raw/strikes_before | 184288 | 0 |
| export/raw/n_thruorder_pitcher_before | 184288 | 0 |
| export/raw/first_pitch_number | 184288 | 0 |
| export/raw/on_1b_before | 184288 | 0 |
| export/raw/on_2b_before | 184288 | 0 |
| export/raw/on_3b_before | 184288 | 0 |
| previous actual pitches | 184288 | 0 |
| export scores | 184288 | 0 |
| export attack WE | 184288 | 0 |
| export base out | 184288 | 0 |
| all input hashes | 1 | 0 |