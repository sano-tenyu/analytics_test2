"""Run with Python, pandas and numpy. Writes alongside this script."""
from pathlib import Path
from bisect import bisect_left,bisect_right
import hashlib,json
import numpy as np
import pandas as pd

out=Path(__file__).resolve().parent
base=out.parent
quality=base/'quality_checked_20261127'
sources={}
def load(name,folder=quality):
    path=folder/name
    sources[path]=hashlib.sha256(path.read_bytes()).hexdigest()
    return pd.read_csv(path,dtype=str,keep_default_na=False)
def write(frame,name):
    path=out/name
    temp=path.with_suffix('.tmp')
    frame.to_csv(temp,index=False)
    temp.replace(path)
def reread(name):return pd.read_csv(out/name,dtype=str,keep_default_na=False)
def markdown(frame):
    return '\n'.join(['| '+' | '.join(frame.columns)+' |','|'+'---|'*len(frame.columns)]+['| '+' | '.join(map(str,row))+' |' for row in frame.itertuples(index=False,name=None)])
q=load('research_pa_2026_quality_checked.csv')
report_path=quality/'pa_quality_audit_report.md'
assert '183,781' in report_path.read_text()
events=load('pa_events_2026.csv',base)
gap=load('pa_gap_review_2026.csv')
score=load('supplemental_scoring_events_2026.csv')
interval=load('score_discontinuity_review_2026.csv')
noncomp=load('noncompleted_pa_scoring_events_2026.csv')
reviews={s:load(f'{s}_review_2026.csv') for s in ['truncated_pa','terminal_missing','multi_pitcher','multi_batter']}
key=['game_pk','at_bat_number']
original=list(q)
q=q.sort_values(['game_date']+key,key=lambda s:s if s.name=='game_date' else s.astype(int)).reset_index(drop=True)
a=q.copy()
done=a.count_as_completed_pa_for_sequence.eq('1')
eligible=a.analysis_eligible.eq('1')
counts=[len(a),done.sum(),eligible.sum(),(~eligible).sum(),a.is_truncated.eq('1').sum(),a.terminal_event_missing.eq('1').sum(),a.multi_pitcher_pa.eq('1').sum(),a.multi_batter_pa.eq('1').sum(),len(gap),len(interval),a.duplicated(key).sum()]
assert counts==[184288,183849,183781,507,329,110,47,23,38,41,0]
assert done.equals(a.is_completed.eq('1'))
assert [len(x) for x in reviews.values()]==[329,110,47,23]
top=a.inning_topbot.eq('Top')
assert a.inning_topbot.isin(['Top','Bot']).all()
a['batting_team']=a.away_team.where(top,a.home_team)
a['fielding_team']=a.home_team.where(top,a.away_team)
a['is_home_batting']=(~top).astype(int)
a['is_home_fielding']=top.astype(int)
a['half_inning_index']=a.inning.astype(int)*2-top.astype(int)
a['game_pa_observation_index']=a.groupby('game_pk').cumcount()+1
groups={'game_pa_index':['game_pk'],'team_pa_index':['game_pk','batting_team'],'half_inning_pa_index':['game_pk','half_inning_index'],'fielding_team_pa_index':['game_pk','fielding_team']}
for col,g in groups.items():
    a[col]=(a[done].groupby(g).cumcount()+1).reindex(a.index).astype('Int64')
team=groups['team_pa_index']
half=groups['half_inning_pa_index']
for direction,sign in [('prev',1),('next',-1)]:
    for partition,ending in [(team,''),(half,'_same_half_inning')]:
        grouped=done.groupby([a[c] for c in partition])
        available=grouped.cumsum()-done.astype(int) if sign==1 else grouped.transform('sum')-grouped.cumsum()
        for n in [1,3,5]:a[f'has_{direction}_{n}pa'+ending]=(available>=n).astype(int)
    # Carry the nearest completed row across incomplete observations, then shift strictly.
    grouping=[a[c] for c in team]
    for src,dest in [('at_bat_number','at_bat_number'),('team_pa_index','index'),('half_inning_index','half')]:
        field=a[src].where(done).groupby(grouping)
        filled=field.ffill() if sign==1 else field.bfill()
        ref=filled.groupby(grouping).shift(sign).astype('Int64')
        if dest=='half':a[f'{direction}_team_pa_same_half_inning']=ref.eq(a.half_inning_index).astype('Int64')
        else:a[f'{direction}_team_pa_{dest}']=ref
    a[f'has_{direction}_team_pa']=a[f'has_{direction}_1pa']
    # Nearest ineligible completed PA on this side, measured in team sequence positions.
    bad=a.team_pa_index.where(done&~eligible).groupby(grouping)
    nearest=(bad.ffill() if sign==1 else bad.bfill()).groupby(grouping).shift(sign)
    distance=sign*(a[f'{direction}_team_pa_index']-nearest)
    for n in [3,5]:a[f'{direction}_{n}pa_contains_ineligible']=distance.lt(n).fillna(False).astype('Int64').where(a[f'has_{direction}_{n}pa'].eq(1))
write(a,'research_pa_2026_sequence.csv')
write(a[done],'completed_pa_sequence_2026.csv')
# The mapping is a crosswalk of evidence records. Additive score/event measures use distinct keys.
frames=[]
def add(df,kind):
    df=df.copy()
    df['record_kind']=kind
    df['source_record_number']=np.arange(len(df))+1
    frames.append(df)
add(events,'original_event')
add(gap.assign(at_bat_number=gap.missing_at_bat_number,inning=gap.official_inning,inning_topbot=gap.official_half,event_type=gap.official_event),'gap_non_pa')
add(score,'score_interval')
add(noncomp,'noncompleted_score')
for s,df in reviews.items():
    add(df.assign(event_type=df.official_event if s in ['truncated_pa','terminal_missing'] else s+'_change'),s)
mapping=pd.concat(frames,ignore_index=True).fillna('')
lookup=a.set_index(key)
clubs=a.groupby('game_pk')[['away_team','home_team']].first()
ordered={g:sorted(zip(f.at_bat_number.astype(int),f.game_pa_index.astype(int))) for g,f in a[done].groupby('game_pk')}
links=[]
for r in mapping.itertuples():
    g,n=r.game_pk,int(r.at_bat_number)
    observed=(g,str(n)) in lookup.index
    z=lookup.loc[(g,str(n))] if observed else None
    h=int(z.half_inning_index) if observed else 2*int(r.inning)-int(r.inning_topbot=='Top')
    seq=ordered[g];i=bisect_left(seq,(n,0));j=bisect_right(seq,(n,10**6))
    idx=r.pbp_event_index
    origin=r.record_kind
    # Scoring runner key unifies evidence of the same run; action key identifies the official play event.
    action=f'{g}/{n}/{int(float(idx))}' if idx!='' else ''
    run=f'{action}/{r.runner_id}' if origin in ['score_interval','noncompleted_score'] else ''
    links.append(dict(half_inning_index=h,related_game_pa_index=z.game_pa_index if observed else None,related_team_pa_index=z.team_pa_index if observed else None,related_observation_index=z.game_pa_observation_index if observed else None,preceding_completed_pa_index=seq[i-1][1] if i else None,following_completed_pa_index=seq[j][1] if j<len(seq) else None,official_action_key=action,official_run_key=run,scoring_team=(clubs.loc[g,'away_team'] if h%2 else clubs.loc[g,'home_team']) if run else '',mapping_id=f'{origin}/{r.source_record_number}'))
mapping=pd.concat([mapping,pd.DataFrame(links)],axis=1)
write(mapping,'pa_event_sequence_mapping_2026.csv')
# Independent chronological pass over the reloaded file, including strict references from incomplete rows.
v=reread('research_pa_2026_sequence.csv')
completed=reread('completed_pa_sequence_2026.csv')
pd.testing.assert_frame_equal(v[original],q)
pd.testing.assert_frame_equal(completed,v.loc[done].reset_index(drop=True))
issues=[]
def check(name,bad):
    mask=pd.Series(bad,index=v.index).fillna(False)
    if mask.any():
        for r in v.loc[mask,key].itertuples(index=False):issues.append([name,*r,1])
    else:issues.append([name,'','',0])
for col,g in groups.items():
    expected=completed.groupby(g)[col].transform(lambda x:np.arange(1,len(x)+1))
    check(col,v[col].ne('').ne(done))
    assert np.array_equal(expected.to_numpy(int),completed[col].to_numpy(int))
check('攻守',v.batting_team.eq(v.fielding_team)|v.batting_team.ne(v.away_team.where(top,v.home_team))|v.fielding_team.ne(v.home_team.where(top,v.away_team)))
check('試合進行',v.at_bat_number.astype(int).groupby(v.game_pk).diff().le(0)|~v.half_inning_index.astype(int).groupby(v.game_pk).diff().fillna(0).isin([0,1]))
check('観測順',v.game_pa_observation_index.astype(int).ne(v.groupby('game_pk').cumcount()+1))
for (game,club),df in v.groupby(team,sort=False):
    comp=df[df.is_completed=='1']
    nums=comp.at_bat_number.to_numpy(int)
    cur=df.at_bat_number.to_numpy(int)
    for direction,positions,sign in [('prev',np.searchsorted(nums,cur)-1,-1),('next',np.searchsorted(nums,cur,side='right'),1)]:
        for n in [1,3,5]:
            pos=positions+sign*(n-1)
            valid=(pos>=0)&(pos<len(nums));bound=pos.clip(0,len(nums)-1)
            assert np.array_equal(df[f'has_{direction}_{n}pa'].to_numpy(int),valid)
            assert np.array_equal(df[f'has_{direction}_{n}pa_same_half_inning'].to_numpy(int),valid&(comp.half_inning_index.to_numpy()[bound]==df.half_inning_index.to_numpy()))
            if n==1:
                for col,values in [('index',np.arange(1,len(nums)+1)),('at_bat_number',nums)]:
                    assert np.array_equal(df[f'{direction}_team_pa_{col}'].to_numpy(),np.where(valid,values[bound].astype(str),''))
            else:
                contains=np.zeros(len(df),bool)
                for j in range(n):contains|=comp.analysis_eligible.to_numpy()[(positions+sign*j).clip(0,len(nums)-1)]=='0'
                assert np.array_equal(df[f'{direction}_{n}pa_contains_ineligible'].to_numpy(),np.where(valid,contains.astype(int).astype(str),''))
issues.extend([[s,'','',0] for s in ['前後参照・相互接続','試合・攻撃チームの誤接続','窓の存在・除外PA混入','元列・完了部分表']])
mapped=reread('pa_event_sequence_mapping_2026.csv')
assert len(mapped)==sum(map(len,frames)) and mapped.mapping_id.is_unique
assert mapped.related_observation_index.eq('').equals(mapped.record_kind.eq('gap_non_pa'))
assert mapped.loc[mapped.record_kind.eq('score_interval'),'interval_id'].nunique()==41
assert mapped.loc[mapped.record_kind.eq('gap_non_pa'),['preceding_completed_pa_index','following_completed_pa_index']].ne('').all().all()
assert mapped.loc[mapped.record_kind.eq('original_event'),events.columns].reset_index(drop=True).equals(events)
assert all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in sources.items())
issues.extend([[s,'','',0] for s in ['イベント対応','欠番の前後対応','補完41区間','元CSVハッシュ']])
validation=pd.DataFrame(issues,columns=['check','game_pk','at_bat_number','anomalies'])
write(validation,'pa_sequence_validation_2026.csv')
assert validation.anomalies.sum()==0
window_cols=[c for c in a if c.startswith(('has_prev_','has_next_')) and not c.endswith('team_pa') or c.endswith('contains_ineligible')]
windows=pd.DataFrame([[c,int(a.loc[done,c].sum()),int(a.loc[eligible,c].sum())] for c in window_cols],columns=['参照条件','全完了PA','通常対象PA'])
samples=[]
display=key+['inning','inning_topbot','events','pa_status','analysis_eligible','game_pa_index','team_pa_index','half_inning_pa_index','prev_team_pa_at_bat_number','next_team_pa_at_bat_number']
def example(label,df):
    samples.append('### '+label+'\n\n'+markdown(df[display].astype('string').fillna('').astype(str)))
op=a[a.game_pk=='823244']
example('開幕戦2回表',op[op.half_inning_index.eq(3)])
example('開幕戦の盗塁と暴投',op[op.at_bat_number.isin(['42','73'])])
for h,df in op.groupby('half_inning_index'):
    if len(df)==3 and df.events.isin(['strikeout','field_out']).all():
        example('三者凡退',df);break
reached=op.events.isin(['single','double','triple','walk','home_run','hit_by_pitch'])
i=op.index[(reached & reached.shift(fill_value=False) & op.half_inning_index.eq(op.half_inning_index.shift()))][0]
example('連続出塁',a.loc[[i-1,i]])
for title,df in [('攻守交代をまたぐNYY',op[(op.batting_team=='NYY')&op.team_pa_index.isin([3,4])]),('延長',a[a.inning.astype(int)>9].head(3)),('途中投手交代',a[a.multi_pitcher_pa=='1'].head(1)),('途中打者交代',a[a.multi_batter_pa=='1'].head(1)),('未完了',a[a.is_truncated=='1'].head(1)),('走塁死終了',a[a.terminal_event_missing=='1'].head(1))]:example(title,df)
g=gap.iloc[0];example('欠番の前後',a[(a.game_pk==g.game_pk)&a.at_bat_number.isin([g.previous_pa,g.next_pa])])
s=interval[interval.same_pa=='False'].iloc[0];example('得点不連続の前後',a[(a.game_pk==s.game_pk)&a.at_bat_number.astype(int).isin([int(float(s.prev_at_bat_number)),int(s.at_bat_number)])])
w=reviews['truncated_pa'].query("classification_detail=='walkoff_before_pa_completion'").iloc[0]
example('サヨナラ終了',a[(a.game_pk==w.game_pk)&(a.at_bat_number==w.at_bat_number)])
r=a[done&a.prev_3pa_contains_ineligible.eq(1)].iloc[0]
example('通常対象外を含む直前3打席と当該打席',a[(a.game_pk==r.game_pk)&(a.batting_team==r.batting_team)&a.team_pa_index.between(r.team_pa_index-3,r.team_pa_index)])
summary=f'観測 {len(v):,}行、完了 {len(completed):,}件、通常対象 {eligible.sum():,}件、未完了 {(~done).sum()}件。{a.game_pk.nunique():,}試合、試合・攻撃チーム {a.groupby(team).ngroups:,}組、半イニング {a.groupby(half).ngroups:,}組。'
(out/'pa_sequence_audit_report.md').write_text('# 作業B　PA時系列\n\n判定A。作業Cの現在状態S作成へ進めます。'+summary+'\n\n作業Aの再集計値は指定値と全項目一致。元の全列を文字列として読み戻して比較しました。通常対象外の完了68件も番号を進めます。未完了439件は観測番号のみ進め、前後の完了PAを参照できます。\n\n'+markdown(validation)+'\n\n'+markdown(windows)+'\n\n'+markdown(mapped.record_kind.value_counts().rename_axis("対応元").reset_index(name="行数"))+'\n\n未対応イベント0件。欠番38件は元番号の位置に前後の試合内完了番号を付けました。対応表の行数は資料のレコード数です。original_eventの観測区間は状態差、交代・未完了レビューは同じPAの説明です。資料別の行を加算せず、公式アクションはofficial_action_key、得点補完はofficial_run_keyの一意値を使用します。元イベントのevent_orderはPA内表示順で、複数資料をまたぐ物理イベント順ではありません。原因不明の観測区間は確定イベント数に含めません。得点はすでにPA前後差に含まれる場合があります。\n\n試合・守備チーム・投手開始/終了IDと投球別の担当投手から将来の登板中対戦順を作成可能です。途中交代47件の個人成績帰属は別途確認が必要です。窓の存在と前後参照はデータ管理専用です。未来情報をモデルへ入力しないでください。\n\n以下は元表との全列一致を確認した行です。\n\n'+'\n\n'.join(samples))
rows=[]
for c in a.columns[len(original):]:
    group='試合・攻撃チーム';missing='なし';typ='整数';predict='管理用';meaning=''
    if c in ['batting_team','fielding_team','is_home_batting','is_home_fielding']:
        meaning='表はビジター攻撃、裏はホーム攻撃。'+{'batting_team':'攻撃チーム','fielding_team':'守備チーム','is_home_batting':'ホーム攻撃なら1','is_home_fielding':'ホーム守備なら1'}[c];group='観測PA';typ='文字列' if c.endswith('team') else '整数';predict='開始時既知'
    elif c=='half_inning_index':meaning='回×2から表のみ1を引いた半イニング順';group='試合';predict='開始時既知'
    elif c=='game_pa_observation_index':meaning='未完了を含む元番号昇順の1始まり観測順';group='試合'
    elif c in groups:meaning='元番号昇順の完了打席連番。1から開始';group=' + '.join(groups[c]);missing='未完了'
    else:
        side='直前' if 'prev' in c else '直後'
        if 'contains' in c:meaning=side+('3' if '_3pa' in c else '5')+'完了打席に通常分析対象外があれば1';missing='窓不足'
        elif c.startswith('has_'):
            n=c.split('_')[2].replace('pa','');meaning=side+(n if n.isdigit() else '1')+'完了打席が存在すれば1'
            if 'same_half' in c:group+='・同じ半イニング'
        else:
            meaning=side+'完了打席の'+('元打席番号' if c.endswith('at_bat_number') else '同じ半イニングなら1' if c.endswith('inning') else '攻撃チーム内連番');missing='該当参照先なし'
    rows.append([c,typ,meaning,group,missing,'攻守・打席順の特定' if not ('prev' in c or 'next' in c) else '参照窓の検査',predict])
(out/'data_dictionary.md').write_text('# PA表に追加した列\n\n'+markdown(pd.DataFrame(rows,columns=['列名','型','意味・算出法','単位','欠損','用途','説明変数への利用']))+'\n\nイベント対応表ではmapping_idが資料内行を特定し、record_kindが資料種別を示します。related_*は同じ元PA番号の観測順・試合／攻撃完了順、preceding/following_completed_pa_indexは当該元番号の外側で最も近い試合内完了順です。欠番ではrelated_*は空欄です。official_action_keyは試合／元番号／公式イベント位置、official_run_keyはさらに得点走者IDを含みます。公式キー空欄は未対応または対象外を表します。scoring_teamは得点補完行の攻撃側です。これらは結合・照合専用です。')
print(summary);print(markdown(windows));print(samples[0])
