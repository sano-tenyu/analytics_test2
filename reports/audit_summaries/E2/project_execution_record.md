# E-2のプロジェクト実行記録

更新日2026-11-27。確認したGitルートとVS Codeの保存済みワークスペースはanalytics_test2。Gitの現在ブランチはdevelopment_1。開始時の作業ツリーはクリーンだった。

## コードと文書

新規の実行入口はscripts/run_supplement.py。実処理はscripts/supplementation内の6ファイル。既存のD-1/D-2を参照し、E-2出力内のコピーを再実行した。元のA〜Eのコードやデータを更新する工程は含めない。既存ファイルの変更はREADME.mdと.gitignore。新たな研究概要・36仮説・方法・辞書・制約・A〜E-2の進捗メモはdocs内。

## 実際に実行した検証

研究用仮想環境はPython3.12.14、pandas2.2.3、numpy2.3.5。公式取得・補完・D-1/D-2再構築・保存後検証・監査報告を実行した。プロジェクトルートで次を実行し成功した。

```sh
.venv-research/bin/python scripts/run_supplement.py --config config/paths.local.json --stage validate
.venv-research/bin/python -m unittest discover -s tests
```

全件検証52項目の失敗0。出力先を保護する単体テスト1件の3条件が成功。主要8表は研究用環境で再計算し、SHA-256で同一内容を確認した。再計算結果はreproducibility_check.json。取得キャッシュを再利用し、通信失敗の最終件数0を確認した。

## 保存先

個人用config/paths.local.jsonのdata_root以下のresearch_pa_2026_build/supplement_build_20261127が成果物。大量CSV、公式キャッシュ、個人用設定、仮想環境は新規Git管理対象から除外した。以前から追跡されていた大容量データは今回の追加対象に含めていない。

iCloud側に保存後、通常ファイル4,972件を元の成果物と照合した。既存A〜Eを参照するシンボリックリンクを含み、既存入力はinput_integrity.csvでハッシュ一致を確認した。新版のS/H/Yと用途別テーブルはdataset_links.csvを参照。

## Gitの最終確認

差分確認後、この更新のコード・文書・設定例・小規模監査サマリーをローカルコミットする。コミット識別子と作業ツリーの最終状態は今回の作業終了メッセージおよびgit log、git statusで確認できる。リモート連携とmainへの統合は今回の工程に含まれない。
