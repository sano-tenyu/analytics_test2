# K-R3-2 総合再点検

**C：未完了（主要監査・一部修正を実施）**。development_13 HEAD/main 1086f19。学習1,705、検証364試合。最終360読み込み0。K-R3-1のハッシュ封印済み28表とK6表を実読し、34表・列インスタンス1,673、列名789を棚卸し。

## 数値

- fixed_split = True
- unique_appearance = True
- unique_event = True
- event_appearance_fk_unmatched = 0
- unique_context = True
- event_order_duplicates = 0
- WE_out_of_range = 0
- WPA_arithmetic_mismatch = 0
- RE24_available = 156542
- RE24_nonterminal = 0
- BF_mismatches = 422
- BF_runner_only_exclusion_matches = 389
- outs_mismatches = 2
- unmapped_appearances = 1
- venue_known_games = 1591
- venue_missing_games = 478
- venue_missing_appearances = 4218
- p06_official_observed = 1674
- p06_proxy_eligible = 4244
- tables = 34
- column_instances = 1673
- unique_column_names = 789
- final360_reads = 0
- model_fits = 0
- hypothesis_tests = 0

## 工程別の資料

- データ棚卸し・品質・修正: phase_k_r3_2_data_audit.md
- 指標: phase_k_r3_2_metric_review.md
- S/H/Y・単位・観測: phase_k_r3_2_shy_review.md
- F〜K-R2・対照・持続性: phase_k_r3_2_method_review.md
- P01〜12・P06: phase_k_r3_2_pitcher_hypothesis_specifications.md
- ベクトル候補: phase_k_r3_2_vector_analysis_preparation.md
- 残る課題・再学習: phase_k_r3_2_handoff.md

## 影響

球場補完はS2/S3・NOWに利用可能。過去モデルを上書きせず、再学習・予測性能の確認が必要。runner-only play別計数は登板BF、打席単位集計、半回単位履歴・行動分母への影響を精査する。アウトの2件は元イベント再構築を要し修正未確定。Mの定義は維持。6領域すべての新規検証は後続。全季テーブルは旧監査・辞書の参照のみ。全変数の意味、全指標独立再計算、P01〜P12の確定対象数、R3-0文献対応、全既存成果の実体ハッシュ照合は未完。


## 追加の公式PBP照合と修正確定

公式PBP 823854の16打席・823263の73打席を元キャッシュとSHA照合して確認。盗塁死直後のアウト数の巻き戻りで1アウトずつ二重計上されていた。アウト修正差分はそれぞれ16→15、7→6で公式値と一致した。823317のKyle Freeland（607536）は公式boxscoreでgamesPitched=0、gamesPlayed=0、球数・BF・アウト全て0、PBP登板イベントもなし。公式登板実績なしとして適格除外の差分を保存。元の17,579行の名簿は保持し、確認済み登板17,578件を分析候補とする。P06の事後観測1,674件は変わらない。修正の連鎖適用（半回、登板履歴、特徴量）は未完。

修正テーブルはouts_verified_event_patch.csv、appearance_eligibility_patch.csv。公式根拠はofficial_discrepancy_evidence.csv。BFの非走者プレイ終端数は公式BFとの一致17,542件、差異32件、未観測5件。これは別定義の集計で、公式帰属を完全解決したものではない。

P01〜P12の観測候補数をpitcher_hypothesis_feasibility.csvに保存。各候補件数は対象の比較適格性を確定した数ではない。次工程で比較群・予測時点・未来機会を固定する。

独立検算80件成功、テスト182件成功（新規5、既存177）、失敗0。K-R3-1の出力マニフェスト記載のファイルのSHA確認成功。Gitのmain、development_11、development_13 HEADは不変。全分析入力の最終360試合のY解析0、学習0、検定0。
