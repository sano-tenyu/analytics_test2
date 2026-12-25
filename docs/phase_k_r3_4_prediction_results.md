# K-R3-4 対応予測

主要150比較で補正後の改善2件、悪化2件、判定保留146件。 固定起点の1〜5PAは改善0件、6〜10PAは改善1件。

| domain | family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| score | linear | BM00 | BM05 | 7.90683e-05 | -0.000230113 | 0.000398942 | 0.837175 | unconfirmed |
| score | hist | BM00 | BM05 | 7.76749e-05 | -0.000131976 | 0.000285366 | 0.759568 | unconfirmed |
| reach | linear | BM00 | BM05 | 5.13444e-05 | -7.04496e-05 | 0.000188535 | 0.737651 | unconfirmed |
| reach | hist | BM00 | BM05 | -0.000117255 | -0.000315344 | 8.40357e-05 | 0.654146 | unconfirmed |
| strikeout | linear | BM00 | BM05 | 3.55987e-05 | -3.17758e-05 | 0.000106168 | 0.671937 | unconfirmed |
| strikeout | hist | BM00 | BM05 | 0.000158185 | -0.000146654 | 0.00045292 | 0.671937 | unconfirmed |
| batter_action | linear | BM00 | BM05 | -0.000126199 | -0.00040418 | 0.00014073 | 0.715654 | unconfirmed |
| batter_action | hist | BM00 | BM05 | -0.000248957 | -0.000618913 | 9.86108e-05 | 0.576874 | unconfirmed |
| pitcher_action | linear | BM00 | BM05 | 0.000113924 | -0.000181893 | 0.000410684 | 0.737651 | unconfirmed |
| pitcher_action | hist | BM00 | BM05 | 0.00404142 | 0.000776855 | 0.00736374 | 0.20466 | unconfirmed |

### 改善と悪化が確認された主要比較

| domain | family | baseline | model | difference | ci_low | ci_high | q_value | decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| batter_action | hist | BM00 | BM06 | -0.000811586 | -0.00130374 | -0.000312146 | 0.0434841 | improved |
| pitcher_action | hist | BM09 | BM11 | -0.00446139 | -0.00725138 | -0.00211968 | 0.0400618 | improved |
| batter_action | hist | BM01 | BM05 | 0.000984305 | 0.00042783 | 0.00156093 | 0.0400618 | worse |
| pitcher_action | hist | BM00 | BM09 | 0.00446139 | 0.00211968 | 0.00725138 | 0.0400618 | worse |

S＋H/スカラーに対する増分と全感度は `prediction_comparisons.csv`。意思決定は公式イベント件数のみ。選択可能な機会集合が未確定のため正式な予測比較は未実施。
