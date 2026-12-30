# 再実行と第三者再監査

旧コードの版はK-N4 c89870b、固定監査d3de01f。修正版をphase_kn4c系の新ファイルで追加。出力は output/phase_k_n4_correction_run01。Python 3.9、NumPy、pandas、SciPy、scikit-learn、matplotlib。NEW_OUTとNEW_REPEATは未作成の別ディレクトリ、AUDIT_DIRは受領した7原資料の所在。

```sh
python3 -B scripts/phase_kn4c_run.py . "$NEW_OUT" --config config/phase_kn4_correction.json
python3 -B scripts/phase_kn4c_run.py . "$NEW_REPEAT" --config config/phase_kn4_correction.json
python3 -B scripts/phase_kn4c_registry.py . "$NEW_OUT" --audits "$AUDIT_DIR"
python3 -B scripts/phase_kn4c_audit.py . "$NEW_OUT" "$NEW_REPEAT" --audits "$AUDIT_DIR"
python3 -B scripts/phase_kn4c_sim.py "$NEW_OUT"
python3 -B scripts/phase_kn4c_figures.py "$NEW_OUT"
python3 -B tests/test_phase_kn4c.py "$NEW_OUT"
```

review_aggregate_bundleは優先順位に沿った既存の小容量安全集計を元工程ごとに保持。個票・raw・モデル・保護データは含めない。共有や送信は未実施。Q台帳、比較表、テストとハッシュ、入力契約、合成の出力を第三者再監査に用いる。独立年度の開封、K-N5実証と後続工程は未着手。
