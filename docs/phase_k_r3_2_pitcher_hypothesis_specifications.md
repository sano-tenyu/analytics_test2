# P01〜P12

既存定義をそのまま登録。P01〜04は守備終了から次攻撃、P05は登板終了から後続投手、P06は登板直前の攻撃、P07は登板間、P08はLI付き区間、P09〜12は介入・失点・役割と未来結果。全比較で事前起点と対照適格、同一対象、ゲーム/投手クラスタを固定する。

- P01 無失点で守備を終えた後は、次の攻撃で得点しやすくなる。起点 守備区間終了。Y 次の味方攻撃得点。条件 partial: mapping and quality constraints require K-R3-2
- P02 三者凡退後と走者を出した無失点後では、その後の攻撃結果が異なる。起点 守備区間終了。Y 次攻撃。条件 partial: mapping and quality constraints require K-R3-2
- P03 ピンチを無失点で切り抜けた後は、味方の攻撃結果が変化する。起点 守備区間終了。Y 次攻撃。条件 partial: mapping and quality constraints require K-R3-2
- P04 奪三振でイニングを終えた場合、その後の打者行動が変化する。起点 半回終了。Y 次攻撃投球行動。条件 partial: mapping and quality constraints require K-R3-2
- P05 救援投手が失点を防いだ後は、後続投手の投球結果が変化する。起点 登板終了。Y 後続投手。条件 partial: mapping and quality constraints require K-R3-2
- P06 セーブ機会で登板する直前の味方の攻撃内容が、その後のセーブの成功・失敗と関連する。。起点 登板直前。Y official save/blown save; research lead maintained separate。条件 conditional: observed official outcomes and previous attack; official opportunity is postgame, entry proxy separate
- P07 連続無失点登板は現在状態を調整しても次回登板結果と関連する。起点 次回登板直前。Y 次回登板結果。条件 partial: mapping and quality constraints require K-R3-2
- P08 高LIでの無失点と低LIでの無失点では、その後の展開との関連が異なる。起点 区間終了。Y 次攻撃・守備。条件 partial: mapping and quality constraints require K-R3-2
- P09 投手交代直後の成功・失敗によって試合の軌跡が異なる。起点 交代後。Y 後続時系列。条件 partial: mapping and quality constraints require K-R3-2
- P10 ブローンセーブ後は後続投手や味方打者の行動が変化する。起点 公式記録確定/イベント時点要確認。Y 後続行動。条件 partial: mapping and quality constraints require K-R3-2
- P11 RE24による期待以上の失点抑制は単純な無失点とは異なる情報を持つ。起点 守備区間終了。Y 後続結果。条件 partial: mapping and quality constraints require K-R3-2
- P12 登板内容とその後の試合展開との関連は先発・救援などの役割で異なる。起点 区間・登板終了。Y 後続結果。条件 partial: mapping and quality constraints require K-R3-2

P06-Aは事後公式選択1,674（1,072/602）。Bは救援、正のリード、3点以内または同点走者が塁上/打席/次打者の研究代理4,244（公式適格との共通1,634、代理のみに2,610、公式のみに40）。途中交代、ホールド、リード維持/喪失を区別。Cは登板内容を評価。0 S、1 S+攻撃、2 S+介在守備、3 両H。入口点差は媒介にもなり得る。無失点は公式失点・自責点・観測失点を分離。三者凡退は全半回担当かつ3完了PA/走者なし。火消しは継承走者全員の最終帰趨が判明している場合に判定。公式記録の追加規則確認は保留。
