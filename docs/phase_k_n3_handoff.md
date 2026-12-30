# K-N3の再現と引継ぎ

固定済みのK-N2出力と2026学習専用H2/J入力があるリポジトリルートで実行。Python 3.9、NumPy、pandas、SciPy、scikit-learn、matplotlib。NEW_OUTは新規ディレクトリ。出力先は既存の外部データ保管規則に従う。

```sh
python3 -B scripts/phase_kn3_run.py . "$NEW_OUT" --design config/phase_kn3.json
python3 -B scripts/phase_kn3_links.py "$NEW_OUT"
python3 -B scripts/phase_kn3_report.py . "$NEW_OUT"
python3 -B tests/test_phase_kn3.py "$NEW_OUT"
```

同一時計内の出塁予測に大きな追加価値は確認できず、広い同チーム時計の幅の狭い結果と、精度が足りない介入・行動率差を分けて引き継ぐ。最初に起点と未来PAのキー、独立年度の分母、比較可能な最小差を固定。攻守交代の初球スイング候補は初物理球、重複する視点、打順・投手・役割の調整仕様を固定してから評価する。

学習時にはこの環境の線形演算にRuntimeWarningが出た。学習外予測の有限値を検査し、共通の比較表を試行間で照合した。HSTの共通時点は最終実行でh1・h3・h5の全結果が存在する定義に修正した。次打席の状態を追加するT08感度は初回の主結果確認後に登録し、別欄に保存した。独立確認・K-R4・Lは未実施。

有限値と履歴枠別の除外を再計算する場合は `python3 -B scripts/phase_kn3_audit.py "$NEW_OUT"`。独立した再実行フォルダがある場合は `--repeat` に指定して共通9表を比較する。
