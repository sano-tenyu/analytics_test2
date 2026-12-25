# Pre-7 固定起点・持続と打ち切り

次投球、次PA、次守備、次登板を別時計として登録。A01は同半回の後続完了PAと物理投球機会、A05は同一投手・同半回の連続純粋PAと物理投球機会、A06は味方次守備半回で本人投手が継続する純粋PAを集計。長いhでは観測が激減する。PA時計と物理投球時計の可用性は交換できない。

A06の「味方の次守備がない」「次守備で投手が交代」「最初の純粋PAを照合できない」を別計上。代打と記録欠損、固定起点にさらにイベントが発生する場合の詳細分類は残る。A01/A05の経過秒は未算定、A06は次守備がある場合に時刻を確認。登板間は試合内の持続とは別の補助。次登板以降の新規追跡・休養の確認は未実施。観測機会喪失を失敗扱いしない。


[persistence_followup_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/persistence_followup_audit.csv>) · [censoring_audit.csv](</Users/tenyu/dataのコピー/research_pa_2026_build/phase_k_n0_pre_20261225/censoring_audit.csv>)
