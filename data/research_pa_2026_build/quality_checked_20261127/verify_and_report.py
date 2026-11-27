"""Independently reload delivered CSVs, reconcile raw endpoints, write audit."""
from prepare import *
from collections import Counter
import numpy as np

def md(df):
    def cell(x):return str(x).replace('|',' / ').replace('\n',' ')
    return '| '+' | '.join(map(cell,df.columns))+' |\n|'+'|'.join(['---']*len(df.columns))+'|\n'+'\n'.join('| '+' | '.join(cell(x) for x in row)+' |' for row in df.itertuples(index=False,name=None))+'\n'

def run():
    a,e,d,oldsample=read();q=pd.read_csv(ROOT/'research_pa_2026_quality_checked.csv',low_memory=False,dtype={'runner_state_before':'string','runner_state_after':'string','quality_runner_state_after':'string'})
    m=json.loads((ROOT/'quality_metrics.json').read_text());K=['game_pk','at_bat_number']
    # Do not assume writing and reading preserved the original columns.
    pd.testing.assert_frame_equal(a,q[a.columns],check_dtype=False)
    assert len(q)==184288 and not q.duplicated(K).any()
    first=d.groupby(K,sort=False).head(1).set_index(K);last=d.groupby(K,sort=False).tail(1).set_index(K);pa=a.set_index(K)
    first=first.reindex(pa.index);last=last.reindex(pa.index)
    checks=[]
    fields={'batter':'batter_start','pitcher':'pitcher_start','inning':'inning','inning_topbot':'inning_topbot','outs_when_up':'outs_before','on_1b':'on_1b_before','on_2b':'on_2b_before','on_3b':'on_3b_before','home_score':'home_score_before','away_score':'away_score_before'}
    for c,out in fields.items():
        mismatch=~(first[c].eq(pa[out])|(first[c].isna()&pa[out].isna()));checks.append(dict(check='raw_first_'+c,rows=len(pa),mismatches=int(mismatch.sum())))
    for c,out in {'batter':'batter_end','pitcher':'pitcher_end','events':'events','post_home_score':'home_score_after','post_away_score':'away_score_after'}.items():
        mismatch=~(last[c].eq(pa[out])|(last[c].isna()&pa[out].isna()));checks.append(dict(check='raw_last_'+c,rows=len(pa),mismatches=int(mismatch.sum())))
    cnt=d.groupby(K).size().reindex(pa.index);checks.append(dict(check='raw_rows_per_pa',rows=len(pa),mismatches=int(cnt.ne(pa.pitches_in_pa).sum())))
    checks.append(dict(check='raw_pitch_key_duplicates',rows=len(d),mismatches=int(d.duplicated(K+['pitch_number']).sum())))
    expected=d.groupby(K).cumcount()+1;checks.append(dict(check='raw_pitch_number_sequence',rows=len(d),mismatches=int(d.pitch_number.ne(expected).sum())))
    assert all(x['mismatches']==0 for x in checks)
    pd.DataFrame(checks).to_csv(ROOT/'independent_validation.csv',index=False)
    for f in ['analysis_eligible','eligible_pa_outcome_analysis','eligible_history_sequence','eligible_batter_behavior_analysis','eligible_pitcher_behavior_analysis','eligible_score_history_analysis','count_as_completed_pa_for_sequence']:
        assert q[f].isin([0,1]).all()
    assert q.loc[q.analysis_eligible.eq(1),'eligibility_exclusion_reasons'].isna().all()
    assert q.loc[q.analysis_eligible.eq(0),'eligibility_exclusion_reasons'].notna().all()
    assert q.loc[q.pa_status.ne('completed'),'count_as_completed_pa_for_sequence'].eq(0).all()
    def table(name):return pd.read_csv(ROOT/name,low_memory=False)
    gap=table('pa_gap_review_2026.csv');score=table('score_discontinuity_review_2026.csv');sup=table('supplemental_scoring_events_2026.csv');noncomp=table('noncompleted_pa_scoring_events_2026.csv');tr=table('truncated_pa_review_2026.csv');tm=table('terminal_missing_review_2026.csv');mp=table('multi_pitcher_review_2026.csv');mb=table('multi_batter_review_2026.csv');sample=table('quality_sample_validation.csv')
    assert (len(gap),len(score),len(tr),len(tm),len(mp),len(mb))==(38,41,329,110,47,23)
    assert gap.official_pitch_count.eq(0).all() and gap.official_outs.eq(3).all()
    assert score.score_delta_reconciled.eq(1).all() and score.official_score_endpoint_matches.eq(1).all()
    assert not sup.duplicated(['game_pk','at_bat_number','pbp_event_index','runner_id']).any()
    sums=sup.groupby('interval_id').supplemental_runs.sum();assert sums.reindex(score.interval_id).to_numpy().tolist()==(score.home_delta+score.away_delta).to_list()
    assert sample.raw_pa_all_fields_match.eq(1).all() and sample.official_comparison_conflicts.isna().all()
    assert mp.official_substitution_verified.eq(1).all() and mb.official_substitution_verified.eq(1).all()
    overlap=int((q.multi_pitcher_pa.eq(1)&q.multi_batter_pa.eq(1)).sum())
    # Inspect the two requested event samples using exact official runner types.
    required=[]
    for n,typ in [(42,'stolen_base_2b'),(73,'wild_pitch')]:
        r=sample[(sample.game_pk==823244)&(sample.at_bat_number==n)].iloc[-1]
        runner=json.loads(r.official_runners_json);assert any(x.get('details',{}).get('eventType')==typ for x in runner)
        required.append({'game_pk':823244,'PA':n,'公式イベント':typ,'raw/PA照合':'一致','投球行数':r.pitches_in_pa,'PA結果':r.events})
    protected=json.loads((ROOT/'protected_hashes.json').read_text());assert all(sha(Path(p))==h for p,h in protected.items())
    verification={'original_columns_unchanged':True,'protected_file_hashes_unchanged':True,'raw_pa_all_rows_match':True,'raw_pitch_key_duplicates':0,'raw_pitch_number_sequence_errors':0,'score_supplement_unique':True,'score_intervals_all_reconciled':True,'sample_rows':len(sample),'sample_mismatches':0,'multi_overlap':overlap,'noncompleted_scoring_events':len(noncomp),'verified_at':'2026-11-27'}
    (ROOT/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2))
    b=m['baseline'];report=[]
    report.append('# 2026年PA品質確定・補完 監査報告\n\n確認日：2026-11-27。対象は保存済みCSVに含まれる2,429試合。全MLB日程との網羅性照合は今回の対象外です。\n')
    report.append('## 結論\n\n**B：少数の特殊ケースを通常分析から除外すれば、team_pa_index と現在状態Sの作成へ進めます。**\n\n通常分析は183,781件、除外507件（0.2751%）。ただし、系列の母集団は完了PA183,849件です。分析対象だけに絞ってから連番を振ると、途中交代PA68件を飛ばして「直前3/5打席」を誤計数します。未完了439件と欠番由来の非PAイベント38件は完了打席数に加えず、イベント時系列として保持してください。S/H/Yおよびteam_pa_indexは今回は作成していません。\n')
    report.append('## 入力と確認範囲\n\n研究用PA表、途中イベント表、既存監査報告、既存サンプル47行を実際に読み込みました。元raw716,792行とも照合しました。既存30試合分のPBPキャッシュと追加取得済み521試合分を再利用し、今回の再開時には再取得していません。551試合・42,198観測PAについて公式の結果、終端打者・投手、回・表裏、終了得点を照合し、矛盾は0件でした。残る142,090観測PAはraw内部整合性による判定であり、公式全件照合済みではありません。\n\n元raw・研究用PA・途中イベント表はSHA-256が処理前後で一致。出力に含む元95列も再読込後に一致しました。各補完表にはsource / source_detail / official_pbp_checked / confidenceを保存しています。公式出典のJSONパス・ハッシュはofficial_source_manifest.csvに記録しました。\n')
    report.append('## 再集計\n\n'+md(pd.DataFrame([['総観測PA',b['rows']],['完了PA',b['statuses']['completed']],['truncated',329],['terminal event missing',110],['unknown status',0],['PAキー重複',0],['events欠損',110],['multi pitcher',47],['multi batter',23],['途中イベント表行数',b['event_rows']],['試合数',b['games']],['日付範囲','2026-03-25〜2026-09-27']],columns=['項目','結果']))+'\n前回値と一致しました。開始状態の主要16列はすべて欠損0。走者IDの空欄は無走者として扱い、欠落扱いしていません。\n')
    report.append(md(pd.DataFrame(list(b['inning'].items()),columns=['inning','観測PA数'])))
    report.append('## 分析可否の条件と件数\n\n'+(ROOT/'eligibility_policy.md').read_text().split('\n',1)[1]+'\n')
    report.append(md(pd.DataFrame([['analysis_eligible',m['analysis_eligible']],['analysis_eligible=0',m['excluded']]]+list(m['purpose_counts'].items()),columns=['フラグ','1の件数（除外は0の件数）'])))
    report.append('### 除外理由（重複あり）\n\n'+md(pd.DataFrame(list(m['exclusion_counts'].items()),columns=['理由','件数']))+'\n投手・打者双方が途中交代したPAは2件。未完了439件＋途中交代の完了PA68件＝507件です。除外行も品質確認済みPA表から削除していません。\n')
    report.append('## 特殊ケースの全件照合\n\n'+md(pd.DataFrame([
        ['欠番38件','non_pitch_event 38','全件0投球、走塁死・牽制死で3アウト。実完了PA欠落0、隣接PAの自動除外なし'],
        ['得点不連続41区間','non_pitch_run 25 / baserunning_event 16','ホーム22・ビジター19。打席内25・打席間16。全件公式走者得点数と直後得点一致'],
        ['truncated 329件','inning_end 327 / other 2','otherは打席未完了のサヨナラ。全件count_as_completed_pa_for_sequence=0'],
        ['結果欠損110件','inning_ended_by_baserunning 110','走塁死で3アウト。凡退に置換せず、完了PA数に加えない'],
        ['multi pitcher 47件','substitution_verified 47','rawの交代球と公式交代選手を全件照合。チーム完了PAとして1、単一投手分析は除外'],
        ['multi batter 23件','substitution_verified 23','交代を確認。公式終端打者と成績帰属を区別し、初期打者分析は除外'],
    ],columns=['対象','分類','判断'])))
    report.append('### 得点原因\n\n'+md(sup.event_type.value_counts().rename_axis('公式イベント').reset_index(name='得点行数'))+'\n41得点は全件公式の投球外actionに紐付き、41区間それぞれ+1点でした。rawの前観測postと次観測preの間に発生した得点で、raw行の消失を示すものではありません。supplemental_scoring_events_2026.csvに走者ID・公式イベント順・前後得点・raw観測境界を保存しました。既存PA差分にすでに含まれる打席内得点と重複加算しないよう、得点はイベントIDで統合してください。\n')
    report.append('### 未完了のまま得点したケース\n\n'+md(noncomp[['game_pk','at_bat_number','event_type','already_in_pa_score_delta']])+'\nnoncompleted_pa_scoring_events_2026.csvに保存。この表の得点は完了PAだけを残すと消えるため保持が必要です。すでにPA得点差に含まれる行へ追加加算するための表ではありません。\n\n824127 / PA77 は暴投によるサヨナラ、824664 / PA85 は盗塁と捕手悪送球によるサヨナラ。823328 / PA52 は盗塁・暴投得点と三塁走塁死が同じ投球で発生した攻撃終了でした。公式プレーのisComplete=trueは「打者のPA完了」と同義ではありません。\n')
    report.append('### 交代理由と公式成績帰属\n\n'+md(pd.DataFrame([['投手',*[(mp.substitution_reason==v).sum() for v in ['injury_or_ejection_context','reason_unspecified']]],['打者',*[(mb.substitution_reason==v).sum() for v in ['injury_or_ejection_context','reason_unspecified']]]],columns=['対象','同じPAに負傷・退場の記載あり','具体的理由未記載']))+'\n全交代の時点・新選手ID・公式記述・交代時カウントは各レビュー表のJSON列に保存しています。負傷・退場との因果は記述以上に推定していません。\n\n打者途中交代23件のofficial_result_batter（公式終端打者）は確認済みですが、official_credited_batter（公式成績の帰属先）は未確定のため空欄です。特に2ストライク後の交代では、終端打者と成績帰属が異なり得るため、この照合だけで断定していません。必要になった段階で公式成績帰属資料を追加照合してください。needs_manual_review=1 はこの23件、needs_manual_review_for_pa_quality=1 は0件です。チーム完了PAとして数えることには未解決点がありません。\n')
    report.append('## サンプルと全行検証\n\n39サンプル行（通常、未完了、結果欠損、欠番の前後、得点不連続、投手交代、打者交代、盗塁、暴投、サヨナラ等）をraw・PA・公式記録で照合しました。raw/PAの比較不一致0。quality_sample_validation.csvには各球の状態と公式の走者移動を保存しています。\n\n'+md(pd.DataFrame(required))+'\n全184,288観測PAについて、raw先頭行の打者・投手・回・表裏・アウト・各走者ID・前得点、末尾行の打者・投手・結果・後得点、球数を照合し、不一致0。raw投球キー重複0、各PA内のpitch_number連続性違反0。詳細はindependent_validation.csvです。\n')
    report.append('## 次工程で守る順序と残る制限\n\n1. 完了PA183,849件を母集団としてチーム別時系列とteam_pa_indexを作り、その後に用途別フラグを適用する。途中交代PA68件を先に削除しない。\n2. 未完了439件・欠番イベント38件は完了PA番号を進めず、イベント時系列に残す。補完得点41件と未完了PA内の得点を統合し、同じ得点を二重加算しない。\n3. Sの基準を「最初のraw観測球の直前」と明示する。PA番号区間の先頭から初球までに牽制などがある場合、保存済み開始状態はそれらより後になる。厳密なPA区間開始状態が必要なら当該公式イベントから別途復元する。\n4. 過去3/5PA・次3/5PAの窓は、今回のPA単体のeligibleだけでは保証されない。試合境界・右打切り・未完了途中イベントを窓全体で扱う。\n5. 打者交代PAの公式成績帰属と、投手交代PAの個人への結果帰属は、個人分析で必要になった時点で確認する。途中交代理由が明記されないものを負傷等に補わない。\n\n終了アウト・終了走者は公式照合した42,198観測PAについてquality_*の別列に保存しました。未照合142,090行のquality_*は空欄で、既存の終了状態列は上書きしていません。3アウト後のrunner_stateは公式プレー後の無走者表現です。次PAの開始状態を前PAの終了状態に代入していません。\n\nWE終了推定we_afterは既存の未検証値をそのまま残しています。quality_checkedというファイル名を理由にWE/RE終了値まで公式確定と解釈しないでください。開始WEを使うSは準備可能ですが、終了WE/REや変化量を使う研究には定義・検証が別途必要です。\n\n既存の途中イベント表は観測区間行と公式イベント行が混在しています。unknown_state_changeの全原因究明は今回していません。行数をそのまま物理イベント数として数えず、公式イベントのgame_pk / at_bat_number / pbp_event_indexと走者IDで照合してください。\n')
    report.append('## 出力と再実行\n\nresearch_pa_2026_quality_checked.csv が元95列を保存した品質フラグ付き全観測PA表、pa_quality_issues_2026.csv が除外・欠番・得点不連続周辺の確認表です。各分類の全件レビュー、補完得点、欠番非PAイベント、サンプル、集計JSON、入力ハッシュ、公式キャッシュを同じフォルダに保存しました。\n\nquality_check.py → verify_and_report.py の順に実行すれば、保存済みキャッシュを再利用して再生成できます。各CSVは一時ファイルへ書いてから置き換えるため、停止後に再実行可能です。対象公式記録が足りない場合だけfetch_target_pbp.pyを使用します（取得済みを再取得せず、待機とリトライあり）。元ファイルは変更しません。新出力は元ファイルと別フォルダです。\n')
    (ROOT/'pa_quality_audit_report.md').write_text('\n'.join(report),encoding='utf-8')
    print(json.dumps(verification,ensure_ascii=False))
if __name__=='__main__':run()
