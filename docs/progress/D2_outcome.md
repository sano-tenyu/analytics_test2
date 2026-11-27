# 作業D2_outcome

## 目的

基準時点以降の未来窓とYを作成。

## 入力ファイル

前工程の研究用CSVとStatcast raw。詳細は元の監査報告。

## 使用コード

[data/research_pa_2026_build/future_outcome_build_20261127/build_future_outcome.py](../../data/research_pa_2026_build/future_outcome_build_20261127/build_future_outcome.py)

## 実施した処理

基準時点以降の未来窓とYを作成。元の再作成コードと監査を継続利用した。

## 出力ファイル

同じ工程フォルダのCSVと辞書。

## 主な結果

以下は既存監査の冒頭を保存した記録。

> # 作業D-2　未来結果Y
>
> 判定B。作業Eへ進めます。184,288観測、183,849完了、通常対象183,781件。対象外完了68件を保持。全ファイルは対象研究期間のローカル資料から生成。
>
> | 結果 | 利用可能PA数 |
> |---|---|
> | Y_h1_reached | 184255 |
> | Y_next_3pa_score_flag | 174538 |
> | Y_next_5pa_runs_interval | 164789 |
> | Y_current_half_inning_score_flag | 184288 |
> | Y_next_offensive_inning_score_flag | 163397 |
> | Y_win | 184288 |

## 検証方法

元データとのキー・時点照合と工程別検算。

## 検証結果

[既存の詳細監査](../../data/research_pa_2026_build/future_outcome_build_20261127/outcome_build_audit_report.md)を参照。E-2の更新は別版に記録する。

## 判定

当時の判定は参照監査に従う。現在の対象確定はE-2監査の条件を適用する。

## 未解決事項

当時の終了状態・公式イベント・役割保留をE-2で照合する。

## 次工程との関係

A〜Eの元の出力を保持し、E-2新版へ共通キーで結合する。
