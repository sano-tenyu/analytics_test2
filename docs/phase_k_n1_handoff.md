# K-N2への引継ぎと再実行

正式なK-N2実証は保留。次に、許諾済み公式フィードの有無を確認し、Retrosheet IDと時刻順を突合。無投球・途中交代・球数差を解消または除外した後、未知の参照窓を固定し、未使用性と正式区画を審査。球種・位置を伴わない探索は目的と分母を再定義して承認時だけ検討。A05の長いhは時計を変えると別研究になる。追加年度の判断は正式支持と手法の較正後。

新しい空の外部RUNを使い、プロジェクト直下で以下を順に実行する。raw/build_restricted/は構築専用。Python 3.9、pandas/numpy/scipyは既存環境を使用。

    python3 -B scripts/phase_kn1_acquire.py "$RUN" 2022 2023 2024 2025
    python3 -B scripts/phase_kn1_acquire.py "$RUN" 2022 2023 2024 2025 --kind eve
    python3 -B scripts/phase_kn1_build.py "$RUN" 2022 2023 2024 2025
    python3 -B scripts/phase_kn1_substitutions.py "$RUN" 2022 2023 2024 2025
    python3 -B scripts/phase_kn1_power.py "$RUN"
    python3 -B scripts/phase_kn1_sim.py "$RUN"
    python3 -B scripts/phase_kn1_index.py "$RUN" "$PWD"
    python3 -B tests/test_phase_kn1.py "$RUN"

実行済み出力は output/phase_k_n1_retrosheet_run01。合成のうち正式手法の条件を満たしたとの承認は発行しない。
