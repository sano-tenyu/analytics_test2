# 作業B_sequence

## 目的

全完了打席の順序を保持。

## 入力ファイル

前工程の研究用CSVとStatcast raw。詳細は元の監査報告。

## 使用コード

[data/research_pa_2026_build/sequence_build_20261127/build_pa_sequence.py](../../data/research_pa_2026_build/sequence_build_20261127/build_pa_sequence.py)

## 実施した処理

全完了打席の順序を保持。元の再作成コードと監査を継続利用した。

## 出力ファイル

同じ工程フォルダのCSVと辞書。

## 主な結果

以下は既存監査の冒頭を保存した記録。

> # 作業B　PA時系列
>
> 判定A。作業Cの現在状態S作成へ進めます。観測 184,288行、完了 183,849件、通常対象 183,781件、未完了 439件。2,429試合、試合・攻撃チーム 4,858組、半イニング 43,203組。
>
> 作業Aの再集計値は指定値と全項目一致。元の全列を文字列として読み戻して比較しました。通常対象外の完了68件も番号を進めます。未完了439件は観測番号のみ進め、前後の完了PAを参照できます。
>
> | check | game_pk | at_bat_number | anomalies |
> |---|---|---|---|
> | game_pa_index |  |  | 0 |
> | team_pa_index |  |  | 0 |
> | half_inning_pa_index |  |  | 0 |
> | fielding_team_pa_index |  |  | 0 |

## 検証方法

元データとのキー・時点照合と工程別検算。

## 検証結果

[既存の詳細監査](../../data/research_pa_2026_build/sequence_build_20261127/pa_sequence_audit_report.md)を参照。E-2の更新は別版に記録する。

## 判定

当時の判定は参照監査に従う。現在の対象確定はE-2監査の条件を適用する。

## 未解決事項

当時の終了状態・公式イベント・役割保留をE-2で照合する。

## 次工程との関係

A〜Eの元の出力を保持し、E-2新版へ共通キーで結合する。
