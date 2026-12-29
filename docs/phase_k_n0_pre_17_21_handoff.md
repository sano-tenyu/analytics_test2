# 引継ぎ・再現
development_25、HEAD/main 1d1b33fbe3335d1a10cf406bde86c2e99fdc08fa、開始時変更なし。出力 output/phase_k_n0_pre_17_21_20261225 は外部保存先へのリンク。Python 3.9.6、numpy 2.0.2、pandas 2.3.3、seed 251721。ルートで新規の空き先を使う。

~~~sh
dest=$(mktemp -d)
python3 -B scripts/pre1721_sim.py "$dest/verified"
python3 -B scripts/pre1721_design.py "$dest/tables"
python3 -B tests/test_pre1721.py "$dest" -v
~~~

1行目の後の合成コマンド単独で入力不要。CSVはcaseのnullを文字列保存するためkeep_default_na=False推奨。正式版はverifiedとtablesとtest_final.txtのみ。design（部分出力）、INVALID_boolean_summary、aborted_v2、test_logは失敗診断用。テスト初回は旧対応表の補助11問と対応なしを誤集計、nullを欠損と誤読。修正後10件成功。旧表は追加行を保持した。旧テスト群は保護入力を避け実行せず。読取監査は指定経路・ハッシュの範囲で、OS全体のアクセス計測なし。既存設計表以外の試合入力、追加年、検証・最終内容、予測・複合モデルを利用していない。新しい球速由来特徴・適格判定なし。過去全モデルの系譜を保証するものではない。

残件は全選手対象の支持、順序別構成、欠測の内訳、層別分位、前方能力、球種由来、同時区間の改善。台帳の旧記載より今回の制約を優先。正式審査・取得判断前で停止。
