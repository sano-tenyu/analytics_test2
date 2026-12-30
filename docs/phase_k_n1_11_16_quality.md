# 11 データ品質・独立照合

MLB公式通常季順位の30球団の勝数と敗数の合計を各年度で計算。勝敗合計を2で割った値は2,430、2,430、2,429、2,430。Retrosheetと差0。2024年はHOU/CLEの161試合、公式中止記事も確認。順位表の照合は試合総数の独立確認。試合ID・得点・公式イベントの全件照合と、延期・再開・ダブルヘッダーの1件ずつの照合は保留。公開閲覧で閲覧可能な順位・記事だけ確認し、MLB API/Savantの一括取得は利用許諾が未確認のため使用しない。

保存済み集計から取得9,719、Retrosheet収録試合100%、同梱台帳との最終得点一致9,719、代理比較除外13、旧テストログ10成功、旧合成301/2,000を照合。元ZIP・構築用個票は開封しておらず、CRC・同梱の試合得点・投手の再演は前工程記録に依存する。

Retrosheet内の走者連結差は2022/23/24/25で873/907/880/904プレー。間の代走や途中イベント、供給側の記録差が候補。発生原因の件別同定は未確認。登板ID差29/12/7/7、BF差21/8/5/5、推定交代と明示交代の試合別件数差24/28/18/16。K-N1コードはプレーの投手ID変化を登板に使い、subの公式責任と同じではない。役割・累積負荷・続投・後続PAに影響（A05/A06、A07/A08、D02等）。代走や状態不整合は空塁・RISP比較（A01/A06等）を制限。配布のnumpと照合できない投球列は後続観測と累積負荷の両方を減らす。位置・球種・時刻は未取得。Zone/Chase、球種、休憩時間調整に影響。

[2022順位](https://www.mlb.com/standings/mlb/2022) · [2023順位](https://www.mlb.com/standings/mlb/2023) · [2024順位](https://www.mlb.com/standings/mlb/2024) · [2025順位](https://www.mlb.com/standings/mlb/2025) · [2024中止](https://www.mlb.com/news/astros-guardians-september-29-2024-game-cancelled) · [MLB利用条件](https://www.mlb.com/official-information/terms-of-use)

公開記事で状態の抜き取りも照合した。2024年メッツ対ブレーブスの2試合は9月30日に延期され、RetrosheetのATL202409301/302に対応。2022年5月11日開始のアストロズ対ツインズは翌日に再開し、RetrosheetのMIN202205110のsuspendと一致。公式IDの抜き取り対応はofficial_status_examples.csv。成績値を設計データには取り込んでいない。
[MLB延期発表](https://www.mlb.com/press-release/press-release-tonight-s-and-tomorrow-s-braves-mets-games-postponed) · [MLB再開記事](https://www.mlb.com/news/astros-twins-to-resume-play-on-thursday)
