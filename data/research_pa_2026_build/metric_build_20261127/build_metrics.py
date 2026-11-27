"""Build E from the read-only project inputs. Run with Python, pandas, numpy and Pillow."""
from pathlib import Path
import numpy as np
import pandas as pd
import warnings
import hashlib
def digest(path):
    with path.open('rb') as f:
        h=hashlib.sha256()
        for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
        return h.hexdigest()
warnings.filterwarnings('ignore',category=pd.errors.PerformanceWarning)
O=Path(__file__).resolve().parent
D=Path(__file__).resolve().parents[2]
B=D/'research_pa_2026_build'
protected=[D/'statcast_2026_regular_season_raw.csv',*B.glob('future*/research_pa_2026_shy.csv'),*B.glob('state*/current_state_S*.csv'),*B.glob('history*/past_history_H*.csv'),*B.glob('future*/future_outcome_Y*.csv')]
before_hash={path:digest(path) for path in protected}
K=['game_pk','at_bat_number']
def read(pattern,**kw):
    return pd.read_csv(next(B.glob(pattern)),low_memory=False,**kw)
def save(df,name):
    df.to_csv(O/(name+'.csv'),index=False, float_format='%.12g')
def put(cols,name):
    save(p[K+cols.split()].copy(),name)
def aligned(df):
    assert not df.duplicated(K).any()
    return df.set_index(K).reindex(idx).reset_index(drop=True)
def ci(g,col):
    x=g[[col,'game_pk']].dropna()
    mu=x[col].mean()
    z=(x[col]-mu).groupby(x.game_pk).sum()
    se=np.sqrt((z*z).sum()*len(z)/(len(z)-1))/len(x) if len(z)>1 else np.nan
    return se,mu-1.96*se,mu+1.96*se
def state(outs,base):
    return outs.astype('Int64').astype('string')+'_'+base.astype('string')
p=read('sequence*/research_pa_2026_sequence.csv',dtype={'runner_state_before':'string','quality_runner_state_after':'string'}).sort_values(K).reset_index(drop=True)
idx=pd.MultiIndex.from_frame(p[K])
s=aligned(read('state*/current_state_S*.csv',dtype={'runner_state':'string'}))
for c in ['base_out_state','away_we_before','batting_we_before','fielding_we_before','we_near_50_flag','we_extreme_flag','position_player_pitching_flag','inning_phase','risp_flag','state_analysis_eligible']:
    p[c]=s[c]
y=aligned(read('future*/future_outcome_Y*.csv',usecols=K+['Y_current_half_inning_remaining_runs']))
p['remaining']=y.iloc[:,0]
half=read('history*/half_inning_summary*.csv')
p=p.merge(half[['game_pk','half_inning_index','half_inning_end_reason','three_up_three_down_flag']],on=['game_pk','half_inning_index'],validate='many_to_one')
games=read('future*/game_outcome_2026.csv').sort_values(['game_date','game_pk'])
d=games.game_date.value_counts().sort_index().cumsum()
bounds=[(d-len(games)*t).abs().idxmin() for t in [.7,.85]]
games['dataset_split']=np.select([games.game_date<=bounds[0],games.game_date<=bounds[1]],['train','validation'],'test')
games['fold_id']=-1
mask=games.dataset_split.eq('train')
games.loc[mask,'fold_id']=np.random.default_rng(2026).permutation(mask.sum())%5
games['training_reference_period']=games.game_date.min()+'..'+bounds[0]
games['split_version']='E1_game_date_5fold'
games['observed_pa_count']=games.game_pk.map(p.game_pk.value_counts())
save(games[['game_pk','game_date','dataset_split','fold_id','training_reference_period','split_version','observed_pa_count']],'game_split_2026')
p=p.merge(games[['game_pk','dataset_split','fold_id','winner','game_result_confirmed','walkoff']],on='game_pk',validate='many_to_one')
p['home_win']=p.winner.eq(p.home_team).astype(int)
r=pd.read_csv(D/'statcast_2026_regular_season_raw.csv',usecols=K+'pitch_number home_win_exp bat_win_exp delta_home_win_exp delta_run_exp events'.split()).sort_values(K+['pitch_number'])
assert not r.duplicated(K+['pitch_number']).any()
g=r.groupby(K,sort=False)
first=aligned(g.head(1)); last=aligned(g.tail(1))
assert first.home_win_exp.notna().all() and np.allclose(p.home_we_before,first.home_win_exp) and np.allclose(p.batting_we_before,first.bat_win_exp)
assert np.allclose(p.batting_we_before,np.where(p.is_home_batting,p.home_we_before,1-p.home_we_before))
tol=.000001
nxt=p.groupby('game_pk').home_we_before.shift(-1)
candidate=(last.home_win_exp+last.delta_home_win_exp).round(6)
complete=p.is_completed.eq(1)
terminal=nxt.isna()&complete&p.game_result_confirmed.eq(1)&p.pa_number_gap_after.eq(0)&p.score_discontinuity_after.eq(0)
adj=complete & p.pa_number_gap_after.eq(0)&p.score_discontinuity_after.eq(0)&candidate.sub(nxt).abs().le(tol)&candidate.between(0,1)
p['we_after_confirmed_flag']=adj|terminal
p['we_after_proxy_flag']=~(adj|terminal)&nxt.notna()
p['home_we_after']=candidate.where(adj).mask(terminal,p.home_win)
p['home_we_after_proxy']=nxt.where(p.we_after_proxy_flag)
p['we_after_source']=np.select([adj,terminal,p.we_after_proxy_flag],['raw_last_row_delta_adjacent_match','terminal_game_result','next_observation_proxy'],'unknown')
p['away_we_after']=1-p.home_we_after
p['batting_we_after']=np.where(p.is_home_batting,p.home_we_after,p.away_we_after)
p['fielding_we_after']=1-p.batting_we_after
p['wpa_home']=p.home_we_after-p.home_we_before
p['wpa_away']=-p.wpa_home
p['wpa_batting']=p.batting_we_after-p.batting_we_before
p['wpa_fielding']=-p.wpa_batting
p['start_to_next_home_change']=nxt-p.home_we_before
p['raw_terminal_candidate']=candidate
p['raw_pitch_delta_sum']=aligned(g.delta_home_win_exp.sum().reset_index()).iloc[:,0]
wecols='home_we_before away_we_before batting_we_before fielding_we_before home_we_after away_we_after batting_we_after fielding_we_after home_we_after_proxy we_after_source we_after_confirmed_flag we_after_proxy_flag wpa_home wpa_away wpa_batting wpa_fielding start_to_next_home_change raw_terminal_candidate raw_pitch_delta_sum'
put(wecols,'we_wpa_2026')
six=read('future*/game_end_6th_outcome*.csv')
end6=p[p.half_inning_index.eq(12)].groupby('game_pk').tail(1)
six=six.merge(end6[['game_pk','home_we_after','we_after_source','half_inning_end_reason','at_bat_number','pa_number_gap_after']],on='game_pk',how='left',validate='many_to_one')
exact=six.home_we_after.where(six.half_inning_end_reason.eq('three_outs')&six.pa_number_gap_after.eq(0))
six['we_at_end_of_6th']=np.where(six.is_home_team,exact,1-exact)
six['we_at_end_of_6th_confirmed_flag']=exact.notna()
six['we_at_end_of_6th_source']=six.we_after_source.where(exact.notna(),'unconfirmed')
six['we_first_observation_7th']=six.we_7th_first_observation_proxy
six['we_6th_7th_difference']=six.we_at_end_of_6th-six.we_first_observation_7th
def near(x):
    return x.round(6).between(.45,.55).where(x.notna()).astype('boolean')
six['we_near_50_flag_exact']=near(six.we_at_end_of_6th)
six['we_near_50_flag_proxy']=near(six.we_first_observation_7th)
six['we_exact_proxy_group_disagreement_flag']=six.we_near_50_flag_exact.ne(six.we_near_50_flag_proxy)
save(six,'game_end_6th_we_2026')
# Estimate reference tables independently for each training fold.
p['end_state']=state(p.quality_outs_after,p.quality_runner_state_after)
last_half=~p.duplicated(['game_pk','half_inning_index'],keep='last')
ended=complete & last_half & p.pa_number_gap_after.eq(0)&p.score_discontinuity_after.eq(0)&(p.half_inning_end_reason.isin(['three_outs','walkoff'])|terminal)
p['end_zero']=ended|p.quality_outs_after.eq(3)
p['end_state_source']=np.select([p.end_zero,p.end_state.notna()],['attack_ended','quality_checked_official'],'unknown')
p['runs_in_pa']=p.bat_score_after-p.bat_score_before
# Official cached PA records independently locate the final play of bottom six.
import json
off6={}
third_pitch={}
cachepaths={q.stem:q for pattern in ['pbp_cache/*.json','quality*/pbp_cache/*.json'] for q in B.glob(pattern)}
for gid in six.game_pk.unique():
    file=cachepaths.get(str(gid))
    if file:
        plays=json.loads(file.read_text()).get('allPlays',[])
        bb=[play for play in plays if play['about']['inning']==6 and not play['about']['isTopInning']]
        if bb:
            final=bb[-1]
            pe=final['playEvents']
            third_indexes={rr['details'].get('playIndex') for rr in final['runners'] if rr['movement'].get('outNumber')==3}
            if pe and pe[-1].get('isPitch') and pe[-1]['index'] in third_indexes:
                third_pitch[gid]=pe[-1].get('pitchNumber')
            off6[gid]=(final['about']['atBatIndex']+1,final['count']['outs'],final['result']['homeScore'],final['result']['awayScore'])
for j,c in enumerate(['official_last_pa','official_end_outs','official_end_home_score','official_end_away_score']):
    six[c]=six.game_pk.map({k:v[j] for k,v in off6.items()})
six['official_boundary_checked']=six.official_last_pa.notna()
six['official_boundary_matches']=((six.at_bat_number==six.official_last_pa)&six.official_end_outs.eq(3)&six.official_end_home_score.eq(np.where(six.is_home_team,six.score_at_end_of_6th,six.opponent_score_at_end_of_6th))&six.official_end_away_score.eq(np.where(six.is_home_team,six.opponent_score_at_end_of_6th,six.score_at_end_of_6th))).where(six.official_boundary_checked).astype('boolean')
bad6=six.we_at_end_of_6th_confirmed_flag & six.official_boundary_matches.eq(False).fillna(False)
six.loc[bad6,['we_at_end_of_6th','we_6th_7th_difference','we_near_50_flag_exact','we_exact_proxy_group_disagreement_flag']]=pd.NA
six.loc[bad6,'we_at_end_of_6th_confirmed_flag']=False
six.loc[bad6,'we_at_end_of_6th_source']='official_boundary_conflict'
six['official_third_out_pitch']=six.game_pk.map(third_pitch)
lookup=end6.set_index('game_pk')
raw_end=six.game_pk.map(lookup.raw_terminal_candidate)
team_raw_end=pd.Series(np.where(six.is_home_team,raw_end,1-raw_end),index=six.index)
verified_out=six.we_at_end_of_6th.isna() & six.official_boundary_matches.eq(True).fillna(False) & six.official_third_out_pitch.eq(six.game_pk.map(lookup.last_pitch_number)) & six.game_pk.map(lookup.is_completed).eq(0) & (team_raw_end-six.we_first_observation_7th).abs().le(tol)
six.loc[verified_out,'we_at_end_of_6th']=team_raw_end[verified_out]
six.loc[verified_out,'we_at_end_of_6th_source']='official_third_out_on_raw_pitch_delta_adjacent_match'
six.loc[verified_out,'we_at_end_of_6th_confirmed_flag']=True
six['we_6th_7th_difference']=six.we_at_end_of_6th-six.we_first_observation_7th
six['we_near_50_flag_exact']=near(six.we_at_end_of_6th)
six['we_exact_proxy_group_disagreement_flag']=six.we_near_50_flag_exact.ne(six.we_near_50_flag_proxy)

save(six,'game_end_6th_we_2026')
p['abs_wpa']=p.wpa_batting.abs()
p['diff_group']=p.score_diff_before.clip(-5,5)
p['inning_group']=p.inning.clip(upper=10)
fine=['inning_group','inning_topbot','diff_group','base_out_state']
parent=['inning_phase','diff_group','outs_before']
role='position_player_pitching_flag'
rebase=complete&p.inning.le(9)&p.remaining.notna()
reg=rebase&p.half_inning_end_reason.eq('three_outs')
train=p.dataset_split.eq('train')
matrices=[]; litables=[]; maps={}
for f in [-1,0,1,2,3,4]:
    fit=train & (p.fold_id.ne(f) if f>=0 else True)
    target=p.fold_id.eq(f)
    assert not set(p.loc[fit,'game_pk']) & set(p.loc[target,'game_pk'])
    def re_table(sel,kind):
        rows=[]
        for key,v in p[fit&sel].groupby('base_out_state'):
            a=v.remaining; se,lo,hi=ci(v,'remaining')
            rows.append(dict(base_out_state=key,outs=int(key[0]),runner_state=key[2:],runner_on_1b=int(key[2]),runner_on_2b=int(key[3]),runner_on_3b=int(key[4]),sample_count=len(v),unique_game_count=v.game_pk.nunique(),unique_half_inning_count=len(v[['game_pk','half_inning_index']].drop_duplicates()),total_remaining_runs=a.sum(),mean_remaining_runs=a.mean(),median_remaining_runs=a.median(),standard_deviation=a.std(),standard_error=se,confidence_interval_lower=lo,confidence_interval_upper=hi,probability_of_zero_runs=a.eq(0).mean(),probability_of_one_or_more_runs=a.ge(1).mean(),probability_of_two_or_more_runs=a.ge(2).mean(),estimation_method=kind,excluded_fold=f,reference_period=games.training_reference_period.iloc[0],dataset_split='train',re_version='E1'))
        return pd.DataFrame(rows)
    t=re_table(reg,'regulation_three_outs');matrices.append(t); m=t.set_index('base_out_state');maps[f]=m.mean_remaining_runs
    if f==-1:
        for sel,kind in [(rebase,'actual_end'),(reg&p.state_analysis_eligible.eq(1)&p[role].eq(0),'eligible_known_pitcher'),(reg&p[role].isna(),'pitcher_role_unknown'),(complete&p.inning.gt(9),'extra_innings')]:
            matrices.append(re_table(sel,kind))
    q=p.loc[target]
    p.loc[target,'re_before']=q.base_out_state.map(m.mean_remaining_runs)
    p.loc[target,'re_state_sample_count']=q.base_out_state.map(m.sample_count)
    p.loc[target,'re_after']=q.end_state.map(m.mean_remaining_runs).mask(q.end_zero,0).where(q.is_completed.eq(1))
    ref=p[fit&complete&p.abs_wpa.notna()]
    avg=ref.abs_wpa.mean()
    parents=ref.groupby(parent).abs_wpa.mean()
    ft=ref.groupby(fine).agg(raw_mean=('abs_wpa','mean'),n=('abs_wpa','size'),n_games=('game_pk','nunique')).reset_index()
    ft['excluded_fold']=f;ft['reference_mean']=avg
    ft['li_empirical']=ft.raw_mean/avg
    uq=ref[fine+['inning_phase','outs_before']].drop_duplicates(fine)
    ft=ft.merge(uq,on=fine)
    ft['parent_mean']=pd.MultiIndex.from_frame(ft[parent]).map(parents)
    ft['li_smoothed']=(ft.raw_mean*ft.n+30*ft.parent_mean)/(ft.n+30)/avg
    litables.append(ft)
    m=ft.set_index(fine); ix=pd.MultiIndex.from_frame(q[fine])
    n=ix.map(m.n).fillna(0).to_numpy(); local=ix.map(m.raw_mean).fillna(0).to_numpy()
    pool=pd.MultiIndex.from_frame(q[parent]).map(parents).fillna(avg).to_numpy()
    pred=(n*local+30*pool)/(n+30)
    for col,val in dict(li_state_sample_count=n,li_state_unique_game_count=ix.map(m.n_games).fillna(0),li_expected_abs_wpa=pred,li_reference_mean_abs_wpa=avg,li_before=pred/avg,li_empirical_before=ix.map(m.li_empirical)).items():
        p.loc[target,col]=np.asarray(val)
save(pd.concat(matrices),'re24_state_matrix_2026')
save(pd.concat(litables),'li_state_estimation_2026')
p['re24']=p.runs_in_pa+p.re_after-p.re_before
p['li_low_sample_flag']=p.li_state_sample_count.lt(30)
p['li_extrapolation_flag']=p.li_state_sample_count.eq(0)
p['li_quality_flag']=np.select([p.li_extrapolation_flag,p.li_low_sample_flag],['parent_only','low_n'],'estimated')
p['li_category']=pd.cut(p.li_before,[-np.inf,.85,2,np.inf],labels=['low','medium','high'],right=False)
p['li_high_flag']=p.li_before.ge(2)
p['li_low_flag']=p.li_before.lt(.85)
p['li_estimation_method']='state_parent_shrinkage_n30'
p['li_estimation_version']='E1'
p['li_smoothed_flag']=True
p['li_training_fold']=p.fold_id
p['metric_quality_flag']=p.li_quality_flag
p['training_method']=np.where(train,'game_oof','full_train')
p['metric_version']='E1'
licols='li_estimation_method li_estimation_version li_smoothed_flag li_training_fold li_before li_empirical_before li_expected_abs_wpa li_reference_mean_abs_wpa li_state_sample_count li_state_unique_game_count li_low_sample_flag li_extrapolation_flag li_quality_flag li_category li_high_flag li_low_flag dataset_split fold_id training_method metric_version'
put(licols,'li_pa_2026')
put('base_out_state end_state end_state_source end_zero re_before re_after runs_in_pa re24 re_state_sample_count fold_id dataset_split','re_re24_pa_2026')
scols='home_we_before away_we_before batting_we_before fielding_we_before re_before li_before we_near_50_flag we_extreme_flag li_category li_high_flag li_low_flag re_state_sample_count li_state_sample_count li_low_sample_flag li_extrapolation_flag metric_quality_flag fold_id dataset_split training_method metric_version'
put(scols,'current_state_metrics_2026')
print('model tables done',flush=True)
# Validation uses a single batting-team view of each PA.
v=p[p.dataset_split.eq('validation')].copy()
v['prob']=v.batting_we_before
v['win']=v.batting_team.eq(v.winner).astype(int)
evrows=[];cal=[]
def we_eval(x,label,weights=None):
    x=x.dropna(subset=['prob','win']).copy()
    if x.empty:return
    x['w']=1. if weights is None else 1/x.groupby('game_pk').game_pk.transform('size')
    prob=x.prob.to_numpy(); yy=x.win.to_numpy(); w=x.w.to_numpy()
    avg=lambda val:np.average(val,weights=w)
    eps=1e-12; z=np.clip(prob,eps,1-eps)
    bins=np.minimum(np.floor(prob*10+1e-10),9)
    err=0
    for b,q in x.groupby(bins):
        a=np.average(q.prob,weights=q.w); obs=np.average(q.win,weights=q.w)
        err+=abs(a-obs)*q.w.sum()/w.sum()
        cl=(q.w*(q.win-obs)).groupby(q.game_pk).sum()
        se=np.sqrt((cl**2).sum()*len(cl)/(len(cl)-1))/q.w.sum() if len(cl)>1 else np.nan
        cal.append(dict(unit=label,bin=int(b),predicted=a,observed=obs,difference=obs-a,n=len(q),games=q.game_pk.nunique(),ci_low=max(0,obs-1.96*se) if np.isfinite(se) else np.nan,ci_high=min(1,obs+1.96*se) if np.isfinite(se) else np.nan))
    u=x.assign(pos=x.w*x.win,neg=x.w*(1-x.win)).groupby('prob')[['pos','neg']].sum()
    denom=u.pos.sum()*u.neg.sum()
    auc=(u.pos*(u.neg.cumsum()-.5*u.neg)).sum()/denom if denom else np.nan
    evrows.append(dict(unit=label,n=len(x),games=x.game_pk.nunique(),predicted=avg(prob),observed=avg(yy),bias=avg(prob-yy),brier=avg((prob-yy)**2),log_loss=-avg(yy*np.log(z)+(1-yy)*np.log1p(-z)),auc=auc,ece=err))
we_eval(v,'PA');we_eval(v,'equal_game',True);we_eval(v[near(v.prob)],'WE45_55')
we_eval(v.drop_duplicates('game_pk'),'game_start')
we_eval(v.drop_duplicates(['game_pk','half_inning_index']),'half_start')
for col in ['inning','inning_phase','inning_topbot','diff_group']:
    for name,q in v.groupby(col):we_eval(q,col+'='+str(name))
for label,mask in [('lead',v.score_diff_before.gt(0)),('tied',v.score_diff_before.eq(0)),('behind',v.score_diff_before.lt(0))]:we_eval(v[mask],label)
q=six[six.game_pk.isin(v.game_pk)&six.is_home_team.eq(1)]
we_eval(q.rename(columns={'we_at_end_of_6th':'prob','Y_win_from_end_of_6th':'win'}),'end_6_home_confirmed')
save(pd.DataFrame(cal),'we_calibration_2026');save(pd.DataFrame(evrows),'we_evaluation_2026')
rv=[]
for label,sel in [('standard',reg),('actual_end',rebase),('extra',p.inning.gt(9)&complete),('known_role',reg&p[role].eq(0)),('unknown_role',reg&p[role].isna())]:
    for key,q in p[sel&p.dataset_split.eq('validation')].groupby('base_out_state'):
        se,lo,hi=ci(q,'remaining');rv.append(dict(population=label,base_out_state=key,n=len(q),prediction=q.re_before.mean(),observed=q.remaining.mean(),bias=(q.re_before-q.remaining).mean(),mae=(q.re_before-q.remaining).abs().mean(),rmse=np.sqrt(((q.re_before-q.remaining)**2).mean()),ci_low=lo,ci_high=hi))
save(pd.DataFrame(rv),'re_validation_2026')
lv=[]; diff=v.score_diff_before; inn=v.inning
for label,mask in [('all',v.li_before.notna()),('1T_tied_empty',(v.half_inning_index==1)&diff.eq(0)&v.runner_state_before.eq('000')),('early_large',(inn<=3)&(diff.abs()>=6)),('mid_one',inn.between(4,6)&diff.abs().eq(1)),('late_tied',(inn>=7)&diff.eq(0)),('late_one_risp',(inn>=7)&diff.abs().eq(1)&v.risp_flag.eq(1)),('9B_tied_loaded',v.half_inning_index.eq(18)&diff.eq(0)&v.runner_state_before.eq('111')),('9B_behind1_loaded',v.half_inning_index.eq(18)&diff.eq(-1)&v.runner_state_before.eq('111')),('9T_large',v.half_inning_index.eq(17)&diff.abs().ge(6))]+[(str(c),v.li_category.eq(c)) for c in ['low','medium','high']]:
    q=v[mask&v.abs_wpa.notna()]; delta=q.li_expected_abs_wpa-q.abs_wpa
    se,lo,hi=ci(q,'abs_wpa');lv.append(dict(group=label,n=len(q),games=q.game_pk.nunique(),mean_li=q.li_before.mean(),predicted=q.li_expected_abs_wpa.mean(),observed=q.abs_wpa.mean(),mae=delta.abs().mean(),rmse=np.sqrt((delta**2).mean()),bias=delta.mean(),ci_low=lo,ci_high=hi))
save(pd.DataFrame(lv),'li_validation_2026')
# Event anchors and explicitly delimited observation intervals are different units.
e=read('future*/event_future_outcome*.csv',usecols=K+'event_id event_type anchor_kind event_runner_state event_outs event_team_score event_order'.split(),dtype={'event_runner_state':'string'})
e=e.merge(p[K+['fold_id','wpa_batting','re24','re_before','re_after','batting_we_before','batting_we_after']],on=K,how='left',validate='many_to_one')
ispa=e.anchor_kind.eq('pa')
for col in ['wpa_batting','re24','re_before','re_after','batting_we_before','batting_we_after']:e[col]=e[col].where(ispa)
e['unit']=np.where(ispa,'whole_PA','event_anchor')
e['event_post_re']=np.nan
for f,m in maps.items():
    mask=e.fold_id.eq(f)
    e.loc[mask,'event_post_re']=state(e.loc[mask,'event_outs'],e.loc[mask,'event_runner_state']).map(m).mask(e.loc[mask,'event_outs'].eq(3),0)
a=read('pa_events_2026.csv',dtype={'runner_state_before':'string','runner_state_after':'string'})
a=a[a.event_scope.isin(['verified_cause_observed_interval','between_observations']) & a.from_pitch_number.notna()].copy()
a=a.merge(games[['game_pk','fold_id']],on='game_pk',validate='many_to_one')
a['unit']='observed_pitch_interval';a['anchor_kind']='interval'
a['interval_end_pitch']=a.interval_to_pitch_number.fillna(a.pitch_number)
pitchwe=r.set_index(K+['pitch_number']).bat_win_exp
for kind,pn in [('before','from_pitch_number'),('after','interval_end_pitch')]:
    ix=pd.MultiIndex.from_arrays([a.game_pk,a.at_bat_number,a[pn]])
    a['batting_we_'+kind]=ix.map(pitchwe)
    for f,m in maps.items():
        mask=a.fold_id.eq(f)
        a.loc[mask,'re_'+kind]=state(a.loc[mask,'outs_'+kind],a.loc[mask,'runner_state_'+kind]).map(m).mask(a.loc[mask,'outs_'+kind].eq(3),0)
a['interval_we_change']=a.batting_we_after-a.batting_we_before
a['interval_runs']=np.where(a.inning_topbot.eq('Top'),a.away_score_after-a.away_score_before,a.home_score_after-a.home_score_before)
a['interval_re24']=a.interval_runs+a.re_after-a.re_before
a['event_re24_verified_cause']=a.interval_re24.where(a.event_scope.eq('verified_cause_observed_interval') & a.event_type.isin(['stolen_base','wild_pitch','passed_ball','caught_stealing','pickoff']))
events=pd.concat([e,a],ignore_index=True)
event_keys=K+'event_id event_type anchor_kind unit'.split()
save(events[event_keys+'batting_we_before batting_we_after wpa_batting interval_we_change from_pitch_number interval_end_pitch'.split()],'event_we_wpa_2026')
save(events[event_keys+'re_before re_after re24 event_post_re interval_re24 event_re24_verified_cause interval_runs outs_before runner_state_before outs_after runner_state_after'.split()],'re24_event_2026')
# Strict past references include ineligible completed PA in the original order.
refs=aligned(read('history*/past_history_H*.csv',usecols=K+['prior_pa_'+str(i) for i in range(1,6)]))
h={}; hid=p.half_inning_index.to_numpy()
def gather(arr,ii):
    return np.where(ii>=0,arr[np.maximum(ii,0)],np.nan)
ii=np.stack([idx.get_indexer(pd.MultiIndex.from_arrays([p.game_pk,refs[c]])) for c in refs],axis=1)
assert np.all((ii<np.arange(len(p))[:,None])|(ii==-1))
assert p.is_completed.to_numpy()[ii[ii>=0]].all()
metrics={'wpa':p.wpa_batting,'re24':p.re24,'li':p.li_before}
ev=p.events
reach=ev.isin(['single','double','triple','home_run','walk','hit_by_pitch'])
hit=ev.isin(['single','double','triple','home_run'])
success={'hit':hit,'reach':reach,'home_run':ev.eq('home_run'),'strikeout':ev.isin(['strikeout','strikeout_double_play']),'error':ev.eq('field_error')}
for m in ['wpa','re24']:
    for label,sign in [('positive',1),('negative',-1)]:
        val=metrics[m];success[label+'_'+m]=(val*sign).gt(0).where(val.notna())
for label,val in success.items():
    metrics['high_li_'+label]=(val.astype(float)*p.li_high_flag).mask(~p.li_high_flag,0)
metrics['low_sample']=p.li_low_sample_flag
metrics['high_li']=p.li_high_flag
for n in [1,3,5]:
    ids=ii[:,:n]; suffix=f'_last_{n}pa'
    h['available_pa_count'+suffix]=(ids>=0).sum(axis=1)
    h['required_pa_count'+suffix]=np.full(len(p),n)
    h['complete_window'+suffix]=(ids>=0).all(axis=1)
    for key,vals in metrics.items():
        x=gather(vals.to_numpy(dtype=float),ids)
        full=np.isfinite(x).all(axis=1); count=np.isfinite(x).sum(axis=1)
        sums=np.nansum(x,axis=1); agg=np.where(full,sums,np.nan)
        if key in ['wpa','re24','li']:
            h[key+'_known_count'+suffix]=count
            h[key+suffix]=agg/(n if key=='li' else 1)
            h[key+'_same_half'+suffix]=np.where((gather(hid,ids)==hid[:,None]).all(axis=1),h[key+suffix],np.nan)
            if key=='li':
                h['mean_li'+suffix]=agg/n
                h['max_li'+suffix]=np.max(x,axis=1)
            else:
                h[key+'_partial_sum'+suffix]=np.where(count>0,sums,np.nan)
                for label,sign in [('positive',1),('negative',-1)]:
                    z=x*sign
                    h[label+'_'+key+'_sum'+suffix]=np.where(full,np.maximum(z,0).sum(axis=1)*sign,np.nan)
                    h[label+'_'+key+'_count'+suffix]=np.where(full,(z>0).sum(axis=1),np.nan)
                    h['max_'+label+'_'+key+suffix]=np.where(full,np.maximum(z,0).max(axis=1)*sign,np.nan)
        else:h[key+'_count'+suffix]=agg
# Previous complete offensive / defensive half. Defense uses the current batting club's perspective for WPA.
mframe=pd.DataFrame({k:v.astype(float) for k,v in metrics.items()}).assign(game_pk=p.game_pk,half_inning_index=p.half_inning_index)
hg=mframe[complete].groupby(['game_pk','half_inning_index'])
hs=hg.sum().where(hg.count().eq(hg.size(),axis='index'))
hs['li_mean']=hg.li.mean();hs['li_max']=hg.li.max()
for j,prefix in [(1,'prev_def_half_'),(2,'prev_off_half_')]:
    hx=pd.MultiIndex.from_arrays([p.game_pk,p.half_inning_index-j])
    for key in hs.columns:
        if key=='li':continue
        h[prefix+key]=np.asarray(hx.map(hs[key]))*(-1 if j==1 and key=='wpa' else 1)
# Prior defensive completed PA windows, tracked separately from the current club's offense.
def_hist=np.full((len(p),5),-1)
defgroups=p[complete].groupby(["game_pk","fielding_team"]).groups
for (_,club),rows in p.groupby(['game_pk','batting_team']).indices.items():
    game=p.game_pk.iat[rows[0]]
    # Complementary half-innings in this game.
    dr=np.asarray(defgroups.get((game,club),[]),dtype=int)
    if len(dr):
        positions=np.searchsorted(dr,rows)[:,None]-np.arange(1,6)
        def_hist[rows]=np.where(positions>=0,dr[positions.clip(min=0)],-1)
for n in [1,3,5]:
    h[f'defense_wpa_last_{n}pa']=-gather(p.wpa_batting.to_numpy(),def_hist[:,:n]).sum(axis=1)
for n in [1,3,5]:
    ids=ii[:,:n]; eligible=(ids>=0).all(axis=1)
    # Start-to-start interval spans all intervening plays including defense.
    old_home=gather(p.home_we_before.to_numpy(),ids)[:,-1]
    h[f'interval_we_change_from_prior_{n}pa_start']=(p.home_we_before-old_home)*np.where(p.is_home_batting,1,-1)
    h[f'proxy_used_count_last_{n}pa']=np.where(eligible,0,np.nan)
    h[f'unknown_wpa_count_last_{n}pa']=np.where(eligible,n-h[f'wpa_known_count_last_{n}pa'],np.nan)
    same=(gather(hid,ids)==hid[:,None]).all(axis=1)
    for key in [*['high_li_'+c for c in success],'high_li']:
        col=key+f'_count_last_{n}pa'
        h[key+f'_count_same_half_last_{n}pa']=np.where(same,h[col],np.nan)
H=pd.concat([p[K],pd.DataFrame(h)],axis=1)
save(H,'history_metrics_2026')
p['we_quality_status']='confirmed'
p['wpa_quality_status']=np.select([p.wpa_home.notna(),~complete],['confirmed','not_applicable'],'unknown')
p['re_quality_status']='estimated'
p['re24_quality_status']=np.select([p.re24.notna(),~complete],['estimated','not_applicable'],'unknown')
p['li_quality_status']=np.where(p.li_low_sample_flag,'low_sample','estimated')
p['metric_available_flag']=p[['re_before','li_before','home_we_before']].notna().all(axis=1)
p['metric_main_analysis_eligible']=(p.metric_available_flag&p.state_analysis_eligible.eq(1)).astype('boolean').mask(p.state_analysis_eligible.isna())
put('game_date dataset_split fold_id metric_available_flag metric_main_analysis_eligible we_quality_status wpa_quality_status re_quality_status re24_quality_status li_quality_status','research_pa_2026_shy_metrics')
# Independent accounting at game / half level and source coverage.
acct=p.groupby('game_pk').agg(start=('home_we_before','first'),end=('home_win','first'),wpa_sum=('wpa_home','sum'),unknown=('wpa_home',lambda x:x.isna().sum()))
acct['unattributed_change']=acct.end-acct.start-acct.wpa_sum
save(acct.reset_index(),'wpa_game_reconciliation')
hk=['game_pk','half_inning_index']
rh=p.groupby(hk).agg(start=('re_before','first'),end=('re_after',lambda x:x.iloc[-1]),sum_re24=('re24',lambda x:x.sum(min_count=len(x))),known=('re24','count'),pa=('at_bat_number','size')).reset_index().merge(half[hk+['runs_scored']],on=hk)
rh['residual']=rh.runs_scored+rh.end-rh.start-rh.sum_re24
save(rh,'re24_half_reconciliation')
one=p[p.pitches_in_pa.eq(1)&p.re24.notna()&p.delta_run_exp_sum.notna()&p.within_pa_state_changes.eq(0)&p.score_discontinuity_before.eq(0)].copy()
recompare=[]
for label,q in [('all',one),*one.groupby('events')]:
    z=q.re24-q.delta_run_exp_sum
    recompare.append(dict(event=label,n=len(q),bias=z.mean(),mae=z.abs().mean(),correlation=q.re24.corr(q.delta_run_exp_sum) if q.re24.nunique()>1 and q.delta_run_exp_sum.nunique()>1 else np.nan,sign_match=(np.sign(q.re24)==np.sign(q.delta_run_exp_sum)).mean()))
save(pd.DataFrame(recompare),'re24_statcast_comparison')
hyp=read('future*/hypothesis_SHY_mapping*.csv')
hyp['previous_readiness']=hyp.readiness_status
hyp['related_metrics']=np.select([hyp.hypothesis_id.le(8),hyp.hypothesis_id.le(11),hyp.hypothesis_id.eq(12),hyp.hypothesis_id.le(19),hyp.hypothesis_id.le(25),hyp.hypothesis_id.le(29),hyp.hypothesis_id.le(35)],['WE RE LI','RE RE24','end_6_WE','WE WPA','RE WPA LI','WE LI','WE RE LI'],'RE RE24')
h12=hyp.hypothesis_id.eq(12)
home6=six[six.is_home_team.eq(1)]
unknown6=home6[home6.we_at_end_of_6th.isna()]
hyp.loc[h12,'reference_time']='6回裏終了、7回表初観測より前'
hyp.loc[h12,['H_available_count','H_and_Y_available_count','eligibility_pending_count']]=int(six.we_at_end_of_6th.notna().sum())
hyp.loc[h12,'comparison_field']='we_near_50_flag_exact'
hyp.loc[h12,'comparison_counts']=str(six.we_near_50_flag_exact.value_counts(dropna=False).to_dict())
hyp.loc[h12,'readiness_status']='partial' if len(unknown6) else 'ready'
hyp.loc[h12,'S_H_Y_available_count']=int(six.we_at_end_of_6th.notna().sum())
hyp.loc[h12,'notes']='6回終了対象はチーム行。exactフラグで抽出した対象のみ。従来のH/Y件数はD-2の定義。'
hyp.loc[h12,'additional_data_required']=f'6回裏終了のWE未確定 {len(unknown6)} 試合'
save(hyp,'hypothesis_metric_mapping_2026')
sup=read('future*/outcome_supplement_required.csv')
sup.loc[sup.needed_information.eq('verified_end_6_WE'),['games','affected_records','potential_upper_bound','available_now']]=[len(unknown6),len(unknown6),len(unknown6),str(len(home6)-len(unknown6))]
for title,mask,hyps in [('完了PAの終了状態',complete&p.re24.isna(),'9–11,20–25,36'),('完了PAの終了WE',complete&p.wpa_batting.isna(),'12–29')]:
    count=int(mask.sum())
    sup.loc[len(sup)]=[title,hyps,'high',p.loc[mask,'game_pk'].nunique(),count,count,str(int(complete.sum()-count)),'MLB play-by-play / matching WE','全試合再取得不要。未確認キーを優先']
save(sup,'metric_supplement_required')
missing=e.event_outs.isna()|e.event_runner_state.isna()|e.event_team_score.isna()
temp=e[missing].copy()
temp['kind']=np.where(temp.anchor_kind.eq('pa')&pd.MultiIndex.from_frame(temp[K]).isin(pd.MultiIndex.from_frame(p.loc[last_half,K])),'half_end_PA',temp.anchor_kind)
save(temp.groupby('kind').agg(anchors=('event_id','size'),games=('game_pk','nunique')).assign(unique_pa=temp.drop_duplicates(['kind']+K).groupby('kind').size()).reset_index(),'event_missing_by_kind')
samples=[]
def sample(q,label,n=1):
    q=q.head(n).copy();q['case']=label;samples.append(q)
sample(p[p.game_pk.eq(823244)&p.half_inning_index.eq(3)],'opener_2T',9)
for k,mask in {'three_up_down':p.three_up_three_down_flag.eq(1),'0out_loaded':p.base_out_state.eq('0_111'),'risp':p.risp_flag.eq(1),'DP':ev.eq('grounded_into_double_play'),'sac_bunt':ev.eq('sac_bunt'),'productive_out':ev.eq('field_out')&p.runner_state_before.eq('100')&p.quality_runner_state_after.eq('010'),'SF':ev.eq('sac_fly'),'error':ev.eq('field_error'),'HR':ev.eq('home_run'),'tied':p.score_diff_before.lt(0)&p.score_diff_after.eq(0),'took_lead':p.score_diff_before.lt(0)&p.score_diff_after.gt(0),'pitcher_change':p.pitcher_start.ne(p.groupby(['game_pk','fielding_team']).pitcher_end.shift())&p.groupby(['game_pk','fielding_team']).cumcount().gt(0),'mid_pitcher':p.multi_pitcher_pa.eq(1),'mid_batter':p.multi_batter_pa.eq(1),'incomplete':~complete,'automatic':p.automatic_rows_in_pa.gt(0),'score_gap':p.score_discontinuity_after.eq(1),'pa_gap':p.pa_number_gap_after.eq(1),'extra':p.inning.gt(9),'walkoff':terminal&p.walkoff.eq(1),'large':p.score_diff_before.abs().ge(6),'close_late':p.inning.ge(7)&p.score_diff_before.abs().le(1)}.items():sample(p[mask&p.game_pk.ne(823244)],k)
sample(p[pd.MultiIndex.from_frame(p[K]).isin(pd.MultiIndex.from_frame(home6.loc[home6.we_near_50_flag_exact.fillna(False),K]))],'six_near_50')
cols=K+'case events inning inning_topbot outs_before runner_state_before quality_outs_after quality_runner_state_after bat_score_before bat_score_after batting_we_before batting_we_after wpa_batting re_before re_after re24 li_before runs_in_pa we_after_source end_state_source li_quality_flag fold_id'.split()
pa_samples=pd.concat(samples)[cols]
event_samples=pd.concat([a[a.game_pk.eq(823244)&a.at_bat_number.isin([42,73])],a[a.game_pk.ne(823244)].groupby('event_type').head(1)]).copy()
event_samples['case']=event_samples.event_type
save(pd.concat([pa_samples,event_samples[K+'case event_type from_pitch_number interval_end_pitch runner_state_before runner_state_after outs_before outs_after batting_we_before batting_we_after interval_we_change re_before re_after interval_re24 event_re24_verified_cause confidence'.split()]],ignore_index=True),'metric_sample_validation_2026')
feature=[]
def features(frame,role1,source,cols):
    for c in cols:
        if c in K:continue
        formula=c
        if c.startswith('li_'):formula='E(|WPA| | state) / train mean |WPA|; n/(n+30) local weight or named diagnostic'
        if role1=='H':formula='Completed PA in named prior window, strict known values except partial_sum; high LI >= 2'
        if c.startswith('wpa_'):formula='same-team WE_after minus WE_before'
        if c=='re24':formula='runs_in_pa + re_after - re_before'
        if c in ['re_before','re_after']:formula='Train mean remaining runs by base-out state; end of attack = 0'
        feature.append(dict(column_name=c,metric_category=role1,definition=c.replace('_',' '),formula=formula,source=source,reference_time={'S':'first observation before','H':'before current PA','play':'after PA','quality':'administrative'}[role1],estimation_method='Statcast observation or E1 game-level cross-fit as applicable',estimation_version='E1',dataset_split='OOF train / frozen validation and test',feature_role=role1,available_count=frame[c].count(),missing_count=frame[c].isna().sum(),quality_status='see per-row quality flags',notes='see data_dictionary.md'))
admin='metric_quality_flag fold_id dataset_split training_method metric_version li_extrapolation_flag li_low_sample_flag re_state_sample_count li_state_sample_count'.split()
features(p,'S','current_state_metrics_2026.csv',[c for c in scols.split() if c not in admin])
features(p,'quality','current_state_metrics_2026.csv',admin)
features(H,'H','history_metrics_2026.csv',list(h))
features(p,'play','we_wpa_2026.csv / re_re24_pa_2026.csv',[c for c in wecols.split() if c not in scols.split()]+['re_after','re24','runs_in_pa','end_state_source'])
features(p,'quality','research_pa_2026_shy_metrics.csv',['metric_main_analysis_eligible','wpa_quality_status','re24_quality_status','li_quality_status'])
save(pd.DataFrame(feature),'metric_feature_list')
# Standalone vector plots with units and hover labels; all performance plots use validation only.
from html import escape
fig=O/'figures';fig.mkdir(exist_ok=True)
def txt(x,y,t,size=13,color='#27374a'):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-family="Helvetica, sans-serif">{escape(str(t))}</text>'
def line(x,y,u,v,color='#a7b1ba',wide=1):
    return f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{wide}"/>'
def rect(x,y,w,h,c):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
def svg(name,w,h,items):
    (fig/(name+'.svg')).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'+rect(0,0,w,h,'white')+''.join(items)+'</svg>')
def scatter(name,title,x,y,cap,xlabel,ylabel):
    X=lambda t:80+450*t/cap
    Y=lambda t:320-250*t/cap
    items=[txt(25,30,title,19),txt(20,62,ylabel),txt(220,380,xlabel),line(80,70,80,320),line(80,320,530,320),line(80,320,530,70,'#999')]
    for i in np.linspace(0,cap,6):
        items.extend([txt(X(i)-8,342,f'{i:.1f}'),txt(42,Y(i)+5,f'{i:.1f}')])
    for u,vv in zip(x,y):
        items.append(f'<circle cx="{X(u)}" cy="{Y(vv)}" r="4" fill="#08776d"><title>{u:.3f}, {vv:.3f}</title></circle>')
    svg(name,575,400,items)
ca=pd.DataFrame(cal).query("unit=='PA'")
scatter('we_calibration','Batting WE calibration | validation',ca.predicted,ca.observed,1,'Mean predicted WE','Observed wins / PA')
rr=pd.DataFrame(rv).query("population=='standard'")
scatter('re_validation','Remaining runs by base-out state | validation',rr.prediction,rr.observed,3,'Estimated remaining runs','Observed mean runs')
def bars(name,title,labels,values,axis):
    mx=max(values); it=[txt(20,30,title,18),txt(20,58,axis)]
    for i,(label,value) in enumerate(zip(labels,values)):
        y0=78+25*i; it.extend([txt(20,y0+13,label),rect(125,y0,340*value/mx,15,'#176c7b'),txt(133+340*value/mx,y0+13,f'{value:.4g}')])
    svg(name,570,90+25*len(labels),it)
bins=[0,.25,.5,.85,1,1.5,2,3,4,6,np.inf]
dist=pd.cut(p.li_before,bins,right=False).value_counts(sort=False)
bars('li_distribution','Empirical LI | all PA starts',list(map(str,dist.index)),dist.to_numpy(),'PA count')
lvf=pd.DataFrame(lv).tail(3)
bars('li_validation','Realized absolute WPA by estimated LI | validation',lvf.group,lvf.observed,'Mean absolute change in win probability')
mainmat=matrices[0].sort_values('base_out_state')
items=[txt(20,30,'Expected runs through three outs | train',20),txt(20,55,'Cell shows expected runs and number of PA starts')]
for j in range(3):items.append(txt(144+145*j,90,f'{j} outs'))
for i,base in enumerate(sorted(mainmat.runner_state.unique())):
    items.append(txt(30,130+44*i,base))
    for j in range(3):
        row=mainmat[mainmat.base_out_state.eq(f'{j}_{base}')].iloc[0]
        shade=int(252-row.mean_remaining_runs/mainmat.mean_remaining_runs.max()*104)
        items.extend([rect(120+145*j,104+44*i,140,40,f'rgb({shade},225,216)'),txt(130+145*j,129+44*i,f'{row.mean_remaining_runs:.3f}  (n={row.sample_count})')])
svg('re_matrix',570,480,items)
def timeline(game):
    q=p[p.game_pk.eq(game)].reset_index(drop=True)
    title=f'{q.away_team.iat[0]} at {q.home_team.iat[0]} | {q.game_date.iat[0]} | {game}'
    items=[txt(20,29,title,20),txt(20,55,'Blue = home or batting metric as labeled; gold = away. Dots above LI 2 are red. Blank = unavailable.')]
    panels=[('Pre-PA score',['home_score_before','away_score_before']),('Win probability',['home_we_before','away_we_before']),('Home WPA',['wpa_home']),('Batting RE (runs)',['re_before']),('Batting RE24 (runs)',['re24']),('Empirical LI',['li_before'])]
    X=lambda j:150+j*840/(len(q)-1)
    for k,(name,columns) in enumerate(panels):
        y0=100+125*k; vals=q[columns].to_numpy();lo=min(0,np.nanmin(vals));hi=max(.01,np.nanmax(vals))
        Y=lambda z:y0+75-(z-lo)*75/(hi-lo)
        items += [txt(10,y0+25,name),txt(100,y0+2,f'{hi:.2g}'),txt(100,y0+76,f'{lo:.2g}'),line(145,Y(0),995,Y(0),'#c2c9cb')]
        if k==5:items.append(line(145,Y(1),995,Y(1),'#887c5b'))
        for j in np.flatnonzero(q.half_inning_index.ne(q.half_inning_index.shift())):
            items.append(line(X(j),y0-3,X(j),y0+76,'#e1e6ea'))
            if k==0 and q.inning_topbot.iat[j]=='Top':items.append(txt(X(j),y0-12,'T'+str(q.inning.iat[j]),11))
        for c,color in zip(columns,['#136e8a','#bc7412']):
            for j,val in enumerate(q[c]):
                if not np.isfinite(val):continue
                lab=f'PA {q.at_bat_number.iat[j]} | {q.events.iat[j]} | {val:.3f} | {q.runs_in_pa.iat[j]} runs'
                if k in [2,4]:
                    items.append(line(X(j),Y(0),X(j),Y(val),'#165d79' if val>=0 else '#a64840',3))
                if j and k in [0,1,3,5] and (k!=3 or q.half_inning_index.iat[j]==q.half_inning_index.iat[j-1]):
                    old=q[c].iat[j-1]
                    if np.isfinite(old):items.append(line(X(j-1),Y(old),X(j),Y(val),color))
                items.append(f'<circle cx="{X(j)}" cy="{Y(val)}" r="2.4" fill="{("#9e423d" if k==5 and val>=2 else color)}"><title>{escape(lab)}</title></circle>')
                if k==2 and q.runs_in_pa.iat[j]>0:items.append(txt(X(j)-4,y0-8,'+'+str(q.runs_in_pa.iat[j]),10))
    items.append(txt(430,834,'Plate appearances in game order'))
    for j in range(0,len(q),10):items.append(txt(X(j),810,str(q.at_bat_number.iat[j]),11))
    svg('game_'+str(game),1030,852,items)
timeline(823244)
for condition in [(games.final_home_score-games.final_away_score).abs().eq(1),(games.final_home_score-games.final_away_score).abs().ge(10)]:
    timeline(games.loc[condition&games.dataset_split.eq('train'),'game_pk'].iloc[0])
# Read exported CSVs again, check keys, values, chronology, raw-source alignment and accounting.
checks=[]
def check(name,value,expected):
    checks.append(dict(check=name,actual=value,expected=expected,passed=bool(value==expected)))
for name in ['we_wpa','li_pa','re_re24_pa','current_state_metrics','history_metrics']:
    f=O/(name+'_2026.csv')
    keys=pd.read_csv(f,usecols=K)
    check(name+'_key_order',keys.equals(p[K]),True)
    check(name+'_key_duplicates',int(keys.duplicated().sum()),0)
loaded=pd.read_csv(O/'we_wpa_2026.csv')
check('raw_PA_first_home_WE_mismatches',int((loaded.home_we_before-first.home_win_exp).abs().gt(tol).sum()),0)
check('raw_PA_first_batting_WE_mismatches',int((loaded.batting_we_before-first.bat_win_exp).abs().gt(tol).sum()),0)
check('WE_range',loaded.home_we_after.dropna().between(0,1).all(),True)
check('WPA_symmetry',(loaded.wpa_batting+loaded.wpa_fielding).abs().max()<tol,True)
check('chronological_PA',int(p.groupby('game_pk').at_bat_number.diff().le(0).sum()),0)
lre=pd.read_csv(O/'re_re24_pa_2026.csv')
check('RE24_identity',(lre.re24-lre.runs_in_pa-lre.re_after+lre.re_before).abs().max()<tol,True)
llt=pd.read_csv(O/'li_state_estimation_2026.csv').query('excluded_fold==-1')
check('weighted_empirical_LI_one',abs(np.average(llt.li_empirical,weights=llt.n)-1)<tol,True)
check('OOF_state_rows',len(matrices[0]),24)
check('same_date_single_partition',games.groupby('game_date').dataset_split.nunique().max(),1)
check('H_current_or_future_refs',int(((ii>=0)&(ii>=np.arange(len(p))[:,None])).sum()),0)
lH=pd.read_csv(O/'history_metrics_2026.csv',usecols=K+['wpa_last_3pa','re24_last_5pa'])
for name,n,metric in [('wpa_last_3pa',3,'wpa_batting'),('re24_last_5pa',5,'re24')]:
    reconstructed=gather(p[metric].to_numpy(),ii[:,:n]).sum(axis=1)
    check('H_'+name,np.allclose(lH[name],reconstructed,equal_nan=True),True)
outfeat=read('future*/outcome_feature_list.csv')
for name,got,exp in [('observations',len(r),716792),('games',len(games),2429),('pa',len(p),184288),('complete',int(complete.sum()),183849),('eligible',p.analysis_eligible.sum(),183781),('other_complete',(complete&p.analysis_eligible.ne(1)).sum(),68),('incomplete',(~complete).sum(),439),('team_games',len(p[['game_pk','batting_team']].drop_duplicates()),4858),('half_innings',len(half),43203),('score_intervals',len(read('quality*/score_discontinuity_review*.csv')),41),('PA_gaps',len(read('quality*/pa_gap_review*.csv')),38),('state_added',len(set(s.columns)-set(pd.read_csv(next(B.glob('sequence*/research_pa_2026_sequence.csv')),nrows=0).columns)),46),('H_catalog',len(read('history*/history_feature_list.csv')),563),('primary_Y',len(outfeat.query("analysis_unit=='PA' and variable_role=='主要Y候補'")),5),('aux_Y',len(outfeat.query("analysis_unit=='PA' and variable_role=='補助Y'")),208)]:
    check(name,got,exp)
for name,exp in [('ready',12),('partial',23),('needs_supplement',1),('unavailable',0)]:check('prior_hypothesis_'+name,hyp.previous_readiness.eq(name).sum(),exp)
save(pd.DataFrame(checks),'metric_validation_2026')
summary=[]
def stat(name,value,unit,denom=None):summary.append(dict(indicator=name,value=value,unit=unit,denominator=denom))
for c in ['home_we_before','home_we_after','home_we_after_proxy','wpa_home','re_before','re_after','re24','li_before']:
    stat(c,p[c].count(),'observed PA',len(p))
for c in ['we_near_50_flag','li_low_sample_flag','li_extrapolation_flag']:
    stat(c,p[c].sum(),'observed PA',len(p))
for k1,n1 in p.li_category.value_counts().items():stat('LI_'+k1,n1,'observed PA',len(p))
for k1,n1 in p.li_before.describe(percentiles=[.05,.25,.5,.75,.95,.99]).items():stat('LI_'+k1,n1,'PA',len(p))
for k1 in ['re24','event_post_re','interval_re24','event_re24_verified_cause','interval_we_change','wpa_batting']:stat('event_'+k1,events[k1].count(),'anchors including overlapping intervals',len(events))
for n in [1,3,5]:
    for k1 in ['wpa','li','re24']:stat(k1+f'_last_{n}pa',H[k1+f'_last_{n}pa'].count(),'observed PA',len(H))
    stat(f'low_sample_in_last_{n}pa',H[f'low_sample_count_last_{n}pa'].gt(0).sum(),'observed PA',len(H))
    stat(f'complete_last_{n}pa',H[f'complete_window_last_{n}pa'].sum(),'observed PA',len(H))
for k1,n1 in [('six_exact',home6.we_at_end_of_6th.count()),('six_proxy_only',(home6.we_at_end_of_6th.isna()&home6.we_first_observation_7th.notna()).sum()),('six_both',home6.we_6th_7th_difference.count()),('six_exact_near',home6.we_near_50_flag_exact.sum()),('six_proxy_near',home6.we_near_50_flag_proxy.sum()),('six_disagreement',home6.we_exact_proxy_group_disagreement_flag.sum())]:stat(k1,n1,'games reaching end of sixth',len(home6))
for k1,n1 in [('nonterminal_nonzero_delta',r.drop(g.tail(1).index).delta_home_win_exp.ne(0).sum()),('within_PA_WE_varies',g.home_win_exp.nunique().gt(1).sum()),('candidate_next_discrepancy',((candidate-nxt).abs()>tol).sum()),('first_plus_last_delta_next_discrepancy',((first.home_win_exp+last.delta_home_win_exp-nxt).abs()>tol).sum()),('sum_pitch_delta_PA_WPA_discrepancy',(p.wpa_home-p.raw_pitch_delta_sum).abs().gt(tol).sum()),('unattributed_game_WPA_nonzero',acct.unattributed_change.abs().gt(tol).sum()),('RE24_full_half_known',rh.residual.count()),('RE24_half_residual_nonzero',rh.residual.abs().gt(tol).sum())]:stat(k1,n1,'rows / PA / games / halves as named')
save(pd.DataFrame(summary),'metric_summary_2026')
# Reconcile independent observed endpoints and missing intervals for complete half-innings.
pa_next_re=p.groupby(hk).re_before.shift(-1)
p['boundary_re_gap']=pa_next_re-p.re_after
bridge=p.groupby(hk).agg(boundary_re_change=('boundary_re_gap','sum'),pa_runs_sum=('runs_in_pa','sum')).reset_index()
rh=rh.merge(bridge,on=hk,validate='one_to_one')
rh['runs_between_pa']=rh.runs_scored-rh.pa_runs_sum
rh['residual_after_boundary_accounting']=rh.residual-rh.runs_between_pa-rh.boundary_re_change
save(rh,'re24_half_reconciliation')
# Do not silently suppress discrepancies in the two saved source models.
pitch_next=r.groupby(K).home_win_exp.shift(-1)
raw_chain=(r.home_win_exp+r.delta_home_win_exp-pitch_next).abs()
check('remaining_runs_nonnegative',int(p.remaining.lt(0).sum()),0)
check('RE_decreases_with_outs_in_train_matrix',mainmat.sort_values(['runner_state','outs']).groupby('runner_state').mean_remaining_runs.diff().gt(0).sum(),0)
check('RE_zero_at_confirmed_end',int(p.loc[complete&p.end_zero,'re_after'].ne(0).sum()),0)
check('RE24_half_boundary_accounting',int(rh.residual_after_boundary_accounting.abs().gt(tol).sum()),0)
check('LI_no_negative',int(p.li_before.lt(0).sum()),0)
check('current_start_only',len(set(scols.split())&{'wpa_home','re24','home_we_after','re_after','remaining'}),0)
check('prior_eligibility_unknown_retained',p.metric_main_analysis_eligible.isna().sum(),p.state_analysis_eligible.isna().sum())
shykeys=read('future*/research_pa_2026_shy.csv',usecols=K)
check('SHY_input_key_set',shykeys.sort_values(K).reset_index(drop=True).equals(p[K]),True)
checksums=[]
for path,original in before_hash.items():
    after=digest(path)
    checksums.append(dict(source=path.name,before_sha256=original,after_sha256=after))
    check('protected_'+path.name,after==original,True)
save(pd.DataFrame(checksums),'input_integrity')
# Re-read sample rows and compare to the raw game and the cached official play ledger.
qraw=r[r.game_pk.eq(823244)].groupby('at_bat_number')
op=pd.read_csv(O/'metric_sample_validation_2026.csv',dtype={'runner_state_before':'string','quality_runner_state_after':'string'}).query("case=='opener_2T'").set_index('at_bat_number')
pb=json.loads(cachepaths['823244'].read_text())['allPlays']
for num,row in op.iterrows():
    play=pb[num-1];rawrows=qraw.get_group(num)
    check('823244_'+str(num)+'_outcome_score',row.events==rawrows.events.iloc[-1] and int(row.bat_score_after)==play['result']['awayScore'] and int(row.quality_outs_after)==play['count']['outs'],True)
check('823244_15_three_base_hit',op.loc[15,'events'],'triple')
check('823244_15_two_runs',op.loc[15,'runs_in_pa'],2)
for n in [42,73]:
    item=a[a.game_pk.eq(823244)&a.at_bat_number.eq(n)].iloc[0]
    check('823244_'+str(n)+'_runner_1B_to_2B',item.runner_state_before=='100' and item.runner_state_after=='010' and item.outs_before==item.outs_after,True)
# Verify the data types/keys of every exported event and six-inning row after serialization.
ew=pd.read_csv(O/'event_we_wpa_2026.csv',usecols=event_keys+['wpa_batting','interval_we_change'])
er=pd.read_csv(O/'re24_event_2026.csv',usecols=event_keys+['re24','interval_re24'])
check('event_table_keys_aligned',ew[event_keys].equals(er[event_keys]),True)
check('event_id_unit_unique',ew.duplicated(['event_id','unit']).sum(),0)
check('PA_WPA_and_interval_mutually_exclusive',(ew.wpa_batting.notna()&ew.interval_we_change.notna()).sum(),0)
scopy=pd.read_csv(O/'game_end_6th_we_2026.csv')
check('six_team_unique',scopy.duplicated(['game_pk','team']).sum(),0)
check('exact_six_no_official_boundary_conflict',(scopy.we_at_end_of_6th.notna()&scopy.official_boundary_matches.eq(False)).sum(),0)
save(pd.DataFrame(checks),'metric_validation_2026')
# Plot raw-vs-smoothed validation error separately to assess smoothing and coverage.
extra_li=[]
for lab,col in [('smoothed','li_before'),('raw_local','li_empirical_before')]:
    z=v[v.abs_wpa.notna() & v[col].notna()]
    diff=z[col]*z.li_reference_mean_abs_wpa-z.abs_wpa
    extra_li.append(dict(method=lab,available=len(z),mean_error=diff.mean(),mae=diff.abs().mean(),rmse=np.sqrt((diff**2).mean())))
save(pd.DataFrame(extra_li),'li_method_validation')
def mdtable(frame):
    def fmt(x):
        if pd.isna(x):return '—'
        if isinstance(x,(float,np.floating)):return f'{x:.4f}'
        return str(x).replace('|','／')
    return '| '+' | '.join(map(str,frame.columns))+' |\n|'+'|'.join('---' for _ in frame.columns)+'|\n'+'\n'.join('| '+' | '.join(fmt(x) for x in row)+' |' for row in frame.itertuples(index=False,name=None))
def table(rows):return mdtable(pd.DataFrame(rows))
splitstats=games.groupby('dataset_split',sort=False).agg(開始=('game_date','min'),終了=('game_date','max'),試合=('game_pk','size'),観測打席=('observed_pa_count','sum')).reset_index()
sm=pd.DataFrame(summary).set_index('indicator').value
base_re=mainmat.pivot(index='runner_state',columns='outs',values='mean_remaining_runs').reset_index()
valid_re=v[reg.reindex(v.index)]
reerr=valid_re.re_before-valid_re.remaining
valhalf=rh[rh.residual.notna()]
w= pd.DataFrame(evrows).set_index('unit')
checksdf=pd.read_csv(O/'metric_validation_2026.csv')
scoreci=ca[['bin','n','games','predicted','observed','ci_low','ci_high']]
report=f"""# 作業E　2026年MLBの勝利期待値・得点期待値・重要度

**判定 B。開始WE・開始RE・開始LIを全{len(p):,}観測打席に付与した。** 変化量は確認できた区間で使用できる。終了状態の欠測が多く、仮説12も一部の試合で境界を確定できない。次工程はE-2。

## 入力と分割

Statcast {len(r):,}行、{len(games):,}試合、完了{complete.sum():,}打席。通常対象外の完了68件を履歴に含み、未完了439件も起点として保持した。主要入力5ファイルのSHA-256を処理前後で照合した。観測打席キーは全出力で一意。既存のS・H・Yには共通キーで結合する。変数台帳にはS・H・結果・管理を合わせて{len(feature)}項目を収録した。

{mdtable(splitstats)}

同日をまとめて試合数の累積70%・85%に最も近い日で分割。学習試合を固定乱数2026で5組に分け、その試合を含む組全体を除いてRE・LIを推定した。検証・最終評価は学習全体の固定表を使用。過去の試合だけで推定するリアルタイム予測には別の時系列分割が必要。

## WEとWPA

ホーム視点の最終観測WE＋その行のdeltaを候補とし、完了PA・境界に欠番や得点不連続なし・次観測との一致（許容差0.000001）を必要とした。終端は確定勝敗を使用。最初の観測直前を開始とし、それ以前の公式アクションは打席WPAの範囲外。内部の球数別モデルの式は未公表。全打席の開始値をrawのホーム・攻撃両視点と照合し不一致0件。

非終端{len(r)-len(p):,}行中434,408行でdeltaが非ゼロ。打席内で開始WEの値が変わった打席は{int(sm['within_PA_WE_varies']):,}件。打席内の隣接観測で行WE＋deltaと次行WEが許容差を超える箇所は{raw_chain.gt(tol).sum():,}件。打席開始WE＋最終行deltaは次の観測と{int(sm['first_plus_last_delta_next_discrepancy']):,}件で不一致。最終行WE＋最終行deltaでは{int(sm['candidate_next_discrepancy']):,}件。開始・終了を引いた値と球別delta合計が異なる確認済み行は{int(sm['sum_pitch_delta_PA_WPA_discrepancy']):,}件。積み残しをゼロに調整していない。

終了WEとWPAを{int(sm.home_we_after):,}打席で採用。代理のみ{int(sm.home_we_after_proxy):,}、いずれも得られないもの{len(p)-int(sm.home_we_after+sm.home_we_after_proxy):,}。完了打席でWPA未確定は{(complete&p.wpa_home.isna()).sum():,}件。試合の終端−開始と採用PAの和に差が残ったのは{acct.unattributed_change.abs().gt(tol).sum():,}試合。内訳はwpa_game_reconciliation.csv。代理のある打席も履歴合計では欠損を保持する。

{mdtable(w.loc[['PA','equal_game','game_start','half_start','end_6_home_confirmed','WE45_55'],['n','games','predicted','observed','brier','log_loss','auc','ece']].reset_index())}

検証のみ。確率階級は左閉右開、1を最後に含む。Log Lossの計算だけ確率を[1e−12,1−1e−12]に制限。AUCは同率0.5、ECEは件数または試合均等重み。勝率・状態平均には試合をクラスターとする平均の標準誤差から95%区間を算出。勝率の近さは打席を選んだ集団の性質で、個々の打席の予測精度とは別に評価する。

## 仮説12

6回終了の起点がある{len(home6):,}試合のうち、Statcast内の時点・数値を照合できたのは{home6.we_at_end_of_6th.count():,}試合、代理のみ{len(unknown6)}試合。6回終了の確定群と7回表初観測の両方がある試合で差の絶対値の最大は{home6.we_6th_7th_difference.abs().max():.6f}、分類不一致は{home6.we_exact_proxy_group_disagreement_flag.sum()}。一致を採用条件にしているため、これは独立した精度検証には使えない。未完了打席でも、公式の第3アウトの走者記録と最終投球のイベント番号・投球番号がそろい、最終行WE＋deltaと次観測が一致した{int(verified_out.sum()/2)}試合は6回終了WEを追加採用した。この値を完了打席WPAには含めない。保存済み公式記録で第6回裏の最終プレー・アウト・得点を照合できた試合は{home6.official_boundary_checked.sum()}。公式プレー記録はWE数値の独立した出典ではない。WE45〜55%は確定値で{home6.we_near_50_flag_exact.sum()}試合、代理値で{home6.we_near_50_flag_proxy.sum()}試合。対象外の短縮試合は分母から除いた。勝敗比較は後工程で行う。

## RE・RE24

3アウトで終了した通常1～9回の完了打席のうち、学習{int(mainmat.sample_count.sum()):,}件から計算した。得点差や役割保留だけでは推定母集団から外さない。延長は独立した補助表、サヨナラを含む実際の終了までの平均も別表。打席への標準RE付与には常に通常24状態を使う。各打席は一度の状態観測として重み付けした。

{mdtable(base_re)}

走者の順は一・二・三塁。各状態の標本数・試合数・半回数・分散の平方根・95%区間・得点確率はre24_state_matrix_2026.csv。全学習の標準表はexcluded_fold = −1、estimation_method = regulation_three_outs。状態別の平均予測誤差の絶対値は検証24状態で平均{rr.bias.abs().mean():.3f}点。個々の打席でMAE {reerr.abs().mean():.3f}点、RMSE {np.sqrt((reerr**2).mean()):.3f}点。状態別標本数は{mainmat.sample_count.min():,}～{mainmat.sample_count.max():,}。

打席のRE24は打席内得点＋終了RE−開始RE。公式終了状態または攻撃終了を確認できた{int(sm.re24):,}完了PAで算出。{(complete&p.re24.isna()).sum():,}完了PAで終了情報が不足。攻撃が実際に終了したときの残り得点は0。打席間の個別走者移動は同一半回内の別区間。RE24を全打席で確認できた{len(valhalf):,}半回のうち、PAだけの合計で残差が出たのは{valhalf.residual.abs().gt(tol).sum()}件。打席間の得点と境界RE差を別列に記録。Statcastの投球単位delta_run_expとの比較は、1球完結で照合可能な{len(one):,}件に限定。相関{recompare[0]['correlation']:.3f}、MAE {recompare[0]['mae']:.3f}点。モデルと基準状態に差がある。

途中の観測点間でRE24を計算できたのは{a.interval_re24.count():,}区間。うち、公式原因と状態遷移を対応付けた指定走塁イベントは{a.event_re24_verified_cause.count()}区間。WE差にはカウントと投球の影響が同居するため、盗塁等単独のWPAは空欄。PA全体、区間、分析起点は重なり、加算すると二重計上になる。

## LIと履歴

確定した完了PAの|WPA|を目的値とし、回（延長10以上一括）・表裏・攻撃側点差（±5以上まとめ）・アウト・走者を使用。セルの件数nと親区分（回の段階・点差・アウト）30件相当で平滑化。親未観測は該当学習集合の全体平均を使用。分母は同じ学習集合の平均|WPA|で全学習表では{llt.reference_mean.iat[0]:.5f}。事前に固定した30件を下回る{int(sm.li_low_sample_flag):,}打席、直接の学習例ゼロ{int(sm.li_extrapolation_flag):,}打席を識別。全観測PAの平均{p.li_before.mean():.3f}、中央値{p.li_before.median():.3f}。未平滑の学習内加重平均は1、OOF・平滑化・検証への付与値は再正規化しない。

{mdtable(pd.DataFrame(lv).loc[lambda x:x.group.isin(['all','low','medium','high']),['group','n','mean_li','predicted','observed','mae','rmse']])}

高LI群の平均変動幅は予測より大きい。公開LIとの数値一致を意味しない。全場面の比較はli_validation_2026.csv。履歴は同じチームの直前完了PA番号を使用し、確定WPA・RE24の和、LIの平均・最大、高LI場面の打撃結果を記録。代理WPAは採用しない。5打席履歴の全値がそろう起点はWPA {int(sm.wpa_last_5pa):,}、RE24 {int(sm.re24_last_5pa):,}、LI {int(sm.li_last_5pa):,}。終了状態を公式に確認できた試合に偏る可能性があり、RE24がそろう群だけを全シーズンへ一般化する際は補完状況を確認する。

## 開幕戦の照合

{mdtable(op[['events','outs_before','runner_state_before','runs_in_pa','batting_we_before','batting_we_after','wpa_batting','re_before','re_after','re24','li_before']].reset_index())}

PA15は1アウト一二塁から三塁打で2得点。LIは同試合を除くfoldで計算した。PA42の盗塁は2アウト、PA73の暴投は1アウトで、ともに一塁から二塁へ進んだ。区間RE24は順に+0.0875点と+0.1719点。各打席全体のRE24は−0.2315点と−0.1489点。区間WE差は+0.001と0（攻撃側）。全9打席の開始・終了スコア、状態、取得根拠、特殊例はmetric_sample_validation_2026.csv。

## E-2で補完する範囲

{mdtable(sup[['needed_information','priority','games','affected_records','hypotheses']])}

公式当日登録による野手登板保留148,700打席、公式終了状態、未確定の6回裏境界を優先する。分母にはイベント起点・PA・試合が混在するため合計しない。イベント欠損はevent_missing_by_kind.csvで同一キーの重複を区別した。仮説の準備状況は {hyp.readiness_status.value_counts().to_dict()}。仮説12のみneeds_supplementからpartial。主分析の対象選定とモデル評価はE-2以降。

探索候補として、高LI本塁打・失策・奪三振後の変化、投手交代とLIの関係、同じWE変化に至った得点経路の違いを記録する。事前36仮説の番号・内容は維持した。

## 参照資料

確認日 2026-11-27。WE・WPAは同一チームの勝率とその差、RE24は得点と期待得点の変化、LIは場面の期待変動幅を平均で割る定義を採用した。[Statcast CSV仕様](https://baseballsavant.mlb.com/csv-docs) ／ [FanGraphs WE](https://library.fangraphs.com/misc/we/) ／ [FanGraphs RE24](https://library.fangraphs.com/misc/re24/) ／ [FanGraphs LI](https://library.fangraphs.com/misc/li/)

検証結果はmetric_validation_2026.csvの{len(checksdf)}項目。保存後のCSVを読み直して確認した。試合終了時の絶対確率とSavant内照合は異なる出典として記録した。
"""
(O/'metric_build_audit_report.md').write_text(report)
(O/'data_dictionary.md').write_text("""# 作業Eのデータ辞書

## 読み込みと結合

research_pa_2026_shy_metrics.csv は1行1観測打席の結合索引。親フォルダの future_outcome_build_20261127/research_pa_2026_shy.csv、state_build_20261127/current_state_S_2026.csv、history_build_20261127/past_history_H_2026.csv、future_outcome_build_20261127/future_outcome_Y_2026.csv と作業Eの現在・履歴・結果表を game_pk と at_bat_number で一対一結合する。重複列は使う列を指定する。既存SHYに含まれる旧we_afterは作業Eの確認済みhome_we_afterと区別する。走者状態は文字列で読み、一・二・三塁の順に1/0。空欄は未確認・対象外・履歴不足。0は観測値または定義によるゼロ。

## 指標の単位と使い方

- game_split は1試合1行。fold_id は学習から除外した組。検証・最終の−1は全学習表を適用する。試合・イベントもgame_pkで同じ区分を引く。
- current_state_metrics は最初に観測された球・自動判定の直前。weは0～1、reは得点単位、liは無次元。現在PAの変化量は結果表に置く。
- we_wpa は開始・終了・変化量の4視点。raw_terminal_candidateは最終観測値＋その行のdelta。代理値は次の開始観測で、確定終了と別列。terminal_game_resultのみ最終勝者の確率1。start_to_next_home_changeは両開始点の間の全変化。raw_pitch_delta_sumは検算用。
- game_end_6th_we は6回終了に到達した試合×チーム。confirmedはStatcastモデル内の照合。official_boundary列は公式プレー記録による境界確認。WE数値自体の独立記録ではない。45%と55%を含む。未確認の場合の範囲判定は空欄。
- re24_state_matrix は学習条件・除外fold×状態。sample_countは該当状態から始まる打席数。残得点はその打席を含む攻撃終了までの実得点。標準表はregulation_three_outs。actual_endは1～9回に実際の終了を含む。extra_inningsは補助表。eligible_known_pitcherの乏しい状態は学習打席ゼロ。信頼区間は試合クラスターの標準誤差。
- re_re24_pa は打席単位。end_zeroは攻撃終了。runs_in_pa は攻撃側の最終得点−開始得点。re24 は同じ推定表の終了RE−開始RE＋打席内得点。結果の不明値を合計の0にしない。
- li_state_estimation は状態別学習件数、試合数、生平均、親区分、全体分母と平滑化LI。li_pa は付与先の予測、状態件数、低標本・外挿フラグ。子セル0件なら親推定を採用。li_high_flag はLI≧2、lowは0.85未満。30件未満は低標本。
- event_we_wpa、re24_event はevent_idとunitで結合。whole_PAは同一打席への参照。event_anchorはD-2の分析起点。observed_pitch_intervalは二つの観測の直前同士。event_post_reは確認できた直後の状態から求めた推定値。interval_re24は区間得点＋終了RE−開始RE。event_re24_verified_causeは指定走塁事象の原因・観測区間を両方確認した部分集合。時間の重なる行の値は合計しない。
- history_metrics のlast_Npaは同一攻撃チームの直前N完了打席。same_halfはその全てが現在の半回にある場合。wpa・re24は和、li_last_Npaは平均。max_negativeは最も大きい下落を負の値で返し、該当なしは0。partial_sumは既知打席のみの和。known_count・available_pa_count・required_pa_countを併用する。complete_window は過去の観測数がそろうことを表す。proxy_used_countは代理を許可しない仕様で、窓がそろえば0。interval_we_changeは指定先行PA開始から現在PA開始まで、攻守両方を含む現在攻撃チーム視点。
- defense_wpa_last_Npaは現在攻撃チームが直前に守ったN完了打席のWPA。prev_def_half_wpaは守備視点、prev_def_half_re24や打撃結果カウントは相手が攻撃した半回の攻撃側の値。prev_off_halfは自軍の前回攻撃。high_li_reachは安打・非敬遠四球・死球、high_li_errorは失策出塁。確認不足の結果を要求する窓は空欄。PA完了間の走塁・得点はPAの和に含まれない場合がある。
- research_pa_2026_shy_metrics のmetric_main_analysis_eligibleはSの主分析対象条件と主要開始値の可用性。野手登板の保留は空欄。結果・履歴の可用性は指標別に追加判断する。低標本と外挿、利用不能と適用外は別管理。
- wpa_game_reconciliation・re24_half_reconciliationは試合／半回の合計検算。re24_statcast_comparisonは同じ1球区間の別モデル比較。li_method_validationは生の状態平均と平滑化の誤差と評価可能数を併記。event_missing_by_kindは未確認の起点分類、input_integrityは主要入力のハッシュ。
- we_calibration・we_evaluation・re_validation・li_validationは検証用試合だけの精度表。metric_summaryは全体の可用性と品質集計。metric_feature_listは主な変数の台帳。metric_validationは検算。metric_sample_validationは打席と途中区間のサンプル。hypothesis_metric_mappingは36仮説の準備状況。metric_supplement_requiredは追加資料の優先順位と件数。
- figures のSVGはブラウザで表示できる。接戦・大差例は学習集合から選んだ。開幕戦図はブルーがホームの得点・WE・WPA、RE・RE24は各攻撃側。点の説明に打席番号と結果を収録。欠損位置のWPA・RE24は空欄。

## 再作成

Python 3 と pandas、numpy を使用。作業Eフォルダにある build_metrics.py を実行する。プロジェクト内の既存入力を読み、スクリプトと同じフォルダへCSV・図・監査報告を出力する。
""")
print('validation failures',checksdf.loc[~checksdf.passed].to_dict('records'),flush=True)
