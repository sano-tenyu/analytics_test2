# データ修正

- MLB schedule APIをgamePksで限定し42バッチ（50件以下）、原レスポンス、日時、エラーを保存。2,069試合全件取得、既存1,591件と一致。延期等で複数日程が返る26試合は球場一致を検査、原レコード保持。
- 走者だけの終了playを完了PAと区別。従来422件のBF不一致の389件が既知の走者イベント、13件がother_out、残る20登板が10件の打席途中交代・四球帰属。2026 MLB規則9.16(h)の交代時カウント条件を適用し、公式BFと全17,577登板で一致した。実投球・PA終端投手と公式帰属を別に保持。
- 823854/16/3、823263/73/10で盗塁死後にStatcastのアウト数が古く戻る。PBPで既に成立したアウトは半回内で巻き戻さず、2件修正。公式投球回のアウト値に一致。
- Kyle FreelandとOrion KerkeringはgamesPitched=0。後者は交代宣告だけのイベントを残し、公式登板集団から2件を除外。初版再構築は05_reconstructed_datasets、確定版は05_reconstructed_datasets_v2。

規則9.16(h)、9.19、9.20の原文確認先 https://mktg.mlbstatic.com/mlb/official-information/2026-official-baseball-rules.pdf 。
