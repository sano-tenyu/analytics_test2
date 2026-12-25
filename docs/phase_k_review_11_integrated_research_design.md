# K-Review-11 A〜Dの統合研究設計

> 流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。

**試合内を主分析とする案。** 試合内では記録順と攻守・主体の観測機会を定義できる。登板間は休養、起用、対戦、登録とシーズン境界が支配する別問題として、P07/PQ08を補助の出発点にする。

|設計|固定する比較|既存との関係|成立条件|
|---|---|---|---|
|A 出来事起点|Q1は同じS⁻からイベント達成と未達。Q2は異なる経路で同じS⁺へ移った場面。本人・後続・味方・相手は別|FとPQ03/04に近い問い。前後の状態・機会・時点を同じ設計にする|公式順と比較支持|
|B 予想外度|同種イベントで事前確率の差がある条件、同じ事前機会で実現と未実現|WE/RE/WPA/LIの既存値と独立の設計項目|前方予測・較正・希少帯の支持|
|C 条件の探索と逆算|予定条件の順方向比較と、探索区画で残差から逆算した条件の別区画確認|K-R3-4/5のパターン整理と接続。選定後の確認を別の試合に分離|制約付き帰無と凍結仕様・未使用区画|
|D 行動と結果|同じ起点から実投球の行動とPA/半回の結果を、別分母・別推定対象として評価|J3の置き換えではなく一部の再検証と投手本人への拡張|投球/PA品質、選択可能性、投球前情報|

キーは `game_pk / half_id / event_order / post_snapshot / focal_actor / clock / eligible_opportunity / horizon`。保存は正規化されたイベント本体、状態スナップショット、観測機会、結果ラベル、非観測理由、対照設計の別表とする。イベントは確定順に一度登録し、同じ試合の複数主体へ参照を張る。明示的な `unknown`、`not_applicable`、`not_performed`、`source_unavailable` を区別する。

数式・ベクトル化はこれらの経験的な比較の後段に置く。予測改善、関連・持続、直接観測された戦術上の選択、因果と心理はそれぞれ証拠が必要。

[event_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/event_registry.csv) · [actor_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/actor_registry.csv) · [outcome_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/outcome_registry.csv) · [current_state_registry.csv](/Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_9_13_20261225/current_state_registry.csv)
