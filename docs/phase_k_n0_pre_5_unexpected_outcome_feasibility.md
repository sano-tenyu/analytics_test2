# Pre-5 事前期待と予想外度の実施可能性

公式イベントと直前の状態があるため、イベント直前の事前確率pを前方に構築する見込みはある。開始日以前のデータがない選手は中立への部分プーリング候補。共通部分は回・塁・得点差・カウント、先行能力と相手は時点確認後に追加。時系列CVの学習外p、区間別較正、Brier/Log Loss、切片・傾きを案とし、今回は確率の学習・予測・較正をしていない。

Y_event−p、−log P(実現)、標準化残差、価値−事前期待価値を候補。希少性・方向・WPA/RE24・LIを別列にし、同一実現イベントのpと決定的に関係する残差・情報量を別の独立係数として解釈しない。将来の確率帯支持と極端pの処理は未確認。


[unexpected_outcome_feasibility.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/unexpected_outcome_feasibility.csv>)
