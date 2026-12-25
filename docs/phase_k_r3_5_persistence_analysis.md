# K-R3-5 固定起点・打ち切り・時間尺度

h1は起点直後の最初の投球・完了PA・登板。登板h1は現在登板の開始直後に続く当該登板結果。h2以降は同一投手の次の登板。PAは同一登板を維持し、混在打席の結果は欠測とする。未来のイベントが発生しない場合は打ち切り。投球1〜5球を主に、6/8/10/12/16/20球を補助として確認。共通h5適格集団と次の本人守備イニングを別に集計。

| analysis | target | baseline | model | train | validation | difference | ci_low | ci_high | q_value | judgment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pa_h1_5 | strikeout_h1 | PM00 | history | 43069 | 11288 | -0.000219 | -0.000370647 | -7.81023e-05 | 0.0456086 | improved |
| pitch_h1_5 | velocity_h1 | PM00 | history | 89463 | 23905 | -0.736192 | -0.951761 | -0.558727 | 3.26359e-13 | improved |
| pitch_h1_5 | velocity_h2 | PM00 | history | 86668 | 23146 | -0.764815 | -0.971366 | -0.594811 | 2.42409e-14 | improved |
| pitch_h1_5 | velocity_h3 | PM00 | history | 83859 | 22411 | -0.719047 | -0.916154 | -0.567085 | 3.60921e-15 | improved |
| pitch_h1_5 | velocity_h4 | PM00 | history | 81010 | 21655 | -0.68868 | -0.877842 | -0.533472 | 2.75714e-14 | improved |
| pitch_h1_5 | velocity_h5 | PM00 | history | 78335 | 20934 | -0.64135 | -0.85286 | -0.469484 | 4.08906e-11 | improved |
| pitch_h6plus | velocity_h6 | PM00 | history | 75637 | 20204 | -0.692858 | -0.892195 | -0.526835 | 1.0007e-12 | improved |
| pitch_h6plus | velocity_h8 | PM00 | history | 70432 | 18827 | -0.601037 | -0.795207 | -0.443513 | 6.77791e-11 | improved |
| pitch_h6plus | velocity_h10 | PM00 | history | 65753 | 17532 | -0.644044 | -0.8511 | -0.472179 | 1.39992e-10 | improved |
| pitch_h6plus | velocity_h12 | PM00 | history | 61453 | 16385 | -0.534249 | -0.715101 | -0.386435 | 1.84568e-10 | improved |
| pitch_h6plus | velocity_h16 | PM00 | history | 54387 | 14483 | -0.470539 | -0.638316 | -0.333305 | 3.40498e-09 | improved |
| pitch_h6plus | velocity_h20 | PM00 | history | 48830 | 12970 | -0.404807 | -0.568559 | -0.28609 | 9.25246e-09 | improved |
| pitch_common_h5 | velocity_h1 | PM00 | history | 78333 | 20931 | -0.665317 | -0.861585 | -0.498916 | 2.32704e-12 | improved |
| pitch_common_h5 | velocity_h5 | PM00 | history | 78333 | 20931 | -0.632821 | -0.829963 | -0.469619 | 3.2506e-12 | improved |
| pitch_h1_5 | zone_h1 | PM00 | history | 89425 | 23901 | -0.00048227 | -0.000844906 | -0.000121402 | 0.0136082 | improved |
| pitch_h1_5 | zone_h2 | PM00 | history | 86642 | 23137 | -0.000452155 | -0.000809403 | -0.000128524 | 0.0139422 | improved |
| pitch_common_h5 | zone_h1 | PM00 | history | 78183 | 20900 | -0.000420934 | -0.000808897 | -2.87052e-05 | 0.0396137 | improved |
| appearance_h1_5 | zero_h1 | PM00 | history | 11059 | 3024 | -0.00406803 | -0.0070207 | -0.00111266 | 0.0228793 | improved |
| appearance_h1_5 | zero_h5 | PM00 | history | 8683 | 1274 | -0.00726028 | -0.0117844 | -0.00310008 | 0.00728217 | improved |
| appearance_common_h5 | zero_h1 | PM00 | history | 8683 | 1274 | -0.00593084 | -0.0101176 | -0.00192953 | 0.00369384 | improved |
| appearance_common_h5 | zero_h5 | PM00 | history | 8683 | 1274 | -0.00726028 | -0.0117844 | -0.00310008 | 0.00291287 | improved |

### 次の本人守備イニングの最初のPA

| target | baseline | model | train | validation | difference | ci_low | ci_high | q_value | judgment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| next_reach | PM00 | PM05 | 31026 | 8038 | -9.35596e-05 | -0.000409934 | 0.000196029 | 0.54054 | unconfirmed |
| next_strikeout | PM00 | PM05 | 31026 | 8038 | 5.47631e-05 | -6.90607e-05 | 0.00017788 | 0.54054 | unconfirmed |

### 投手別プロフィールとIDを加えた球速

| target | baseline | model | train | validation | difference | ci_low | ci_high | q_value | judgment |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| velocity_h1 | PM00 | PM08 | 85795 | 23198 | -0.0336299 | -0.0418774 | -0.0251766 | 1.61743e-14 | improved |
| velocity_h2 | PM00 | PM08 | 83147 | 22467 | -0.033689 | -0.0431922 | -0.025367 | 3.63025e-13 | improved |
| velocity_h3 | PM00 | PM08 | 80486 | 21768 | -0.0346618 | -0.0438995 | -0.0258507 | 2.89096e-13 | improved |
| velocity_h4 | PM00 | PM08 | 77793 | 21045 | -0.0306487 | -0.0386688 | -0.0223627 | 1.86117e-12 | improved |
| velocity_h5 | PM00 | PM08 | 75246 | 20351 | -0.0250338 | -0.0339866 | -0.014789 | 2.14702e-07 | improved |
| velocity_h10 | PM00 | PM08 | 63318 | 17089 | -0.0326901 | -0.0407523 | -0.0250623 | 3.90988e-15 | improved |
| velocity_h20 | PM00 | PM08 | 47306 | 12712 | -0.0102808 | -0.0185176 | -0.00223033 | 0.0129385 | improved |

| unit | target | h | origins | observed | rate | starter_rate | reliever_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| pa | reach | 1 | 11288 | 11288 | 1 | 1 | 1 |
| pa | reach | 5 | 11288 | 7744 | 0.686038 | 0.738745 | 0.300957 |
| pa | reach | 10 | 11288 | 4751 | 0.420889 | 0.466915 | 0.084621 |
| pitch | velocity | 1 | 23905 | 23905 | 1 | 1 | 1 |
| pitch | velocity | 5 | 23905 | 20934 | 0.875716 | 0.951352 | 0.755418 |
| pitch | velocity | 10 | 23905 | 17532 | 0.733403 | 0.889623 | 0.484937 |
| pitch | velocity | 20 | 23905 | 12970 | 0.542564 | 0.768481 | 0.183247 |
| appearance | zero | 1 | 3024 | 3024 | 1 | 1 | 1 |
| appearance | zero | 5 | 3024 | 1274 | 0.421296 | 0.135593 | 0.508636 |

起点を固定した後の予測を更新していない。時計を変更しても半減期の定義を混ぜない。理論上の減衰率.7は約1.94PAで半分になる。実証上の半減期は、選択と介在情報を分離できる条件が不足。登板間h5は残留して登板する投手の選択を受ける。日数の分布は `appearance_horizon_days.csv`。
