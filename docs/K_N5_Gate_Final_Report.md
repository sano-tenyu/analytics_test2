# K-N5-Gate 最終報告

**審査完了。終了ケース3「正式な独立確認が困難」。K-N5・G-Validationとも保留です。** 年度・仮説別に開封可能な組は0件です。技術審査はA 0、B 9、C 8、D 2。IC02aは条件解消後の主要第一候補、現在の推奨は正式確認を保留する案Cです。

| 工程 | 新たに確認した内容・結果 | 資料 |
|---|---|---|
| Gate-1 部分通過 | Pre42件を照合。Gemini v5で学習内実測CR1・動的BH・DL符号を確認。最新の第三者再監査3原本と正式G族の較正が保留 | [監査](K_N5_Gate1_Audit_Update.md) · [Gemini残存課題](K_N5_Gate1_Gemini_Correction_Requests.md) |
| Gate-2 保留 | 4年9,719試合は公式勝敗総数と一致。A05/A06代理設計への利用は確認。未来結果閲覧・共有・選定の網羅的履歴と測定互換が未立証。76組すべてU | [適格性](K_N5_Gate2_Data_Eligibility_Report.md) · [盲検QA案](K_N5_Gate2_Blinded_Quality_Audit_Plan.md) |
| Gate-3 仕様案完成・適格性保留 | T04×T08、守備側p−Z、ラグ0〜4、次の先頭PAと物理球を特定。K-N3、Correctionの厳格5PA・全半回、G-H08のRE24を追跡 | [主要仕様](K_N5_Gate3_Primary_Hypothesis_Specification.md) · [研究定義](K_N5_Gate3_Research_Definition_Alignment.md) |
| Gate-4 保留 | 旧合成を元集計で照合し、連続曝露分散・収率・依存・族の感度を算術再計算。正式区間、MES、必要試合数は未承認 | [統計審査](K_N5_Gate4_Statistical_Eligibility_Report.md) · [必要量](K_N5_Gate4_Effect_Size_Decision_Table.md) |
| Gate-5 案C | IC02aを主要1件とする案、複数主要案、保留案を比較。開封条件と事前登録最終案を作成 | [実行判断](K_N5_Gate5_Execution_Decision.md) · [事前登録案](K_N5_Gate5_Preregistration_Final_Draft.md) |

G-H06の学習内CR1は−2.534pp、G-H08は既存1 SDへの換算で＋1.182ppでした。新版の探索qは.02225／.001854。旧固定値の投入は外れましたが、7件中2件のpは旧CIに基づく正規近似です。正式なBH族の較正や、独立期間での再現の証拠にはできません。S01のCR1は2,000反復で単独誤検出4.35%、Wilson上限5.33%、被覆95.65%。交差依存下の多方向法は族Wilson上限10.71%、希少h5成功0/2,000、連続U真3ppでHolm後64.55%（Additive）。これらは既存較正で、今回追加の合成・実測検定は0件です。

IC02aの3ppは旧参考556試合、新しい算術感度では478〜2,985試合。1、2、5ppはそれぞれ4,296〜26,860、1,074〜6,715、172〜1,075。独立年度の観測・支持・依存・測定が未確認のため確定値はありません。厳格IC01は対照の公式完全性が確定せず算定不能。IC04の出塁・得点、IC07の元F21、同時計のIC05は主要から分ける候補です。

研究の定義を維持します。既存成果が支持する範囲は、特定の開発条件における関連と一部の予測追加情報です。独立再現、一般的な持続期間、因果・心理機序は判定不能です。研究者の選択により、既存証拠による全仮説の総括や記述的可視化の設計に進む余地があります。

[研究者への判断票](K_N5_Gate_Researcher_Decision_Sheet.md) · [Codex・Gemini引継ぎ](K_N5_Gate_Codex_Gemini_Handoff.md) · [次工程](K_N5_Gate_Next_Task.md) · [品質監査](K_N5_Gate_Final_Checklist.md) · [成果物一覧とハッシュ](../output/phase_k_n5_gate_run01/K_N5_Gate_Artifact_Manifest.csv)

## 安全な表の再生成

```bash
mkdir -p /tmp/kn5-gate-rebuild
python3 -B scripts/phase_kn5_gate.py --repo "$PWD" --gemini ../analytics_gemini \
  --downloads ~/Downloads --instruction /path/to/K-N5-Gate-instructions.txt \
  --docs docs --tests tests/test_phase_kn5_gate.py --out /tmp/kn5-gate-rebuild
python3 -B -m unittest discover -s tests -p test_phase_kn5_gate.py
```

生成は固定した既存集計と文書だけを入力とし、空フォルダに限定します。マニフェストの作成時刻は再生成時に更新されます。
