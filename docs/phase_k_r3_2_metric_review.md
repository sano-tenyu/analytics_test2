# 指標レビュー

baseball_metric_registry.csv参照。WEの値域とWPA算術は全イベントで点検し異常0。RE/LIはsrc/baseline_models/metrics.pyのStateMetricsで再学習、REは通常回の三アウト完了半回、LIは状態群の絶対WPA平均を30件親群で縮約。RE24は得点+終了RE−開始RE、三アウトで終了RE=0。156,542観測、非終端記録0。独立した全RE/LI再推定・外部提供仕様照合は未実施。PA WPAと投球WPAを加算しない。WE/LI/REはSと情報を共有する。
