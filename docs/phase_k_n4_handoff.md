# 再実行と次工程への引継ぎ

リポジトリルートでPython 3.9、pandas、NumPy、SciPy、scikit-learn、matplotlibを使用。NEW_OUTには存在しない出力ディレクトリを指定する。大規模な個票は既存外部保存規則に従う。

```sh
python3 -B scripts/phase_kn4_run.py . "$NEW_OUT" --config config/phase_kn4.json
python3 -B scripts/phase_kn4_supplement.py . "$NEW_OUT"
python3 -B scripts/phase_kn4_report.py "$NEW_OUT"
python3 -B scripts/phase_kn4_audit.py "$NEW_OUT"
python3 -B tests/test_phase_kn4.py "$NEW_OUT"
```

再実行の比較は `phase_kn4_audit.py --repeat`、警告監査は `--log` に実行ログを指定する。追加の援護点階級、座標の球種・カウント調整、相手投手の交代別、次失点の補足は主比較から分離した探索感度。初回の統合時には旧CSVのIDが84で、旧73と歴史的な11を別分類する修正を行った。率差の母集団と分析条件は変更していない。試走の予測器に収束警告があったため、前方予測の負荷列をK-N2と同じ単位に換算した。報告の予測性能は換算後の再実行値。

将来のGemini照合用には出来事ID、起点PA・イベント順、S−/S⁺、主体、T01/T06/T08、参照確率、符号付きU、重要度代理、行動と独立の結果、支持分母、試合日ブロックを共有仕様とする。実データや個票の送信は行っていない。データ不足、観測設計上の交絡、因果・心理の識別不能は別管理。K-N5以降の実証は開始していない。
