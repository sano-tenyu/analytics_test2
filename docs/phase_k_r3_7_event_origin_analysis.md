# イベント起点

| event | known_when | handling |
| --- | --- | --- |
| single/double/triple/HR | terminal PA | one add per union |
| walk/HBP/K/DP/error | terminal PA | one add per union |
| runs/tie/goahead | official bundle ends | overlapping labels descriptive |
| RISP escape | terminal bundle 3 outs, zero runs in bundle | proxy, full-half zero not established |
| pitching change/half change | actual boundary | state comparison, no causal inference |
| pinch hitter/runner, timeout, mound visits | official event | counts only, choices unavailable |

| event | support_strata | n | exposed | effect | ci_low | ci_high | p_value | clusters | q_value |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prior bundle state reversal | 14 | 877 | 29 | -0.039548 | -0.052156 | -0.026940 | 0.000000 | 296 | 0.000000 |

反転後の比較は曝露29件・粗い層別支持域であり名目区間を確証にしない。T09はunionのC一度のみ、固定符号比較。event_origin_summary.csvとdecision_event_registry.csvに分母・公式イベント件数。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
