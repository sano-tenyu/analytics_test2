# K-R3-4 蓄積・増幅・減衰・反転

学習90分位の5PA終点ノルムを閾値として、観測連続PAのみを分類。表裏交代では前回座標を同一チーム視点に変換。履歴窓の構成変化も含む。最終PA以降または非連続PAは追跡不能。閾値横断はベクトルの記述上の変化であり、研究上の発生・消失時点は未確定。

| dataset_split | transition | n | games | score | amplified | reinforcing | margin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| validation | exit | 635 | 279 | 0.129134 | 0.20315 | 0.174803 | -0.351181 |
| validation | onset | 649 | 298 | 0.14792 | 0.933744 | 0.878274 | 0.510015 |
| validation | remain_large | 831 | 238 | 0.134777 | 0.525872 | 0.525872 | 0.203369 |
| validation | remain_small | 13979 | 364 | 0.0695329 | 0.47972 | 0.384434 | -0.02189 |
| validation | reversal | 1 | 1 | 0 | 1 | 1 | 4 |
| validation | unobserved_previous | 1141 | 364 | 0.0797546 | 0.493427 | 0.381245 | -0.304119 |
