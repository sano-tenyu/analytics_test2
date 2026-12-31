# K-N5-Blind-QA-Setup 第4次独立再監査

**総合判定C。Gate BはBLOCKED、現v6は正式固定不可。v5の合成実VM試験は既承認・正式結果NOT_RUN。** 研究者の接続・RO=1・UDF読み取り専用・ハッシュ一致・lo以外のNICなし・IPv4/IPv6経路なしの確認は、正式なVM01〜07と区別して記録した。B案と方式③は決定済み。選択のやり直しは不要。

## 18項目と回帰結果

**解消6、部分解消11、未解消1。Critical 3、High 7に残存。** C01（承認と区画）とC03（公開全体と照合）がGate Bの技術課題。C02のQA-2レーンとpの実効認証、H08の支持・ESSは後続Dの課題で扱う。H06（正式な実VM証跡）、H07（値域、gameinfo、信頼した区画）、H10（分母仕様）、H11（公開の回復・照合）をBで確認する。M03は方式Bで受容された上位管理者の限界で、通常実行者の権限分離・独立監査の実証を省けない。 [18件の独立台帳](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_Remediation_IV_Issue_Status.csv)

| 試験 | 結果 |
|---|---|
| 凍結29件 | 27/29。M11は削除済みIDを参照。M28は旧p付き合成素材を禁止列として拒否 |
| M11代替3件 | 3/3 |
| 第1次追加23件 | 21/23。R22、R23は旧条件との不一致を維持 |
| 第2次追加11件 | 9/11。II01・II02はいずれもp付き合成素材が入口で拒否 |
| 第3次追加11件 | 11/11 |
| v6同梱Gemini合成48件 | 48/48。契約26・本番処理用合成11・CLI11 |
| 第4次の独立追加11件 | 8/11。アウト値域、gameinfo識別子必須、件数帯幅の確認に3件不一致 |

凍結M28・II01・II02の停止理由は独立観察でFORBIDDEN_QA1_COLUMN。厳格化による旧入力との不整合で、小標本抑止・QA-1の計算経路の実質退行はpなしの代替IV02で確認されなかった。II02の意図に対しては代替IV03で行より前のヘッダー拒否を確認。R22は例外の代わりに構造化理由と終了値を返す新インターフェース、R23は先行ケースと同じ入力として公開関数の呼出0回で停止した。代替III01・III02は成功し、旧期待値は保持した。 [凍結・追加・代替の結果](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_Remediation_IV_Regression_Results.csv)

## Gate Bの必須修正と後続

1. **信頼した承認・区画を読取前に固定。** 同一FDのバイトからSHAを得て分析する修正と、未承認の本番停止は確認した。外部の承認マニフェスト検証は現行ではデータのパース後で、実行入口・入力区画・出力仕様が独立に固定されていない。QA-1には禁止ヘッダーを通さない。両CSVの値域と必須・型・識別子を追加確認する。
2. **固定母集団と公開の一括照合。** 同一素材の並行申請は1成功・1拒否となり、PENDING→COMMITTEDを確認した。承認した母集団への公開枠、台帳と成果の不一致時停止、永続性、全表に対する差分・補集合抑止が残る。
3. **七段階と品質条件を統一。** Gemini文書はN1で完了5PAを要求し、N3では純粋性を先取りし、N6の全体収率を従来全体回復率と混同する。RD-01に合わせて直し、G03の候補分母、G04の分類不能、G06の旧分母の対応を承認前に確定可能な形で提示する。既存候補値の自動転用は見つからず、G05〜G07はUNMEASURED。
4. **方式Bの実測・別承認。** 通常実行者と管理者の実権限、隔離、読み取り専用資材、一回公開、証跡保全を確認する。単一研究者の上位権限という構造を、第三者完全盲検と同等に扱わない。実データ搬入・本番の別承認が必要。

N6の実計算、2022年のモデル学習・凍結、認証pとQA-2のOS別ACL、支持・ESS、公式一致・正式検定は後続のC〜Eに残す。IC02aと既存の分割・推論候補を変更していない。 [承認・入力・公開の監査](K_N5_Independent_Remediation_IV_Controls_Audit.md) · [七段階の照合](K_N5_Independent_Remediation_IV_Recovery_Crosswalk.md)

## 媒体と移行判定

v6の報告SHAは一致し、許可された収録物を確認。**契約・品質ゲートの2件は研究者決定反映前の版。VM07が使う合成ZIPのp_pre列で、ホストのQA-1が終了1・FORBIDDEN_QA1_COLUMN・出力なしとなった。** 現候補は正式固定できない。修正版の別SHA発行とホスト検証、承認後の実VM個別検証を要する。Geminiの作業マニフェスト15件のうち5件は、後から更新された引継ぎ・進捗等のハッシュと不一致。監査したコード・成果の実ハッシュは独立に保存した。 [v6照合・証跡](K_N5_Independent_V6_ISO_Readiness.md)

| Gate | 判定 |
|---|---|
| A 合成実VM | 承認済みv5のみ。研究者の事前確認を記録。正式VM01〜07はNOT_RUN |
| B QA-1 | BLOCKED。上記技術修正、仕様照合、Bの実運用証跡、個別承認が必要 |
| C 2022年参照モデル | BLOCKED。設計保全、参照区画と学習・較正・凍結の別承認が必要 |
| D QA-2 | BLOCKED。同梱未承認ロック維持。認証p・ACL・支持の整備が必要 |
| E 独立仮説検証 | BLOCKED。公式照合、事前登録、正式推論、研究者承認が必要 |

研究者側の次の操作は、承認済みv5で各VM試験の正式な個別証跡を保存し、提供すること。Bに進む前にG03/G04/G06と分母の対応、実データ搬入・実行を別に承認する。方式B・方式③の再選択は不要。 [工程判定の根拠](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_Remediation_IV_Stage_Gate_Status.csv) · [Geminiへの修正依頼と引継ぎ](K_N5_Independent_Remediation_IV_Gemini_Handoff.md)

Codex側はdevelopment_43、開始時クリーン、HEAD/main 7df7f99305437faa6b839b7f2c7997bc4287e183。Geminiはdevelopment_gemini_21の21dbeaa34f71e019085df19f962aea29f105a35eを監査対象とし、開始時のチェックアウトdevelopment_gemini_22/e4279323では対象コードと文書が同一であることを確認した。旧監査成果と固定試験を保持。Gemini・main・他ブランチへの書込み、禁止Git操作、保護データの内容・派生値・内容ハッシュへのアクセス、実VM操作、実学習、Blind-QA本番、正式検証は0件。 [成果物とSHA-256](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_Remediation_IV_Artifact_Manifest.csv) · [監査対象版とハッシュ](../output/phase_k_n5_independent_remediation_reaudit_iv_run01/K_N5_Independent_Remediation_IV_Reviewed_Sources.csv)
