# 現象検証の次工程へ

2026学習専用の各テーブルを確認し、HST-01の完了PAとACT-01の実球を接続する。構築に足りない入力があれば当該仕様だけ保留、件数を揃えるために未来結果を開かない。固定折、確率の較正、時点別分母を管理する。過年のA05/A06を並行して開く条件は、公式ID・投球・sub照合、未使用性、支持の安全なセル表、推論の較正。これらは残件の担当工程で解消し、一般的なPreの反復は不要。

新規成果物はoutput/phase_k_n1_11_16_run01。再実行は安全な空の出力先を用意し、official_standings_checks.csvを含めて下記を実行。3.9以降の既存Python、pandas、numpy、scipyを利用。

    python3 -B scripts/phase_kn1_redesign_audit.py "$PWD" "$RUN"
    python3 -B scripts/phase_kn1_redesign_sim.py "$RUN"
    python3 -B tests/test_phase_kn1_redesign.py "$RUN"

設計集計のみを使用。2022〜25の構築専用内容、2026最終、既存モデルと実データ学習はこの再実行に不要。保留事項は工程台帳と品質監査に記録した。
