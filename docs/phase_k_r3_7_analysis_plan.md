# 分析計画

K-R3-7、2026-12-24、development_17、HEAD/main 6f33a46。研究定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。

固定学習1705、検証364、保護360。初期328試合のRE/LI/N02を参照、後続1377試合の適格起点のみ予測学習。主要5領域h1線形/非線形、得点数別、h1〜5/h6〜10別、感度・アブレーション別ファミリー。対応試合bootstrap300、BH。学習2 expanding foldでρ選択、領域別相対損失平均で共通候補。連続ρは代表20PA限定。標準化は各学習部のみ。

| scope | clock | origin | rule |
| --- | --- | --- | --- |
| primary | completed PA | before physical first pitch; previous bundle post | runner-only adds value, delta=0 |
| supplement | seconds | previous end to next start | UTC, negative or nonmonotonic windows excluded |
| supplement | physical pitches | prior pitch in same appearance | pitcher WPA; next velocity outcome |
| supplement | personal appearance | prior completed appearance/date | same-day origin excluded |
| supplement | half inning | boundary reset/partial/continue | distinct from censor at game end |

未知Cで観測区間打ち切り、次の既知区間を再初期化。全試合累積はprefixに限定。5連続完了PA主共通集団、20同一情報範囲感度。未知未来は0としない。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
