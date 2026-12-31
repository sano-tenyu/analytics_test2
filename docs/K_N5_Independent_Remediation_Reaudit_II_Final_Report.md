# K-N5 第2次独立再監査の総合報告

**総合C。v4の正式固定と実データ搬入は保留。合成実VM試験はGate Aとして条件付き可。** ISOの内容とホストでの合成拒否を確認した。実VM隔離の正の証拠、VM07の終了値・正確な拒否理由・出力なしを研究者承認のもとで別途採取する。VM01〜VM07は全件NOT_RUN。

## 独立再評価と試験

Geminiの12解消・5部分解消・1未解消に対し、**解消5・部分解消12・未解消1**。Critical 3件（独立承認と区画、QA-2両レーンの実効分離、QA-1を含む累積公開）とHigh 8件に残存。合成上で直った半回境界、打席actorの純粋帰属、重み付き残差化は確認した。公式データの品質・一致が改善したという判断は行わない。 [18項目別の根拠と影響工程](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_Remediation_II_Issue_Status.csv)

| 試験 | 独立結果 | 範囲 |
|---|---|---|
| 凍結29件 | 28成功、1失敗 | M11のみ旧opportunity_id参照のAttributeError。期待値や旧ファイルは変更していない |
| M11代替3件 | 3/3成功 | 前半回の未完PA非混入、次の先頭PAと初球、キー列の分離 |
| 前回追加R01〜R23 | 23/23成功 | 先行と同じ合成ケース・期待値 |
| 第2次追加 | 2/11成功、9件不一致 | 計算経路の分離と同梱契約での両モード読取前拒否は成功。pの解析レコード残存、QA-2全行欠測受理、再公開、段階・確率スキーマ、公開の途中可視性、stderr、非完了Z、未登録ZIPメンバーに不一致 |
| Geminiホスト | 59/59成功、7件未実施 | 同梱45件とデータ非依存の既存14件。全66/66はGemini報告。既存ユーザー実データを読む4件、実データ監査指標1件、任意の既存結果を参照する2件は今回の合成検証範囲外として未実施 |

[合成結果全件](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_Remediation_II_Regression_Results.csv) · [ホストログ](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_V4_Host_Tests.log)

## Gate A〜E

| Gate | 判定 | 次の条件 |
|---|---|---|
| A 合成実VM | **CONDITIONAL／NOT_RUN** | 現v4 SHAの固定された合成素材を使い、事前に隔離環境を正の証跡で確認。固有ログと各拒否の終了値・理由・出力無しを保存。実施するかは研究者判断 |
| B QA-1実データ | **BLOCKED** | 独立承認と年度×用途・入力区画、厳密な列とpの入力分離、固定一回公開、出力制御、実VM実測と個別承認 |
| C 2022 Reference-Model | **BLOCKED／設計のみ** | 承認済み2022専用区画、日付順の分割と利用可能時点、公式完了Z、凍結モデル版・確認区画の分離 |
| D QA-2 | **BLOCKED** | 認証p、OSアカウント／ACLと両レーン分離、支持境界・適格分母、累積公開制御、別承認 |
| E 独立仮説検証 | **BLOCKED** | 公式照合G05〜G07、統計方式、事前登録、必要精度、研究者承認 |

同梱契約での未承認停止は確認した。独立管理の承認ファイルがないことや未認証pの検査不足は、固定合成素材だけで隔離・拒否を調べるGate Aと、実データを使うB〜Eで影響が異なる。QA-1のp/U/支持の**計算**は分離されたが、p列は**入力時に取り込まれる**。QA-2への承認済みpを保証する入口と実OSの権限が不足する。QA-1単独でも再公開の累積管理がないため、正式実行前に一回限りの固定公開または外部台帳による公開前審査が必要。 [工程判定CSV](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_Remediation_II_Stage_Gate_Status.csv) · [入力・公開の独立審査](K_N5_Independent_Remediation_II_Access_Disclosure_Report.md) · [Geminiへの追加修正依頼](K_N5_Independent_Remediation_II_Gemini_Handoff.md)

## ISO・研究設計・保護

v4 SHAは報告どおり。ホスト読み取り専用の実物照合でコア16／全21／tar18を確認し、コミットのソース14件と一致した。VM試験の現在のシェルはQA-2・未承認の拒否理由の部分一致を検査するが、終了値を保存しない。正式固定は個別実測と再審査の後とする。 [v4の詳細とハッシュ](K_N5_Independent_V4_ISO_Readiness.md)

IC02aを主要候補、2022年を参照・較正、2023〜25年を独立確認候補、独立性A48/B24/C0/U4、球速除外、G05〜G07 UNMEASURED、CR2は候補、MID 2ptと等価幅±1ptは未承認のまま。品質基準と既存8条件×2,000反復の較正を保全した。過年度とfinal_360の内容・派生値・内容ハッシュへのアクセス、実VM操作、実学習・実データ検定、本番処理・承認付与は0件。ホストでのISO読取専用マウントと合成処理のみ実施した。 [既存統計設計](K_N5_Statistical_Design_Pre.md)

Codex側は開始時クリーンなdevelopment_40、HEADとmainは640268591c9b24d69b6e920a9ff11005c8fffa95。development_39の成果マニフェスト13件のSHAを照合し、元ファイルを保全。監査対象はGeminiのdevelopment_gemini_18コミットaa5a35f740746ce70981e4782c2c957c9d31ba86。現作業ツリーはdevelopment_gemini_20（HEAD/mainの観測値9a89083bd16c5c525e4bf2de5395ddcdeffffad3）だったため、指定コミットのファイルを読み取り専用で抽出し、現行ソースとISOの同一性を検査した。Geminiの書き込み、Gitブランチ切替、コミット、リモート操作は行っていない。 [新規成果物とSHA-256](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_Remediation_II_Artifact_Manifest.csv) · [参照した版とハッシュ](../output/phase_k_n5_independent_remediation_reaudit_ii_run01/K_N5_Independent_Remediation_II_Reviewed_Sources.csv)
