# 作業H2からIへの引継ぎ

H2判定A（修正工程完了）。研究Hの主要得点予測の安定改善は未確認。Iは未開始。

正式出力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211_r2`。ローカル参照：`output/history_model_repair_20261211_r2`。
入力封印：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211/input_partitions`。G/H/H2通常読み込みには`MLB_SAFE_INPUTS_ROOT`を必須とし、test指定は停止する。

使用ファイル：h_selection_frozen.json、h_handoff_to_i.csv、h_common_comparison_sample.csv、h_predictions_train_oof.csv、h_predictions_validation.csv、h_model_registry.csv、models/、h_summary.csv。H2の同じ版を組み合わせ、旧Hの予測・対象と混在させない。

Y2/Y4はS0・H4・HGB、Y1はS0・H7・Logistic、Y3/Y5はS0・H7・HGB。42モデル再学習、85再利用、補助12モデル。h2_experiment_impact.csvに全実験の系譜がある。

主結果：

| Y | n_train | n_validation | old_S | old_H | new_S | new_H | delta | CI_low | CI_high |
|---|---|---|---|---|---|---|---|---|---|
| Y1 | 86816 | 19294 | 0.619907 | 0.619703 | 0.619907 | 0.619703 | -0.000203 | -0.000416 | 0.000006 |
| Y2 | 84857 | 18868 | 0.484713 | 0.484909 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 |
| Y3 | 82112 | 18255 | 0.685067 | 0.684936 | 0.685067 | 0.684936 | -0.000131 | -0.000490 | 0.000245 |
| Y4 | 86816 | 19294 | 0.509761 | 0.510047 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 |
| Y5 | 81989 | 18253 | 0.587127 | 0.586888 | 0.587127 | 0.586888 | -0.000239 | -0.000495 | 0.000019 |


H4補助B/C/Dは主仕様ではない。完全ケースは偏った集団。H0を含む再選択、文献比較、新S、個別h比較、M・采配・継続性はI以降で事前に設計する。今回の修正を性能改善の証明と扱わない。

最終評価360試合のYは値解析・分析利用していない。入力分離・ハッシュ検証の物理バイトI/OとY値解析を区別する。同じ364試合の検証は再利用済み。WE由来、能力調整、試合間依存、固定モデル区間等の制限は結果報告を参照。

62テスト、H2監査777、独立特徴量295、独立予測126が成功。旧成果1,380ファイルとrawはハッシュ一致。全変更はdevelopment_5の未コミット状態。詳細はphase_h2_results.md。
