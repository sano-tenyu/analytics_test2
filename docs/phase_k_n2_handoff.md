# K-N2 再現と引継ぎ

リポジトリルートから、Python 3.9以上、pandas・NumPy・scikit-learn・SciPy・matplotlibを備えた環境で実行する。DATAは確認済みのH2とJの学習分割が存在する外部データ基点。NEW_OUTには既存の結果と衝突しない新しい外部パスを指定する。

```sh
python -B scripts/phase_kn2_analysis.py "$DATA" "$NEW_OUT"
python -B scripts/phase_kn2_report.py "$NEW_OUT"
python -B scripts/phase_kn2_finalize.py . "$NEW_OUT"
python -B tests/test_phase_kn2.py "$NEW_OUT"
```

`config/phase_kn2.json` は設計台帳で、実行時の分割・特徴量等はコードで固定。主と同じ条件で繰り返した8表のバイト一致と、合成800試行の区間確認を保存した。実データの結果に合わせたパラメータ選択は行っていない。合成の無効果シナリオの棄却率0.25%、区間カバレッジ99.75%。合成での保守性は確認したが、実データの区間を保証しない。

次工程で、同じ機会・時点・定義で比較可能な範囲を独立確認年度の集計で設計し、幅の大きい効果を狭めるための標本計画を作る。HST-01・ACT-01・D02を先に監査し、その後に発生条件候補を凍結して評価する。公式初球、球種細分類、時計ごとの追跡は実施可能性の確認が必要。K-R4・Lおよび独立確認データの実証は着手していない。
