# K-N4-Correction 統合再監査

**総合B（条件付き完了）。K-N5準備B、結果開封C。** 2026年の物理分離された学習1,705試合で修正対象を再計算した。第三者原資料7件を読み、追補01〜03を優先。第三者が確認した144/395登録行と、今回の照合・実行を別記した。

> 流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。

| 工程 | 結果 |
|---|---|
| 1 | Q01〜Q21の原文、最新出典、実装結果、未解決・再監査状態を登録 |
| 2 | 12入力の実読込み、日付・試合・PAの排他性、速度来歴。過年度の未使用性は保留 |
| 3 | 半回の欠測と局所支持、K-N3とK-N4の重複、全PAのU、失点と出塁を同時に調整した感度 |
| 4 | 初実投球、未知半回、Zone欠測を修正。公式全記録と正式A05/A06は保留 |
| 5 | 加重セル固定効果を明示WLSで検算。依存、観測選択、多重性を別管理 |
| 6 | 帰無、持続、連続、希少、欠測などを各設定2,000反復で較正 |
| 7 | 同型有限行列で旧matmul警告を再現し、安定経路と別解を検算。内部原因は未確定 |
| 8 | T01/T03/T06を分離。非ppの32倍率をNA。必要量は検定族と収率の感度 |
| 9 | 142仮説・旧87仕様・189対応を保持。結果別台帳、F/JとGeminiの出典照合 |
| 10 | 旧率差、同じ対象での推定器変更、測定・対象変更を分離して再評価 |
| 11 | IC01〜07（IC02a/b別）とA05/A06の条件、再監査用安全集計を保存 |

K-N3の+1.613 ppとK-N4の+1.507 ppは再計算で一致。後者を全実PAのUが揃う半回かつ局所支持に限ると+1.241 pp［+0.138、+2.344］、9,325件、修正族の補正後は不確実。共通の支持6,277件では5PA +1.758［−0.006、+3.522］、半回平均 +1.314［−0.138、+2.766］。失点と被出塁率を調整したUの区間は−12.07〜+15.94 ppに広がった。

二値脱出の旧−2.973 ppを保持。旧加重調整−2.895に対し、修正後−2.887［−6.345、+0.572］。完全な公式イベント列が証明された半回は0で、厳格仕様は保留。援護と失点の主要結論、持続性の判断は変わらなかった。同じ開発年を共有するK-N3/K-N4/Geminiの一致を独立確認に数えない。

- [Q台帳](phase_k_n4_correction_audit_resolution.md)・[来歴](phase_k_n4_correction_data_provenance.md)・[測定](phase_k_n4_correction_measurement.md)・[予想外度](phase_k_n4_correction_surprise_analysis.md)
- [推論](phase_k_n4_correction_statistical_methods.md)・[合成](phase_k_n4_correction_simulation_calibration.md)・[数値計算](phase_k_n4_correction_numerical_audit.md)
- [持続](phase_k_n4_correction_persistence.md)・[必要量](phase_k_n4_correction_power_analysis.md)・[修正前後](phase_k_n4_correction_before_after.md)
- [仮説](phase_k_n4_correction_hypothesis_registry.md)・[Gemini](phase_k_n4_correction_gemini_integration.md)・[確認計画](phase_k_n4_correction_confirmation_plan.md)
- [チェックリスト](phase_k_n4_correction_checklist.md)・[再実行](phase_k_n4_correction_handoff.md)
