# 分析パイプライン

1. fetch_game.pyで開幕戦、fetch_season.pyでシーズンを日別取得する。
2. data/research_pa_2026_build/build_research_pa.pyで打席と途中イベントを作る。
3. quality_checked_20261127でprepare.py、quality_check.py、verify_and_report.pyを順に実行する。
4. sequence_build_20261127で完了打席の順を確定する。
5. state_build_20261127で最初の観測直前の現在状態Sを作る。
6. history_build_20261127で先行する打席・半回・公式イベントのHを作る。
7. future_outcome_build_20261127で未来の窓とYを作る。
8. metric_build_20261127でWE/WPA、RE/RE24、LIと指標履歴を作る。
9. scripts/run_supplement.pyで追加公式取得、終了状態・役割補完、D-1/D-2再構築、検証、監査報告を作る。

E-2の大量出力先はconfig/paths.local.jsonで指定する。推奨はiCloudの研究フォルダ内supplement_build_20261127。再計算のS/H/Yは同フォルダのrebuilt_data内に保存する。dataset_links.csvで新しい表とキーをたどる。元のA〜Eに追記しない。

学習用1,705試合、検証364試合、最終評価360試合はmetric_build_20261127/game_split_2026.csvの固定区分を維持する。
