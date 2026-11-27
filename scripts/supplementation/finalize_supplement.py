"""Publish rebuilt D1/D2 references, inventories and the final audit report."""
from pathlib import Path
import argparse,json,hashlib
import pandas as pd
import numpy as np
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();O=a.output;B=a.data_root/'research_pa_2026_build';K=['game_pk','at_bat_number']
def load(n,**kw):return pd.read_csv(O/(n+'.csv'),low_memory=False,**kw)
def save(f,n):f.to_csv(O/(n+'.csv'),index=False)
T=O/'rebuilt_data/research_pa_2026_build';HY=T/'future_outcome_build_20261127';HH=T/'history_build_20261127'
y=pd.read_csv(HY/'future_outcome_Y_2026.csv',low_memory=False)
save(y,'outcome_rebuilt_2026')
m=pd.read_csv(HY/'hypothesis_SHY_mapping_2026.csv');old=pd.read_csv(B/'metric_build_20261127/hypothesis_metric_mapping_2026.csv')
m['readiness_before']=m.hypothesis_id.map(old.set_index('hypothesis_id').readiness_status)
m['required_metrics']=m.hypothesis_id.map(old.set_index('hypothesis_id').related_metrics)
m['available_count']=m.S_H_Y_available_count;m['pending_count']=m.eligibility_pending_count;m['missing_count']=m.population-m.available_count
m['group_A_count']=np.nan;m['group_B_count']=np.nan
for i,row in m.iterrows():
    counts=json.loads(row.comparison_counts)
    if len(counts)==2:
        vals=list(counts.values());m.loc[i,'group_A_count']=vals[0];m.loc[i,'group_B_count']=vals[1]
m['supplement_status']='specific event eligibility remains conditional on exact event-state quality; see detailed rebuilt D2 mapping'
six=load('game_end_6th_we_supplemented_2026');sixhome=six[six.is_home_team.eq(1)]
h12=m.hypothesis_id.eq(12);m.loc[h12,'available_count']=six.we_at_end_of_6th.notna().sum()
m.loc[h12,'pending_count']=six.we_at_end_of_6th.isna().sum();m.loc[h12,'missing_count']=m.loc[h12,'pending_count']
m.loc[h12,'readiness_status']='partial' if sixhome.we_at_end_of_6th.isna().any() else 'ready'
m.loc[h12,'group_A_count']=six.we_near_50_flag_exact.eq(True).sum();m.loc[h12,'group_B_count']=six.we_near_50_flag_exact.eq(False).sum()
m.loc[h12,'supplement_status']='WE45–55 uses E confirmed same-model values; both teams remain paired within games'
# Event-time eligibility is evaluated at that endpoint, independently of PA-start eligibility.
ep=load('event_state_supplemented_2026',dtype={'runner_state_after':str})
paend=load('pa_end_state_supplemented_2026')
wp=load('we_wpa_supplemented_2026')
seq=pd.read_csv(B/'sequence_build_20261127/research_pa_2026_sequence.csv',low_memory=False)
endpoint=paend[K+['pa_end_event_order','pa_end_state_confirmed']].merge(wp[K+['home_we_after']],on=K,validate='one_to_one').merge(seq[K+['inning','inning_topbot','home_team']],on=K,validate='one_to_one')
ep=ep.merge(endpoint,on=K,how='left',validate='many_to_one')
ep['event_home_WE']=ep.home_we_after.where(ep.event_order.eq(ep.pa_end_event_order)&ep.pa_end_state_confirmed.eq(True))
ep['event_batting_WE']=np.where(ep.batting_team.eq(ep.home_team),ep.event_home_WE,1-ep.event_home_WE)
ep['event_score_diff']=(ep.home_score_after-ep.away_score_after)*np.where(ep.batting_team.eq(ep.home_team),1,-1)
rmap=load('position_player_pitching_2026').set_index(['game_pk','pitcher_id']).position_player_pitching_flag
ep['position_player']=pd.MultiIndex.from_arrays([ep.game_pk,ep.pitcher_id]).map(rmap)
bad=ep.inning.gt(9)|ep.event_score_diff.abs().ge(6)|ep.position_player.eq(1)|ep.event_batting_WE.lt(.05)|ep.event_batting_WE.ge(.95)
unknown=~ep.confirmed_flag|ep.position_player.isna()|ep.event_batting_WE.isna()|ep.outs_after.eq(3)
ep['event_core_eligible']=(~bad&~unknown).astype('boolean').mask(unknown&~bad)
save(ep[['event_id']+K+['event_batting_WE','event_score_diff','position_player','event_core_eligible']],'event_analysis_eligibility_2026')
epmap=ep.set_index('event_id').event_core_eligible
scoremap=pd.read_csv(HH/'score_path_history_2026.csv').merge(ep[ep.runs_scored.gt(0)].drop_duplicates(K+['home_score_after','away_score_after'],keep=False)[K+['home_score_after','away_score_after','event_id']],on=K+['home_score_after','away_score_after'],how='left',suffixes=('_anchor','_official'),validate='many_to_one').set_index('event_id_anchor').event_id_official
terminalkey=endpoint[K].astype(str).agg('/'.join,axis=1)
terminalmap=pd.Series('mlb/'+terminalkey+'/'+endpoint.pa_end_event_order.astype('Int64').astype(str),index=terminalkey)
for i,row in m.iterrows():
    file=HY/('hypothesis_unit_'+str(row.hypothesis_id)+'.csv')
    unit=pd.read_csv(file,low_memory=False)
    if row.analysis_unit in ['score','tie','advance','change','bunt'] and 'event_id' in unit:
        canon=[]
        for anchor in unit.event_id:
            parts=str(anchor).split('/')
            if parts[0] in ['move','action'] and len(parts)>=4:canon.append('mlb/'+'/'.join(parts[1:4]))
            elif parts[0]=='score':canon.append(scoremap.get(anchor))
            elif parts[0] in ['pa','bunt']:canon.append(terminalmap.get('/'.join(parts[1:3])))
            else:canon.append(None)
        flags=pd.Series(canon,index=unit.index).map(epmap).astype('boolean')
        good=unit.S_H_Y_available.eq(True)
        m.loc[i,'main_analysis_eligible_count']=(good&flags.eq(True).fillna(False)).sum()
        m.loc[i,'pending_count']=(good&flags.isna()).sum()
        unit['event_core_eligible']=flags;unit['canonical_event_id']=canon
        unit.to_csv(file,index=False)
        m.loc[i,'supplement_status']='Endpoint eligibility matched to canonical MLB event; remaining WE or inning-boundary state is pending'

save(m,'hypothesis_readiness_2026')
save(m[['hypothesis_id','analysis_unit','available_count','group_A_count','group_B_count','comparison_counts','main_analysis_eligible_count','pending_count','missing_count']],'hypothesis_sample_counts_2026')
# Exact event outcomes and full rebuilt histories are authoritative in nested D1/D2 tables.
paths=[
('S','rebuilt_data/research_pa_2026_build/state_build_20261127/current_state_S_2026.csv','game_pk+at_bat_number'),
('H','rebuilt_data/research_pa_2026_build/history_build_20261127/past_history_H_2026.csv','game_pk+at_bat_number'),
('Y','outcome_rebuilt_2026.csv','game_pk+at_bat_number'),
('event_Y','rebuilt_data/research_pa_2026_build/future_outcome_build_20261127/event_future_outcome_2026.csv','event_id'),
('PA_RE24','re24_pa_rebuilt_2026.csv','game_pk+at_bat_number'),
('metric_H','history_metrics_rebuilt_2026.csv','game_pk+at_bat_number'),
('eligibility','analysis_eligibility_2026.csv','game_pk+at_bat_number'),('event_eligibility','event_analysis_eligibility_2026.csv','event_id')]
save(pd.DataFrame(paths,columns=['table_role','relative_path','join_key']),'dataset_links')
end=load('pa_end_state_supplemented_2026');re=load('re24_pa_rebuilt_2026');w=load('we_wpa_supplemented_2026');e=load('analysis_eligibility_2026');roles=load('position_player_pitching_2026');ev=load('event_state_supplemented_2026');manifest=load('official_game_data_manifest')
summary=load('supplement_summary_2026')
reasons=e.core_exclusion_reasons.dropna().str.split('|').explode().value_counts().rename_axis('reason').reset_index(name='PA_count')
save(reasons,'exclusion_reason_counts')
summary.loc[len(summary)]=['multiple_exclusion_reasons',None,e.core_exclusion_reasons.fillna('').str.count(r'\|').gt(0).sum()]
for name,before,after in [('hypothesis_ready',12,m.readiness_status.eq('ready').sum()),('hypothesis_partial',24,m.readiness_status.eq('partial').sum()),('event_confirmed',None,ev.confirmed_flag.sum()),('position_player_PA',None,e.position_player_pitching_any_in_pa.eq(1).sum())]:
    summary.loc[len(summary)]=[name,before,after]
summary=summary.drop_duplicates('indicator',keep='last').reset_index(drop=True)
save(summary,'supplement_summary_2026')
for i,row in manifest.iterrows():
    path=Path(row['path'])
    if not path.exists():path=O/path
    with path.open('rb') as f:manifest.loc[i,'sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    manifest.loc[i,'source_url']=row.url
    manifest.loc[i,'path']=str(path.resolve().relative_to(O.resolve()))
    if row.kind=='boxscore':
        pbp=Path(row.pbp_path).resolve()
        manifest.loc[i,'pbp_path']=str(pbp)
        with pbp.open('rb') as f:manifest.loc[i,'pbp_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
        metadata=O/'official_cache'/f'{row.game_pk}_players.json.gz'
        with metadata.open('rb') as f:manifest.loc[i,'players_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
        manifest.loc[i,'players_source_url']=f'https://statsapi.mlb.com/api/v1.1/game/{row.game_pk}/feed/live?fields=gameData,players,id,primaryPosition,code,name,type,abbreviation'
    else:manifest.loc[i,'pbp_path']=manifest.loc[i,'path']
manifest['verified_date']='2026-11-27';save(manifest,'official_game_data_manifest')
# portable cache paths allow reruns after moving the output directory.
# Build scripts accept these manifest-relative paths too.
def table(df):
    df=df.fillna('—')
    return '| '+' | '.join(df.columns)+' |\n|'+'|'.join(['---']*len(df.columns))+'|\n'+'\n'.join('| '+' | '.join(str(v).replace('|','／') for v in row)+' |' for row in df.itertuples(index=False,name=None))
valid=load('supplement_validation_2026')
old_y=pd.read_csv(B/'future_outcome_build_20261127/future_outcome_Y_2026.csv',low_memory=False).set_index(K)
new_y=y.set_index(K).reindex(old_y.index)
changes=[]
for col in old_y.columns:
    if col in new_y:
        x=old_y[col];z=new_y[col];neq=~(x.eq(z)|(x.isna()&z.isna()))
        if neq.any():changes.append(dict(column=col,changed=int(neq.sum()),reason='official result attribution / reconstructed endpoint'))
save(pd.DataFrame(changes,columns=['column','changed','reason']),'outcome_changes')
inventory=load('supplement_inventory');remaining=load('remaining_supplement_required')
report=f"""# 作業E-2　不足データ補完
更新日 2026-11-27。判定B。全184,288観測PAを保持して補完した。作業Fは適格性・履歴・未来窓の確認できた条件に限定して進める。

## 補完前後
{table(summary)}

## データと照合
MLB公式play-by-play、試合feed、boxscore、試合当日の登録ポジションを使用。既存公式PBP551試合を再利用し、新規PBP1,878試合と当日登板情報2,429試合を追加した。URLとハッシュはofficial_game_data_manifest.csv。打席キーに加え、打者・投手・回・表裏・結果・得点を照合。合致しない状態は空欄。全試合の取得成功をビルド前に必須としている。照合・判定は自動処理で行い、開幕戦と特殊例を保存CSVで確認した。キャッシュは再利用、失敗は最大4回試行する。

## 終了状態とRE24
RE推定表は作業Eのfold別24状態を固定した。3アウト終了RE=0、残塁は別列。PA番号と公式の打席IDの一致に加え結果・選手・得点を検証。PA終了後に別イベントのある場合は保留する。補完前後の種類別率はre24_coverage_bias.csv。観測不足による0埋めは行わない。

## 野手登板と主分析
当該試合のgameData.players.primaryPositionを当日の投手登板記録と照合。Pは通常投手、TWPは二刀流として別記録、野手・DHは野手登板。未分類は不明。投球データ内の全投手を照合し、打席途中交代で一部不明なら全体の判定を保留。
共通条件を満たすPAは{e.core_analysis_eligible.eq(True).sum():,}、保留{e.core_analysis_pending.sum():,}、除外{e.core_analysis_eligible.eq(False).sum():,}。必要なH/Y窓は各仮説でさらに条件を追加。除外理由の重複はanalysis_eligibility_2026.csvで管理。

## WE
元の確認済みWPAと6回終了WEは保持。未確認WPAは公式終了状態と次の開始状態・得点の連続性、および同モデルdeltaの対応を全て確認した場合のみ補完。独立したWEモデルの検証とは扱わない。残った{remaining.needed_information.eq('WPA').sum()}打席、6回終了{sixhome.we_at_end_of_6th.isna().sum()}試合は同モデルの確定記録が必要。異なるMLBモデル値で埋めない。

## S・H・Y
rebuilt_dataの新版Sに役割判定を反映し、既存D-1/D-2コードを再利用して公式記録全試合から履歴・未来結果を再作成した。元のS・H・Yは保存。新版で継続保持したCの旧注記は元時点の監査情報であり、分析可否の正本はanalysis_eligibility_2026.csvのE-2フラグと理由列。PAのRE24・WPA・LI履歴は固定した作業Eの推定に対応するhistory_metrics_rebuiltに保存。dataset_links.csvが結合方法を定める。イベントはevent_idで結合し、同一PAの複数走者・同一投球上の複数記録を区別。元のイベント起点と公式順序の対応はevent_anchor_mapping.csv。得点起点のglobal orderは公式playEvents indexに直接転用しない。

## 仮説と残件
準備状況 {m.readiness_status.value_counts().to_dict()}。仮説が支持されたことを示す判定ではない。非PAの適格性と直後Sの対応には各起点の確認フラグを使う。group_A/Bは2カテゴリの場合のみ件数を記載し、3分類以上はcomparison_countsを参照。仮説12のgroup_Aは確定WE45〜55%、group_Bは範囲外。チーム行は独立試合として数えない。
{table(remaining.groupby(['unit','needed_information']).size().reset_index(name='records'))}

## 検証と実行
{len(valid)}項目中失敗{(~valid.passed).sum()}。元データとA〜Eのハッシュはinput_integrityで処理前後照合。全観測のキー・順序、RE24式、WPA視点、先行H参照、分割を保存後CSVで再確認した。再構築したD-1/D-2の固有検証も各フォルダに保存。
コードはfetch_official.py、fetch_players.py、build_supplement.py、rebuild_history_outcome.py、validate_supplement.py、finalize_supplement.py。順序はREADME。大量データはiCloudへ保存し、Gitにはコード・設定例・小規模サマリーとメモを追加する。

## 制約
WEはSavant内部のモデル実装が非公開。途中イベントで複数原因のある変化は区間・公式原因列を併用。投手個人の責任失点は公式runner responsiblePitcherが存在する行に限定し、チーム得点から推定しない。進塁打は打者アウトの打球で既存走者が進んだ公式記録。バント企図は投球記述から確認できる範囲。全仮説の共通対象・同じ窓への限定は研究上の選択を伴う。観察研究から因果効果を自動的に確定しない。
"""
(O/'supplement_build_audit_report.md').write_text(report)
(O/'data_dictionary.md').write_text("""# E-2データ辞書
キーはPAがgame_pk+at_bat_number、公式イベントがmlb/game_pk/at_bat_number/playEvents.index、走者移動は同じイベントIDと走者ID。runner_stateは一二三塁の順の文字列。3アウト後の通常RE用配置000と残塁用配置を区別する。
pa_end_state_supplementedは公式一致した終了状態、失敗理由、出典。confirmed=falseの終端候補は分析に使わない。走者IDの空欄と走者なしは確認フラグと併用。
position_player_pitchingは試合×投手。classification_sourceを参照し、通常ポジションの不明を0にしない。analysis_eligibilityは全PA、core保留は空欄。必要H/Yは仮説別に追加。
re24_pa_rebuiltのre24_Eが旧値、re24がE-2版。foldと分割はEから保持。history_metrics_rebuiltのlast_Npaは自軍の先行完了打席、欠損があれば完全合計は空欄。partial_sumとknown_countを併用。
event_stateは公式順序の観測前後状態。event RE24とPA RE24には区間の重複がある。加算時は互いに重ならないイベント集合を選ぶ。runner_advanceのresponsible_pitcherは公式の責任投手。空欄は未確認。
再構築した全S/H/YとイベントYはdataset_links.csv。旧PA未来結果との差分はoutcome_changes.csv。hypothesis_sample_countsのcomparison_countsが多分類の件数。readyは比較準備の可否。
元のA〜Eは参照専用。E-2は再実行でE-2自身の成果物を更新する。公式キャッシュは再利用する。学習・検証・最終評価はEと同じ試合区分。
""")
print('Finalized E2',summary.to_dict('records'),flush=True)
