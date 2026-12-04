# Hへの引継ぎ

| y_name | priority | model_id | feature_set | linear_comparator | nonlinear_comparator |
|---|---|---|---|---|---|
| Y1 | secondary | linear_S0 | S0 | linear_S0 | hist_S0 |
| Y2 | primary_A | hist_S0 | S0 | linear_S1 | hist_S0 |
| Y3 | secondary | hist_S0 | S0 | linear_S1 | hist_S0 |
| Y4 | primary_B | hist_S0 | S0 | linear_S0 | hist_S0 |
| Y5 | secondary | hist_S0 | S0 | linear_S0 | hist_S0 |

S/モデル/グリッド/対象ID/未来窓/CV/seedを固定。g_analysis_eligibilityのeligible_Sとprovisional_H_commonを利用。Hの欠損処理が決まったら同じ行でGを再集計し、必要なら同じ行で再学習する。主性能はY2、次にY4。HでSの定義を変更した別モデルは独立に区別する。検証結果によるGモデル変更は行っていない。最終360試合はLまで使用しない。


<!-- G family comparison note -->
主要比較のSは選択モデルのS0で固定する。補助の線形系列ではY2/Y3についてS1モデルも引き継ぐため、その系列で比較するときはG/H両方をS1に揃える。S0のGとS1+Hのモデルの差をHの追加価値として扱わない。
