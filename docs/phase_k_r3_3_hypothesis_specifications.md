# P01〜P12の実装仕様

| id | unit | exposure | outcome | eligibility | primary |
| --- | --- | --- | --- | --- | --- |
| P01 | half | zero_runs | score | prior full defensive half complete; next own attack exists; normal innings | True |
| P02 | half | three_up | score | zero runs; strict 3-up vs observed runner; normal innings | True |
| P03 | half | risp | score | zero runs; RISP before actual play vs no RISP; normal innings | True |
| P04 | half | terminal_K | first_swing | zero runs; terminal K vs batted-ball out; first physical target pitch known | True |
| P05 | appearance | fireman | reach | relief with inherited runners resolved by exit or scored during stint; next distinct same-team pitcher first pure PA | True |
| P06-A | appearance | attack_scored | save | retrospective official save or blown save; prior attack observed | False |
| P06-B | appearance | attack_scored | lead_maintained | entry-only proxy; common four-model cohort | True |
| P06-C | appearance | attack_scored | runs | entry-only proxy; common four-model cohort | False |
| P07 | appearance | streak2 | zero | current appearance with >=2 completed prior appearances; observed actual runs | True |
| P08 | half | max_LI | score | zero-run completed half; maximum pre-play empirical LI continuous; upper/lower training median sensitivity | True |
| P09 | change | first_no_reach | score | first completed pure PA after change; strict post-PA state support; withheld if absent | True |
| P10-A | half | BS | first_swing | official BS retrospective / aligned B1 non-BS, no prior BS, observable equivalent lead-loss context | True |
| P10-B | appearance | BS | strike_rate | official BS retrospective / aligned B1 non-BS, no prior BS, observable equivalent lead-loss context | True |
| P11 | segment | positive_DRE | score | partial segment ending three outs, binary sign no support; continuous overlap sensitivity | True |
| P12 | half | zero_runs | score | full defensive half by one pitcher only; role x zero-run interaction | True |

旧正式仮説の全文は phase_k_r3_2_r_pitcher_hypothesis_specifications.md を参照。上表はその検証実装。P06の公式判定と研究上の登板開始時適格性を分離する。
出力先：`output/phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3/`（実体は移動後のdataのコピー）。表の全精度は各CSVを参照。
