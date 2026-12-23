# 分析計画

K-R3-8、2026-12-24、development_18、HEAD/main 0fbbff0。定義「流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。」を維持。

固定1705/364/360、参照328、後期1377。厳密前5完了PA・core・起点同一・Y観測。初期チェックで14起点にrunner-only末尾カウント過剰を発見、検証結果確認前にstrict maskへ修正しCV再実行、初期学習CVを保存。学習fold内尺度、α・ρ離散/連続、基準・既存H・新F・H+F、5主要領域の線形/非線形、補助・感度・固定h1〜5と6〜10別、1000対応試合bootstrap、BH。固定前工程式N06=.5W+.5Rをρ=.7で維持。計画 analysis_contract.json、モデル仕様 model_specifications.csv。実用閾値は未確立、相対CI複数幅感度。
出力先 output/phase_k_r3_8_full_formula_validation_20261224（外部dataのコピー）。すべての個別予測、数式仕様、比較、検定と未確認結果はCSV参照。
