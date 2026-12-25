# Pre-1 必要データと欠損

学習1,705試合から公式イベント578,457件、公式物理投球500,792球、公式完了PA128,988件を確認した。封印済みJ Statcast trainは502,345行。公式台帳の投球数との差には、供給側の記録区分・照合の違いが含まれ、差を一律に欠損とはしない。列ごとの型・空欄と分母は確認表へ出力した。

試合状態、塁走者、打者投手ID、チーム、時刻、公式終端、投球位置、カウント、救援/先発の観測値がある。ここで求めた球数/BFは起点までの物理投球・終端からの代理。打順は半回内PA順の代理と区別し、公式打順が必要な仕様では別照合が必要。休養日数・先行成績の既存テーブルはR3再構築資料で確認したが、本監査の生の共通支持には前方能力・休養・ロースターを追加していない。時刻は実測のない場面で欠測扱い。継承走者の公式責任と起用可能投手は別の資料が必要。提供WEの学習時点、再構成したRE/LIの出典を将来確認する。球速はハッシュ照合以外に値抽出していない。


[data_availability_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/data_availability_audit.csv>) · [feature_availability_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/feature_availability_audit.csv>) · [velocity_exclusion_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/velocity_exclusion_audit.csv>)
