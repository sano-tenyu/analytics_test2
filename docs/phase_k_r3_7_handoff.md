# K-R3-8への引継ぎ

B：条件付き完了。T02/T03/T06を中心候補、T01など単純基準を維持。時間構造・0.7の共通候補は数学的値、正式寿命や採用決定は保留。

| id | classification | reason |
| --- | --- | --- |
| T01 | B | 基準・望遠和と重複、観測断点は別扱い。 |
| T02 | A | 固定区間・明瞭な解釈、直接ラグ対照。 |
| T03 | A | 共通候補ρと単純指数を保持。 |
| T04 | B | 実時刻利用可、逆転窓・時刻精度の制約。 |
| T05 | B | 正負の相殺を回避、固有減衰は未確立。 |
| T06 | A | W/R分離、同ρ線形一致、異ρ候補。 |
| T07 | B | 攻守時計・相互作用の対照、因果伝達未確立。 |
| T08 | C | 状態依存の独自価値・連続係数推定保留。 |
| T09 | B | イベント集合の記述・予測候補、重複加算回避。 |
| T10 | C | 観測遷移実施、潜在状態識別は後続。 |

| item | constraint | next |
| --- | --- | --- |
| missing | observed-segment versus full-prefix, extra-inning RE missing | coverage sensitivity |
| clock | runner-only updates and timestamp resolution | separate pitch, PA, half clocks |
| real time | 5 reverse gaps; reasons of long gaps not all confirmed | interruptions/replay/visits audit |
| rho | objectives vary, no universal rho | nested future training selection |
| identification | amplitude, normalization and coefficients confounded | fix scale, constrain amplitude |
| stability | 100 fixed parameter refits, no end-to-end selection resampling | nested R3-8 |
| persistence | no stable empirical duration | retain uncertainty and independent L |
| events | 29 exposed reversals in matched subset, sparse uncertainty; escape proxy | full event definitions and valid support |
| decision | choice-set unavailable | description only |
| latent | HMM and state-space not fitted | forward filtering in future |
| reference | WE provenance opaque, fixed early reference | expanding reference sensitivity |
| controls | real history exchange unvalidated | valid matched control or synthetic |
| scope | representative 5 domains plus count/pitch/appearance | remaining targets in R3-8 |
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
