# K-R3-4 情報量を揃えたアブレーション

下表は同じ過去5PAから生成し、異なる窓のBM10と区別した補助比較。順序を破壊した実データは作っていない。10ラグとの比較では表現・次元・正則化の違いも残る。

| domain | baseline | model | difference | ci_low | ci_high | q_value |
| --- | --- | --- | --- | --- | --- | --- |
| score | WR_same5 | orderless_same5 | 0.00012613 | -3.72739e-05 | 0.00030441 | 0.504115 |
| score | orderless_same5 | lags_same5 | -0.000145275 | -0.000449312 | 0.000153982 | 0.677345 |
| score | orderless_same5 | geometry_same5 | -0.000139819 | -0.000434171 | 0.000162467 | 0.677345 |
| strikeout | WR_same5 | orderless_same5 | 1.29375e-05 | -8.83832e-05 | 0.000118755 | 0.901717 |
| strikeout | orderless_same5 | lags_same5 | 1.74621e-05 | -0.000175895 | 0.000221186 | 0.901717 |
| strikeout | orderless_same5 | geometry_same5 | -0.000102286 | -0.000257294 | 6.0343e-05 | 0.504115 |
