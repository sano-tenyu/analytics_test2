# データ再構築

05_reconstructed_datasets_v2に28既存テーブルを原PBPから再生成し、BF定義、公式非登板名簿、非登板イベント3表を追加。イベント703,144件すべてのIDを保持。登板17,577、投球対応608,157、完了PA156,555。旧表の比較は13_final_audit/reconstruction_table_counts.csv。

SHY/v2のsealed joblibにPA・実球・NOW入力を格納。球場はPA・投球・イベント・半回・登板・NOW、試合メタデータに反映。取得不能な時刻、走者帰属、疲労などは欠測を保持。09_pitcher_hypotheses/prior_ability_and_load.csv.gzに過去公式成績からK率、BB率、K−BB率、WHIP、K/9 BB/9 HR/9、休養・負荷を計算。FIP定数、前年能力、実疲労は未確定。
