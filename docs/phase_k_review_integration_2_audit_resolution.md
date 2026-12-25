# Integration-2 独立監査と修復の引継ぎ

[独立監査報告全文](../reports/K-Review-Audit-2_report.md)を直接確認した。A-01の外部保存先を現地照合し、前回レビューはMarkdown21＋CSV21、ハッシュ登録は本文21＋CSV20（マニフェスト自己除外）で全41件一致。Review1〜8はCSV13、32成果物一致。統合7,896行のうち、source_groupが空欄の補足10行とその他7,886行を分離した。レビュー22の文書追加は8c02690、現在の公開統合済みHEADはca8f26c。生成時のHEADと差があるというだけでは不整合としない。

H2 r2、R3-2-R公式v2、SHY/NOW v3、再評価v3を別の版として記載した。現地で読めた資料は内部・独立監査、元の集計とコード範囲。全時点でのリーク不存在、K-R3-0専用原著・原式、全旧モデルの再現は未確認。監査指摘にはCritical/High/Medium/Low/Unverifiedの区分を設け、今回は新たな保護違反を検出していない。既存コード修正や旧結果の追加再実行は行っていない。

| ID | 優先 | 確度 | 指摘・現認 | 扱い |
| --- | --- | --- | --- | --- |
| A-01 | Medium | 確認済み・現地解消 | 13 CSVはローカルに存在、登録32件全ハッシュ一致。Gitへの未登録は研究上許容 | 外部所在と版を新索引に載せる |
| A-02 | Medium | 確認済み・追跡改善 | 生成時と公開先端の違い。作業22の資料コミット8c02690を現在HEADの祖先に確認 | 生成時・公開時・監査時・ハッシュを別列 |
| A-03 | High | 確認済み | Fの5件の同一定義による後続再検証は不足。F26/27のJ対応は補正後未再現 | 原定義の枝と修正の枝を独立登録 |
| A-04 | High | 確認済み＋交絡の可能性 | F基本Sは回/表裏/点差/アウト/走者。対戦と能力の調整は限定 | S− Q1/S＋ Q2と能力負荷を段階化 |
| A-05 | High | 確認済み | 検証364は工程間の再利用 | 既存検証は探索+照合。新確認は未露出の別年度候補 |
| A-06 | High | 確認済み | H2とR3-2-Rの後も全F仕様の再評価未実施 | 修復前、再利用、再計算、旧版参照を区別 |
| A-07 | High | 確認済み | 球速を含むY/X/ラグ、適格、選択仕様 | 許可列を固定。外部球種の来歴は感度 |
| A-08 | Medium | 理論上の懸念と仕様差確認 | 試合依存は一部で処理、複数クラスタは未統一 | 交差クラスタ/試合ブロック感度案、ESSとMDEを別管理 |
| A-09 | Unverified | 原著/原式不足 | K-R3-0専用資料と一部文献本文は未発見 | 既読本文、抄録、書誌で明示 |
| A-10 | Unverified | 独立完全証明未確認 | 旧契約の全処理を独立再現していない。当回の入力ルートは封印とIDで制限 | 最終360はメタデータ・既存監査のみ |
| INT-H2 | High | 文書で確認 | H2の予測・特徴量修復は版別。Iは固定修復版を参照 | H2 r2とI正式出力を維持 |
| INT-R32 | High | 文書で確認 | 球場478→0、BF422→0、アウト2→0の修復報告。v3で一部走者追加修復 | R3公式イベントはv2、SHYのNOWはv3を区別 |
| INT-S | High | 確認済みと理論上の懸念 | Sの事後/媒介、Hとの包含、結果確定時点 | 物理時点と集約時点、将来の起用をXと区別 |
| INT-T | High | 確認済み | 選手の継続起用とh別打ち切り | 理由別・固定起点、同時帯、IPCWは感度 |
| INT-M | Medium | 解釈規則 | 数式上の保持・半減期と実証は別 | 表現・関連・予測・持続・独立・因果・心理を別評価 |

[integrated_audit_issues.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/integrated_audit_issues.csv>) · [audit_resolution_status.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/audit_resolution_status.csv>) · [historical_result_version_inventory.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_review_integration_20261225/historical_result_version_inventory.csv>)
