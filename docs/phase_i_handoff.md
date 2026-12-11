# 作業IからJ/Kへの引継ぎ

作業IはA：作業I完了。主Y2/Y4の安定した履歴上乗せ改善は未確認。定義・選択モデルは変更していない。J以降は未開始。

出力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/phase_i_existing_model_comparison_20261211`。H2基盤：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/history_model_repair_20261211_r2`。必須：i_plan_frozen.json、i_main_comparison.csv、i_state_sensitivity.csv、i_history_set_comparison.csv、i_provisional_M_validation.csv、i_provisional_M_train_oof.csv、i_indicator_definitions.csv、i_M_indicator_correlations.csv、i_36_hypotheses_correspondence.csv、監査・テスト・コード指紋。

| y_name | s | h | family | n_train | n_validation | s_loss | h_loss | difference | ci_low | ci_high | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Y1 | S0 | H7 | linear | 86816 | 19294 | 0.619907 | 0.619703 | -0.000203 | -0.000416 | 0.000006 | stable_improvement_not_confirmed |
| Y2 | S0 | H4 | hist | 84857 | 18868 | 0.484713 | 0.484888 | 0.000175 | -0.000055 | 0.000405 | stable_improvement_not_confirmed |
| Y3 | S0 | H7 | hist | 82112 | 18255 | 0.685067 | 0.684936 | -0.000131 | -0.000490 | 0.000245 | stable_improvement_not_confirmed |
| Y4 | S0 | H4 | hist | 86816 | 19294 | 0.509761 | 0.509967 | 0.000206 | -0.000149 | 0.000577 | stable_improvement_not_confirmed |
| Y5 | S0 | H7 | hist | 81989 | 18253 | 0.587127 | 0.586888 | -0.000239 | -0.000495 | 0.000019 | stable_improvement_not_confirmed |


Mは同じPAの2予測の差。分類では確率差、Y3では期待得点数差。表示上のみ分類を100倍してppとする。Yの実測値との差ではない。0付近は絶対値1e-12以下という数値同値判定に限り、流れ発生・実用効果の閾値ではない。Mが非0でも未知試合で予測が改善するとは限らず、各PAのMの推定区間も今回求めていない。

検証364試合はG/H/H2/Iで繰り返し使用している。学習に対するholdoutだが、研究全体で完全に未使用の検証ではない。95%区間は固定モデルを試合単位に300回対応復元抽出した評価標本の区間であり、モデル学習・選択の全不確実性を含まない。試合内の窓重複は試合クラスタで扱うが、試合をまたぐ同一選手・チームや時系列依存は全て反映していない。

既存指標比較は検証のみ。先行WPA/RE24は開始前既知、現在WPA/RE24は終了後の記述比較専用。両者を混ぜて説明変数にしない。OOFへ全学習参照RE/LIを付けない。Iの追加4モデルは補助で、H2の主選択を置き換えない。

J候補：個別未来PAの時間幅、公式交代31/32の時点・失点との順序・共通支持域、行動と介入。K候補：M推定不確実性、既存指標との重複と異質性、採用法。FlowWPA、新能力S、新Y、閾値、持続モデル、最終評価は未実施。モデル改善を狙う事後選択を避ける。最終360試合を引き続き保護する。
