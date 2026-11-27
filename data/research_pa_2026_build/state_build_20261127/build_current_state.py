"""Build state S from local inputs. Run with Python, pandas and numpy."""
from pathlib import Path
import hashlib,json,itertools
import pandas as pd
import numpy as np
out=Path(__file__).resolve().parent
data=out.parent.parent
base=data/'research_pa_2026_build'
seq=base/'sequence_build_20261127'
qa=base/'quality_checked_20261127'
hashes={}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def track(p):
    hashes[p]=digest(p)
    return p
def read(p,**kw):return pd.read_csv(track(p),**kw)
def save(df,name):
    tmp=out/(name+'.tmp');df.to_csv(tmp,index=False);tmp.replace(out/name)
K=['game_pk','at_bat_number']
q=read(seq/'research_pa_2026_sequence.csv',dtype=str,keep_default_na=False)
completed=read(seq/'completed_pa_sequence_2026.csv',dtype=str,keep_default_na=False)
events=read(seq/'pa_event_sequence_mapping_2026.csv',low_memory=False)
for name in ['pa_sequence_audit_report.md','data_dictionary.md']:assert track(seq/name).read_text()
d=q.is_completed.eq('1');ok=q.analysis_eligible.eq('1')
assert completed.equals(q[d].reset_index(drop=True));del completed
assert [q.game_pk.nunique(),q.groupby(['game_pk','batting_team']).ngroups,q.groupby(['game_pk','half_inning_index']).ngroups,len(q),d.sum(),ok.sum(),(~d).sum(),(d&~ok).sum(),q.duplicated(K).sum()]==[2429,4858,43203,184288,183849,183781,439,68,0]
mapping=dict(inning='inning',inning_topbot='inning_topbot',batter='batter_start',pitcher='pitcher_start',stand='stand',p_throws='p_throws',outs_when_up='outs_before',home_score='home_score_before',away_score='away_score_before',bat_score='bat_score_before',fld_score='fld_score_before',home_win_exp='home_we_before',bat_win_exp='we_before',balls='balls_before',strikes='strikes_before',n_thruorder_pitcher='n_thruorder_pitcher_before',pitch_number='first_pitch_number')
for n in '123':mapping['on_'+n+'b']='on_'+n+'b_before'
r=read(data/'statcast_2026_regular_season_raw.csv',usecols=list(mapping)+K+['description','release_speed','bat_score_diff','post_home_score','post_away_score']).sort_values(K+['pitch_number']).reset_index(drop=True)
assert not r.duplicated(K+['pitch_number']).any()
automatic=r.description.isin(['automatic_ball','automatic_strike'])
assert r.description.notna().all()
r['prior_pitches']=(~automatic).astype(int).groupby([r.game_pk,r.pitcher]).cumsum()-(~automatic).astype(int)
idx=pd.MultiIndex.from_frame(q[K].astype(int))
first=r.drop_duplicates(K).set_index(K).loc[idx].reset_index()
def prior_observed():
    participants=r[K+['pitcher']].drop_duplicates().merge(q[K+['is_completed']].astype(int),on=K,validate='many_to_one')
    participants['prior']=participants.groupby(['game_pk','pitcher']).is_completed.cumsum()-participants.is_completed
    return first[K+['pitcher']].merge(participants,on=K+['pitcher'],validate='one_to_one').prior
validation=[]
def check(name,valid):
    v=pd.Series(valid).fillna(False)
    validation.append(dict(check=name,checked=len(v),mismatches=int((~v).sum())))
    assert v.all(),(name,int((~v).sum()))
def compare(a,b):
    if a.name in ['inning_topbot','stand','p_throws']:return a.to_numpy()==b.to_numpy()
    return np.isclose(pd.to_numeric(a),pd.to_numeric(b),atol=1e-10,rtol=0,equal_nan=True)
for src,dst in mapping.items():check('raw_first/'+dst,compare(first[src],q[dst]))
a=q.copy();meta={}
def put(name,value,definition,source='最初の観測行の開始状態',cat='補助S'):
    a[name]=value;meta[name]=(definition,source,cat)
num=lambda c:pd.to_numeric(q[c])
inning=num('inning');outs=num('outs_before');top=q.inning_topbot.eq('Top')
put('state_reference_type','before_first_observation','最初の投球または自動判定直前',cat='管理')
put('state_reference_pitch_number',first.pitch_number,'最初の観測行のpitch_number',cat='管理')
put('state_source','statcast_first_observation','raw先頭行と作業B開始列を照合',cat='管理')
put('extra_inning_flag',(inning>9).astype(int),'10回以降')
put('regulation_inning_flag',inning.between(1,9).astype(int),'1〜9回',cat='管理')
put('regular_season_flag',q.game_type.eq('R').astype(int),'game_typeがR',cat='管理')
put('inning_phase',np.select([inning<=3,inning<=6,inning<=9],['early','middle','late'],default='extra'),'1〜3回 early、4〜6 middle、7〜9 late、延長 extra')
diff=num('bat_score_before')-num('fld_score_before')
put('score_diff',diff,'攻撃得点−守備得点',cat='主要S')
put('fielding_score_diff',-diff,'守備得点−攻撃得点')
put('home_score_diff',num('home_score_before')-num('away_score_before'),'ホーム得点−ビジター得点')
put('abs_score_diff',diff.abs(),'攻撃点差の絶対値')
put('large_score_diff_flag',(diff.abs()>=6).astype(int),'絶対点差6以上',cat='管理')
put('score_state',np.select([diff>0,diff<0],['leading','trailing'],default='tied'),'攻撃側点差の符号')
check('score perspective',(a.home_score_diff.where(~top,-a.home_score_diff)==diff)&diff.eq(first.bat_score_diff))
for i,c in enumerate(['no_out_flag','one_out_flag','two_out_flag']):put(c,(outs==i).astype(int),f'開始アウト数が{i}')
put('outs_remaining',3-outs,'3−開始アウト数')
bits=[]
for n in '123':
    c='runner_on_'+n+'b';put(c,q['on_'+n+'b_before'].ne('').astype(int),n+'塁の走者IDあり');bits.append(a[c])
one,two,three=bits
put('runner_state',one.astype(str)+two.astype(str)+three.astype(str),'一・二・三塁の順で占有を示す3文字',cat='主要S')
check('known runner state',a.runner_state.eq(q.runner_state_before)&q.missing_start_state.eq('0'))
put('runners_count',one+two+three,'走者人数')
put('risp_count',two+three,'二塁・三塁走者人数')
for c,x,definition in [('risp_flag',a.risp_count>0,'二塁または三塁に走者'),('bases_loaded_flag',a.runners_count==3,'走者3人'),('bases_empty_flag',a.runners_count==0,'走者なし'),('runner_on_3b_flag',three,'三塁に走者')]:put(c,x.astype(int),definition)
put('base_out_state',outs.astype(str)+'_'+a.runner_state,'開始アウト数と3桁走者状態')
check('24 states',[set(a.base_out_state)=={f'{o}_{b:03b}' for o in range(3) for b in range(8)}])
hw=num('home_we_before')
put('away_we_before',(1-hw).round(10),'1−ホーム開始WE')
put('batting_we_before',hw.where(~top,a.away_we_before),'裏はホームWE、表は1−ホームWE。境界の浮動小数誤差を除く',cat='主要S')
put('fielding_we_before',(1-a.batting_we_before).round(10),'1−攻撃側開始WE')
we=a.batting_we_before;wediff=(we-first.bat_win_exp).abs()
put('we_near_50_flag',we.between(.45,.55).astype(int),'攻撃WEが0.45以上0.55以下')
put('we_extreme_flag',((we<.05)|(we>=.95)).astype(int),'攻撃WEが0.05未満または0.95以上',cat='管理')
check('WE range',we.between(0,1)&hw.between(0,1)&first.bat_win_exp.between(0,1))
hands=q.stand.isin(['R','L'])&q.p_throws.isin(['R','L'])
put('same_handed_matchup',q.stand.eq(q.p_throws).astype('Int64').where(hands),'打者と投手の左右が一致')
put('handedness_matchup',(q.stand+'_'+q.p_throws).where(hands),'打者側_投手側')
put('pitcher_pitch_count_before',first.prior_pitches,'開始投手が試合内で既に投げた非自動判定の球数','rawの試合・投手別の先行観測')
put('pitcher_completed_pa_observed_before',prior_observed(),'同試合で投手が1行以上担当した先行完了打席数。交代打席は両投手に各1','raw投手IDと先行PA完了フラグ')
put('automatic_first_observation_flag',first.description.isin(['automatic_ball','automatic_strike']).astype(int),'先頭行が自動判定。観測種別の管理用',cat='管理')
put('nonzero_start_count_flag',((first.balls!=0)|(first.strikes!=0)).astype(int),'開始ボールまたはストライクが非ゼロ')
feed=json.loads(track(data/'mlb_feed_823244.json').read_text())
g=q.game_pk.eq(str(feed['gamePk']));venue=feed['gameData']['venue']
for c,k in [('venue_id','id'),('venue_name','name')]:put(c,pd.Series(str(venue[k]),index=q.index).where(g),'当該試合の公式球場','保存済み公式full feed gameData.venue')
positions={str(p['id']):p['primaryPosition']['code'] for p in feed['gameData']['players'].values() if 'primaryPosition' in p}
pos=q.pitcher_start.map(positions).where(g)
role=pd.Series(pd.NA,index=q.index,dtype='Int64');role[pos.eq('1')]=0;role[pos.isin(list('23456789')+['10'])]=1
put('position_player_pitching_flag',role,'当該試合の登録主守備位置が投手なら0、捕手〜外野手・DHなら1。他は保留','同試合の公式full feed gameData.players.primaryPosition','管理')
main='inning inning_topbot score_diff bat_score_before fld_score_before outs_before runner_state home_we_before batting_we_before batter_start pitcher_start stand p_throws is_home_batting'.split()
missing=a[main].replace('',np.nan).isna().any(axis=1)|~hands|~outs.isin([0,1,2])
put('missing_required_state_flag',missing.astype(int),'主要14列の欠損またはアウト・左右不正',cat='管理')
put('state_quality_flag',np.where(missing,'review','raw_first_verified'),'必須開始状態の品質',cat='管理')
conditions={'not_regular':a.regular_season_flag.eq(0),'extra':inning>9,'large_margin':a.large_score_diff_flag.eq(1),'extreme_WE':a.we_extreme_flag.eq(1),'position_player':role.eq(1).fillna(False),'missing_required':missing,'A_ineligible':~ok}
excluded=pd.DataFrame(conditions).any(axis=1)
flag=pd.Series(1,index=q.index,dtype='Int64').mask(role.isna()).mask(excluded,0)
put('state_analysis_eligible',flag,'確定除外0、全条件合格1、役割未確認のみなら空欄',cat='管理')
reasons=pd.Series('',index=q.index)
for reason,mask in {**conditions,'position_unknown':role.isna()}.items():reasons.loc[mask]+='|'+reason
put('state_exclusion_reasons',reasons.str.strip('|'),'該当条件・保留理由を全件併記',cat='管理')
# Match both endpoints of every supplemental run and its relation to first observation.
sc=read(qa/'score_discontinuity_review_2026.csv')
pitch=r.set_index(K+['pitch_number'])
for side in ['home','away']:
    for prev in [False,True]:
        keys=pd.MultiIndex.from_arrays([sc.game_pk,sc.prev_at_bat_number if prev else sc.at_bat_number,sc.prev_pitch_number if prev else sc.pitch_number])
        field=('post_' if prev else '')+side+'_score'
        check('score interval '+field,pitch.loc[keys,field].to_numpy()==sc[('prev_' if prev else '')+field])
    start=first.set_index(K).loc[pd.MultiIndex.from_frame(sc[K]),side+'_score'].to_numpy()
    check('score interval versus start '+side,np.where(sc.same_pa,start<=sc[side+'_score'],start==sc[side+'_score']))
manage='game_pk game_date game_type home_team away_team at_bat_number game_pa_index team_pa_index fielding_team_pa_index half_inning_index half_inning_pa_index game_pa_observation_index pa_completed pa_status is_completed analysis_eligible batting_team fielding_team is_home_fielding'.split()+[c for c in q if c.startswith('eligible_') or c in ['multi_batter_pa','multi_pitcher_pa','needs_manual_review','terminal_event_missing','is_truncated','eligibility_exclusion_reasons','official_pbp_checked','missing_start_state']]
aux='home_score_before away_score_before on_1b_before on_2b_before on_3b_before balls_before strikes_before n_thruorder_pitcher_before we_before'.split()
features=list(dict.fromkeys(manage+main+aux+list(meta)))
definitions={'inning':'回','inning_topbot':'表裏','bat_score_before':'攻撃側開始得点','fld_score_before':'守備側開始得点','outs_before':'開始アウト数','home_we_before':'保存済みホームWE','batter_start':'開始打者ID','pitcher_start':'開始投手ID','stand':'打者の左右','p_throws':'投手の左右','is_home_batting':'ホーム攻撃なら1','n_thruorder_pitcher_before':'Statcastが記録した投手の対打順巡目','we_before':'保存済みbat_win_exp（比較用）','balls_before':'開始ボール数','strikes_before':'開始ストライク数'}
catalog=[]
for c in features:
    definition,src,cat=meta.get(c,(definitions.get(c,c),'作業Bの同名列を保持','主要S' if c in main else '補助S' if c in aux else '管理'))
    candidate=cat!='管理' and c not in ['we_before','venue_id','on_1b_before','on_2b_before','on_3b_before']
    null='走者なし' if c.startswith('on_') else '当該試合の公式情報不足' if c.startswith('venue') or c=='position_player_pitching_flag' else '役割判定保留' if c=='state_analysis_eligible' else '未完了打席' if c in ['game_pa_index','team_pa_index','fielding_team_pa_index','half_inning_pa_index'] else '除外理由なし' if c.startswith('eligibility_exclusion') or c=='state_exclusion_reasons' else '未取得または該当なし'
    catalog.append(dict(column_name=c,feature_category=cat,definition=definition,source=src,calculation_method=definition if c in meta else '作業Bの同名列',available_at_reference_time=int(cat!='管理' or c in ['game_pk','game_date','game_type','home_team','away_team','inning_topbot','batting_team','fielding_team','regular_season_flag','regulation_inning_flag','large_score_diff_flag','we_extreme_flag','is_home_fielding','at_bat_number','half_inning_index','game_pa_observation_index']),model_feature_candidate=int(candidate),missing_value_meaning=null,notes='ID・カテゴリは符号化を要する。派生重複に注意' if candidate else 'モデル候補から除外'))
cat=pd.DataFrame(catalog)
save(cat,'current_state_feature_list.csv');save(a,'research_pa_2026_state.csv');save(a[features],'current_state_S_2026.csv')
# Reopen text-preserving exports and independently count pitcher workload by PA blocks.
v=pd.read_csv(out/'research_pa_2026_state.csv',dtype=str,keep_default_na=False)
s=pd.read_csv(out/'current_state_S_2026.csv',dtype=str,keep_default_na=False)
check('preserved B fields',[v[q.columns].equals(q)])
check('dedicated state equals full table',[s.equals(v[features])])
for src,dst in mapping.items():check('export/raw/'+dst,compare(first[src],v[dst]))
blocks=r.assign(actual=(~automatic).astype(int)).groupby(['game_pk','pitcher','at_bat_number']).actual.sum().reset_index()
blocks['verify']=blocks.groupby(['game_pk','pitcher']).actual.cumsum()-blocks.actual
check('previous actual pitches',first.merge(blocks,on=K+['pitcher'],validate='one_to_one').verify.to_numpy()==s.pitcher_pitch_count_before.astype(int))
check('export scores',s.score_diff.astype(int).eq(first.bat_score-first.fld_score))
check('export attack WE',np.isclose(s.batting_we_before.astype(float),np.where(top,1-first.home_win_exp,first.home_win_exp)))
check('export base out',s.base_out_state.eq(first.outs_when_up.astype(str)+'_'+sum((first[f'on_{n}b'].notna().astype(int).astype(str) for n in '123'),start=pd.Series('',index=q.index))))
samples=[]
study=read(base/'research_pa_2026.csv',usecols=K+list(mapping.values()),dtype=str,keep_default_na=False).set_index(K)
switch=q.groupby(['game_pk','fielding_team']).pitcher_end.shift()
masks={'試合開始':q.game_pa_observation_index.eq('1')&a.base_out_state.eq('0_000'),'無死満塁':a.base_out_state.eq('0_111'),'一死得点圏':outs.eq(1)&a.risp_flag.eq(1),'二死無走者':a.base_out_state.eq('2_000'),'同点':diff.eq(0),'リード':diff.gt(0),'ビハインド':diff.lt(0),'大差':diff.abs().ge(6),'WE50%':a.we_near_50_flag.eq(1),'極端WE':a.we_extreme_flag.eq(1),'投手交代直後':switch.notna()&switch.ne(q.pitcher_start),'打席中投手交代':q.multi_pitcher_pa.eq('1'),'打席中打者交代':q.multi_batter_pa.eq('1'),'未完了':~d,'先頭自動判定':a.automatic_first_observation_flag.eq(1),'初球前牽制悪送球・補完得点':q.game_pk.eq('822687')&q.at_bat_number.eq('62'),'打席内補完得点':q.game_pk.eq('822688')&q.at_bat_number.eq('70'),'延長':inning>9}
selections=[(name,mask[mask].index[0]) for name,mask in masks.items()]
selections += [('開幕戦2回表または途中走者移動',i) for i in q.index[g&((inning.eq(2)&top)|q.at_bat_number.isin(['42','73']))]]
for name,i in selections:
    key=tuple(q.loc[i,K]);old=study.loc[key];cols=list(mapping.values())
    assert old[cols].equals(q.loc[i,cols])
    rr=r[(r.game_pk==int(key[0]))&(r.at_bat_number==int(key[1]))]
    path=[''.join(str(int(pd.notna(t))) for t in row) for row in rr[['on_1b','on_2b','on_3b']].itertuples(index=False,name=None)]
    if key[0]=='823244' and key[1] in ['42','73']:assert path[0]=='100' and '010' in path and s.runner_state[i]==path[0]
    samples.append(dict(case=name,**s.loc[i,K+main+['team_pa_index','pitcher_pitch_count_before','automatic_first_observation_flag']].to_dict(),raw_runner_sequence='>'.join(path),research_PA_vs_B='match',raw_first_vs_state='match'))
save(pd.DataFrame(samples),'state_sample_validation_2026.csv')
summary=[]
pops={'全観測':pd.Series(True,index=q.index),'全完了':d,'作業A通常対象':ok,'C確定対象':flag.eq(1).fillna(False),'C判定保留':flag.isna(),'C候補（確定＋保留）':~excluded}
for pop,mask in pops.items():
    for col in ['inning','inning_topbot','score_diff','outs_before','runner_state','base_out_state','score_state','handedness_matchup','we_near_50_flag','pitcher_pitch_count_before','extra_inning_flag','regular_season_flag','we_extreme_flag','large_score_diff_flag','position_player_pitching_flag','missing_required_state_flag','analysis_eligible','state_analysis_eligible']:
        for value,n in a.loc[mask,col].value_counts(dropna=False).items():summary.append(dict(population=pop,variable=col,value=value,count=n))
    for b in range(10):
        n=(mask&we.ge(b/10)&(we.lt((b+1)/10) if b<9 else we.le(1))).sum();summary.append(dict(population=pop,variable='WE decile interval',value=f'{b*10}–{b*10+10}%',count=n))
    for value in sorted(a.base_out_state.unique()):summary.append(dict(population=pop,variable='base_out_state_1to9',value=value,count=(mask&(inning<=9)&a.base_out_state.eq(value)).sum()))
for c in features:
    col=s[c].replace('',pd.NA);numeric=pd.to_numeric(col,errors='coerce')
    isnum=c not in ['runner_state'] and numeric.count()==col.count() and col.count()>0
    series=numeric if isnum else col.dropna()
    summary.append(dict(population='全観測',variable=c,value='profile',dtype='number' if isnum else 'string',count=len(col),missing=int(col.isna().sum()),missing_rate=col.isna().mean(),unique=col.nunique(),minimum=series.min() if len(series) else None,maximum=series.max() if len(series) else None,unknown=int(col.isna().sum()) if c in ['position_player_pitching_flag','venue_id','venue_name','state_analysis_eligible'] else 0,invalid=0 if c in main or c=='base_out_state' else None))
save(pd.DataFrame(summary),'state_summary_2026.csv')
check('all input hashes',[all(digest(p)==h for p,h in hashes.items())]);save(pd.DataFrame(validation),'state_validation_2026.csv')
def table(df):
    return '\n'.join(['| '+' | '.join(df.columns)+' |','|'+'---|'*len(df.columns)]+['| '+' | '.join(str(x).replace('|',' / ') for x in row)+' |' for row in df.itertuples(index=False,name=None)])
(out/'data_dictionary.md').write_text('# 現在状態Sのデータ辞書\n\n基準は最初の投球または自動判定の直前。runner_stateはCSV読込時に文字列型を指定してください。モデル列はfeature_listのmodel_feature_candidate=1から用途に応じて選択します。\n\n'+table(cat[['column_name','feature_category','definition','source','missing_value_meaning','model_feature_candidate']]))
metrics=dict(added=len(meta),rows=len(q),completed=int(d.sum()),normal=int(ok.sum()),regulation=int((inning<=9).sum()),extra=int((inning>9).sum()),large=int(a.large_score_diff_flag.sum()),extreme=int(a.we_extreme_flag.sum()),near50=int(a.we_near_50_flag.sum()),role_known=int(role.notna().sum()),position_positive=int(role.eq(1).sum()),eligible=int(flag.eq(1).sum()),pending=int(flag.isna().sum()),excluded=int(excluded.sum()),candidates=int((~excluded).sum()),missing=int(missing.sum()),we_diff_rows=int((wediff>1e-10).sum()),we_max_diff=float(wediff.max()),venue_known=int(g.sum()),auto_rows=int(automatic.sum()),unmeasured_actual=int((~automatic&r.release_speed.isna()).sum()),samples=len(samples))
(out/'state_build_audit_report.md').write_text('# 作業C　現在状態S\n\n判定B。作業D-1へ進めます。基準は各打席で最初に観測した投球・自動判定の直前。初球前の走者移動はすでに反映されます。\n\n'+table(pd.DataFrame(metrics.items(),columns=['項目','件数または値']))+'\n\n作業Bの9項目と完了部分表が一致。元列・品質・時系列は再読込で全件一致。得点補完41区間の前後をrawスコアと照合し、打席開始得点へ二重加算していません。8走者状態、24アウト走者状態を確認。主要列・派生値・先行実投球の照合詳細はstate_validation、各状態の母集団別件数はstate_summaryに収録。\n\n攻撃WEはホームWEを攻守で変換し、保存値bat_win_expはwe_beforeに保持。WE校正、RE・LIは作業E。投球数は自動判定を除いたStatcast観測数で、公式投球数との一致は未検証。複数投手が担当した完了打席は、各投手の観測対戦数へ1回ずつ加算。公式の個人成績帰属とは別の定義です。\n\n登録主守備位置と球場はローカルの試合別full feedを使った範囲のみ。守備位置不明は保留、ほかに確定除外条件があれば0。判定保留も履歴の打席順を構成します。用途別フラグ、完了・結果、未来参照列をモデルへ渡さず、feature_listの候補列を使います。投手負荷の有無は後で選択できます。\n\n'+table(pd.DataFrame(validation)))
print(metrics,flush=True)
