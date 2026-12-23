# 指標の独立再計算

既存のStateMetricsを呼ばず、学習fold外のPA結果からRE表（24 base/out）とLI（状態別絶対WPA平均、親状態30件縮約、全体平均で正規化）を再計算。train129,289・validation27,640 PAのRE/LI全件一致。旧RE24と独立計算156,542対応全件一致。未観測13件は既存・再計算とも欠測。WEはStatcast提供値、内部学習モデルは非公開。WPA=終了WE−開始WEを608,157対応球で検算し一致。PA境界と投球WPAは二重加算しない。

新しい参考event REは通常回の学習PA開始時点から残存得点を推定、同一試合除外foldでイベントへ付与。延長等は適用外、未確認状態は欠測。連続観測条件でRE24望遠和31,638半回、WPA4,994半回が成立。欠測・状態の不連続がある場合は全半回の望遠和一致判定外。既存のPAモデルには既存定義を使用し、参考event REを新しいSとして採用しない。

MLB WE定義 https://www.mlb.com/glossary/advanced-stats/win-expectancy 。LI参考 https://blogs.fangraphs.com/instagraphs/library-update-leverage-index/ 。
