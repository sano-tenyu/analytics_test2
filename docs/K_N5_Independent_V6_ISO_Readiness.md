# v6候補ISOの独立照合・準備状況

**v6は再生成が必要。現候補を正式固定せず、実VMに回さない。** 既に承認済みのv5合成実VM試験は、この判定で取り消されない。v5の実VMへの接続・RO=1・UDF読み取り専用・SHA一致・lo以外のNICなし、IPv4/IPv6経路なしは研究者から報告された事前確認。正式VM01〜VM07はv5・v6ともNOT_RUN。v2の結果は引き継がない。

## 内容・版

- v6は1,345,536バイト。SHA-256は報告の 2db29249aa417bb9cc58e74ba2ee5b3a754518fe18292ae586ba0ab250afdf00 に一致した。ホストで読取専用マウントしUDFを確認して取り外した。実VMは操作していない。
- ISOの通常ファイル21件、コア16件、tar18件。内部マニフェスト、ステージング、許可リストが一致。tarは展開せず、許可された通常ファイルのバイトを照合。コードとテストの12件は監査対象と一致（既知の配置パス差3件を考慮）。例外2件が契約と品質ゲート。データの収録は各22ゲーム・440行の固定合成ZIP2件のみ。保護データや認証情報ファイルの収録はなし。
- v1〜v5のSHAを前回台帳と照合し全て一致。全6媒体はGit未追跡・ignore対象。ISOの再生成は未実施。

| ファイル | ISO内SHA | 研究者決定反映後のSHA |
|---|---|---|
| 入出力契約JSON | 0afdeb7fd70deb4ddfa41797ff554d5f0c6a26ad1d3e24b9fc13f07796357649 | 695f631395fcd2163a75f9aed859ff53c2bccb2ade0c332515e40dc7cc048319 |
| 品質ゲートCSV | c6990cfdfc9a3442c20096529baa147a17b54cd9a63202d78de4f98c870cb896 | c9333fd878982ec2bbd359ef8de2d16cd2f7ea8a8239ab8643eb434ce8e0cdce |

同梱契約にB案・七段階・限定的なv5試験承認の追記が無く、品質ゲートも決定反映前だった。最新の本番承認フラグは偽のまま。v6の内部SHAは正しい旧版の同一性を証明するが、最新契約と同一であることは証明しない。

## 同梱VM07の入口と証跡

同梱単体48件はホストで全件成功。別系統で**VM07が選ぶ同梱ZIP**を使用した。v6 QA-1ではZIPにp_pre列が残っているため、**終了1・FORBIDDEN_QA1_COLUMN・出力なし**。ゲストのrun.shはset -euo pipefailを使用し、固定のQA-1正常系で止まるため現v6のVM07は完走しない。ホストでは各呼出を分けて、QA-2欠損は終了1・MISSING_AUTHENTICATED_P_PRE、未承認入口は終了1・PRODUCTION_MODE_UNAPPROVED、どちらも構造化stderrと出力非生成を確認。これらはゲスト実測の代替ではない。

ゲストスクリプトの表示は45件と古い一方、収録3スイートは26+11+11=48件。拒否2件で終了値を捨て、理由は文字列の部分一致、空の出力先の検証なし。次版では最新契約・品質ゲート、正常系のpなし合成ZIP、拒否系を版別に封入し、同梱素材を使ったエンドツーエンドのホスト試験後に新SHAを発行する。VM01〜07個別ログ、特にVM07の数値終了値・JSON理由の完全一致・拒否成果非生成を保全する。固有ログIDと排他保存を維持する。媒体の同名置換と正式固定は行っていない。

[ISO内容とハッシュ](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_V6_ISO_Inventory.json) · [ホスト48件ログ](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_V6_Host_Tests.log) · [同梱素材によるホストCLI観測](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_V6_Host_CLI_Observations.json)
