# 作業Fの実行・Git監査

更新日2026-12-04。対象ワークスペースとGitルートはanalytics_test2、ブランチはdevelopment_2。開始時の作業ツリーはクリーンで、development_1のE-2コミットを引き継ぐことを確認した。

学習1,705試合129,289観測PA、共通対象103,808PA。品質監査の全体は2,429試合184,288観測PA、183,849完了PA。探索で最終評価Yを使用していない。仮説ごとの結果はdocs/phase_f_hypothesis_results.md。

新規コードはscripts/run_phase_f.py、src/explorationの7モジュール、tests/test_phase_f.py。依存関係はrequirements-phase-f.txt。READMEにFの目的、実行、分割、推定方法、保存先、結果、制約、引継ぎを追加。A〜E-2の元データはハッシュで保持を確認した。

実行した入口は研究用環境のPythonによるscripts/run_phase_f.py --config config/paths.local.json --resume。pandas/numpyは従来の版を使用し、matplotlibを追加した。全件検証110、保存後検証18、単体テスト9件が成功。主要9表は別の実行でSHA-256が一致した。

データの分布、主要結果、候補H、持続性、36仮説、方法、監査、引継ぎの各レポートと、全80図をPNG・SVGでiCloudへ保存。大量CSV、キャッシュ、画像は新規Git管理対象へ含めない。output内のローカル参照リンクでVS Codeから開ける。

今回のコード・文書・小規模サマリーを差分確認後にdevelopment_2へローカルコミットする。コミット識別子はgit logと作業終了メッセージを参照。最終Git状態も作業終了時に確認する。
