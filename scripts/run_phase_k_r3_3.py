"""Frozen pitcher-hypothesis evaluation, using only sealed train/validation reconstruction."""
from pathlib import Path
import json,hashlib,subprocess,sys, warnings, os
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression, PoissonRegressor, Ridge
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import log_loss,brier_score_loss,roc_auc_score,mean_poisson_deviance
from threadpoolctl import threadpool_limits
import joblib

REPO=Path.cwd()
BASE=Path('/Users/tenyu/dataのコピー/research_pa_2026_build')
OLD=BASE/'phase_k_r3_2_r_reconstruction_20261219'
D=OLD/'05_reconstructed_datasets_v2'
H=OLD/'09_pitcher_hypotheses'
OUT=Path(os.environ.get('KR33_OUTPUT', str(BASE/'phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3'))).resolve()
SEED=20261204
REACH={'single','double','triple','home_run','walk','hit_by_pitch'}
ACTUAL_REACH=REACH|{'intent_walk','field_error','catcher_interf','fielders_choice'}
BALL_OUT={'field_out','force_out','grounded_into_double_play','double_play','triple_play','fielders_choice_out','sac_fly','sac_bunt','sac_fly_double_play'}
K={'strikeout','strikeout_double_play'}
S=['inning','half','margin','outs','base','venue','team','opponent','pitcher','batter','WE','RE','LI','pitcher_prior_K','pitcher_prior_BB','pitcher_prior_ERA','pitcher_prior_pitches7','pitcher_rest','batter_prior_reach','batter_prior_K']
CAT={'half','base','venue','team','opponent','pitcher','batter'}
HALFH=['runs_allowed','hits_allowed','reached_allowed','K_allowed','pitch_count','duration','def_WPA','def_RE24','max_RE','max_LI','mean_LI','risp','loaded']
SPECS={
'P01':('half','zero_runs','score','prior full defensive half complete; next own attack exists; normal innings',HALFH),
'P02':('half','three_up','score','zero runs; strict 3-up vs observed runner; normal innings',['three_up','hits_allowed','reached_allowed','K_allowed','pitch_count','duration','risp']),
'P03':('half','risp','score','zero runs; RISP before actual play vs no RISP; normal innings',['risp','loaded','max_RE','max_LI','def_WPA','def_RE24','pitch_count']),
'P04':('half','terminal_K','first_swing','zero runs; terminal K vs batted-ball out; first physical target pitch known',['terminal_K','K_allowed','risp','max_LI','def_WPA']),
'P05':('appearance','fireman','reach','relief with inherited runners resolved by exit or scored during stint; next distinct same-team pitcher first pure PA',['fireman','prior_runs_allowed','prior_pitch_count','prior_def_RE24','prior_def_WPA','inherited_n']),
'P06-A':('appearance','attack_scored','save','retrospective official save or blown save; prior attack observed',['attack_scored']),
'P06-B':('appearance','attack_scored','lead_maintained','entry-only proxy; common four-model cohort',['attack_scored']),
'P06-C':('appearance','attack_scored','runs','entry-only proxy; common four-model cohort',['attack_scored']),
'P07':('appearance','streak2','zero','current appearance with >=2 completed prior appearances; observed actual runs',['streak','last1_actual','last3_actual','last5_actual','last10_actual']),
'P08':('half','max_LI','score','zero-run completed half; maximum pre-play empirical LI continuous; upper/lower training median sensitivity',['max_LI','mean_LI','def_WPA','def_RE24']),
'P09':('change','first_no_reach','score','first completed pure PA after change; strict post-PA state support; withheld if absent',[]),
'P10-A':('half','BS','first_swing','retrospective BS and aligned tie control; reserved until risk set established',[]),
'P10-B':('appearance','BS','strike_rate','retrospective BS and aligned tie control; reserved until risk set established',[]),
'P11':('segment','positive_DRE','score','partial segment ending 3 outs with full event RE24 coverage; compare M3 vs M1',['runs_allowed','zero_runs','def_RE24']),
'P12':('half','zero_runs','score','full defensive half by one pitcher only; role x zero-run interaction',['runs_allowed','zero_runs','role_interaction'])
}
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(d,name):pd.DataFrame(d).to_csv(OUT/name,index=False)
def read(n,folder=D,**kw):return pd.read_csv(folder/(n+'.csv.gz'),low_memory=False,**kw)
def main_plan():
 assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_15'
 assert subprocess.run(['git','merge-base','--is-ancestor','development_14','HEAD']).returncode==0
 assert not OUT.exists()
 OUT.mkdir()
 allowed=pd.read_csv(OLD/'02_venue_repair/venue_reconstructed.csv',usecols=['game_pk','dataset_split','game_date'])
 assert allowed.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364}
 audit=json.loads((OLD/'13_final_audit/final_audit.json').read_text())
 assert audit['status']=='B' and audit['final360_content_reads']==0
 # Validate exact fixed split metadata before loading any content.
 split=pd.read_csv(BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split'])
 assert split.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364,'test':360} or (len(split)==2429 and len(split.loc[~split.dataset_split.isin(['train','validation'])])==360)
 assert set(allowed.game_pk)==set(split.loc[split.dataset_split.isin(['train','validation']),'game_pk'])
 plan={'branch':'development_15','head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'date':'2026-12-23','seed':SEED,'fixed_split':allowed.dataset_split.value_counts().to_dict(),'allowed_game_ids':sorted(allowed.game_pk),'S':S,'specs':SPECS,'families':{'main':'13 planned tests; untestable p=1 for BH','prediction':'primary models all, separate horizon family','secondary':'separate from primary'},'support':'within split, training strata retained in validation; inning bins 1-3,4-6,7-9,10+, margin clipped +/-3, outs and runner occupancy, at least two per binary exposure; role both groups for P12','estimators':'A logistic C=1 and hist 7 leaves fixed; B forward OOF offset; C strong regularization fixed sensitivity; D equal weights on linear+hist; no validation tuning','horizon':'fixed origin individual PA h1..10; P07 appearance h1,2,3,5; missing horizon censored','bootstrap':300,'P06_class_priority':'unknown; comeback lead; take lead from tie; insurance; three_up; RISP/no score; reached/no score; other','P06_primary_test':'prior attack scored vs no runs; models M0-M3 fixed feature contract','P08_primary_test':'continuous max LI via clustered adjusted slope; train-median contrast secondary','P11_primary_test':'additional DRE conditional on prior runs; complete-half redundancy audit','reach_definition':'hits + nonintentional walk + HBP, baseline_models.design.OUTCOMES Y1','revision':'r3 fixes frozen reach definition and exact prior RISP LOB using runner end fields; intermediate r2 retained; no outcome-based model selection','P12_primary_test':'difference in probability contrasts by role; four-cell support'}
 (OUT/'analysis_contract.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
 write([dict(id=k,unit=v[0],exposure=v[1],outcome=v[2],eligibility=v[3],H='|'.join(v[4]),S='|'.join(S),primary=True) for k,v in SPECS.items()],'analysis_specifications.csv')
 return allowed

def scope(df,allowed):
 assert set(df.game_pk.dropna())<=set(allowed.game_pk)
 return df
def prepare(allowed):
 e=scope(read('pitcher_appearance_events'),allowed).sort_values(['game_pk','event_order'])
 a=scope(read('pitcher_appearances'),allowed)
 c=scope(read('pitcher_appearance_context'),allowed)
 o=scope(read('pitcher_appearance_outcomes'),allowed)
 h=scope(read('pitcher_appearance_history'),allowed)
 halves=scope(read('offensive_half_innings'),allowed)
 pa_map=scope(read('pitcher_appearance_pa_map'),allowed)
 ir=scope(read('pitcher_inherited_runners'),allowed)
 p06=scope(read('P06_final_model_ready_features',H),allowed)
 metrics=pd.read_csv(OLD/'06_metric_recalculation/v2/event_metrics_recalculated.csv.gz',usecols=['game_pk','event_id','event_RE_before','event_RE_after','event_RE24'])
 scope(metrics,allowed)
 e=e.merge(metrics,on=['game_pk','event_id'],validate='one_to_one')
 e=e.merge(allowed,on='game_pk',validate='many_to_one')
 e['reach']=e.pa_result.isin(REACH).astype(float).where(e.pa_terminal)
 e['K']=e.pa_result.isin(K).astype(float).where(e.pa_terminal)
 e['hit']=e.pa_result.isin(['single','double','triple','home_run']).astype(float).where(e.pa_terminal)
 e['swing']=e.swings.where(e.statcast_matched&e.swing_trials.eq(1))
 e['actual_risp']=e.outs_before.lt(3)&(e.runner_2_before.notna()|e.runner_3_before.notna())&(e.is_physical_pitch|e.pa_terminal)
 e['actual_loaded']=e.outs_before.lt(3)&e.runner_1_before.notna()&e.runner_2_before.notna()&e.runner_3_before.notna()&(e.is_physical_pitch|e.pa_terminal)
 e['margin_batting']=(e.away_before-e.home_before).where(e.inning_half.eq('top'),e.home_before-e.away_before)
 e['base']=e[[f'runner_{i}_before' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
 e['bat_WE']=e.home_WE_before.where(e.inning_half.eq('bottom'),1-e.home_WE_before)
 # Completed PA outcomes and first-pitch response with known denominator.
 terminal=e[e.pa_terminal].copy()
 assert len(terminal)==156555
 first=e[e.is_physical_pitch&e.pitch_number.eq(1)].drop_duplicates(['game_pk','at_bat_number'])
 terminal=terminal.merge(first[['game_pk','at_bat_number','swing']].rename(columns={'swing':'first_swing'}),on=['game_pk','at_bat_number'],how='left',validate='one_to_one')
 # Per-batter prior ability, previous dates only, no future same-day records.
 day=terminal.groupby(['batter_id','game_date']).agg(n=('event_id','size'),reach=('reach','sum'),K=('K','sum')).reset_index().sort_values(['batter_id','game_date'])
 for x in ['n','reach','K']:day['prior_'+x]=day.groupby('batter_id')[x].cumsum()-day[x]
 day['batter_prior_reach']=day.prior_reach/day.prior_n.replace(0,np.nan);day['batter_prior_K']=day.prior_K/day.prior_n.replace(0,np.nan)
 ability=h.copy();ability['pitcher_prior_K']=ability.season_strikeOuts/ability.season_battersFaced.replace(0,np.nan);ability['pitcher_prior_BB']=ability.season_baseOnBalls/ability.season_battersFaced.replace(0,np.nan);ability['pitcher_prior_ERA']=ability.season_ERA;ability['pitcher_prior_pitches7']=ability.prior_7d_pitches;ability['pitcher_rest']=ability.days_since_prior
 acols=['pitcher_prior_K','pitcher_prior_BB','pitcher_prior_ERA','pitcher_prior_pitches7','pitcher_rest']
 def state(ev):
  q=ev.copy()
  q['half']=q.inning_half;q['margin']=q.margin_batting;q['outs']=q.outs_before;q['venue']=q.venue_id;q['team']=q.batting_team_id;q['opponent']=q.fielding_team_id;q['pitcher']=q.pitcher_id;q['batter']=q.batter_id;q['WE']=q.bat_WE;q['RE']=q.attack_RE_before;q['LI']=q.attack_LI_before
  q=q.merge(ability[['appearance_id']+acols],on='appearance_id',how='left',validate='many_to_one')
  return q.merge(day[['batter_id','game_date','batter_prior_reach','batter_prior_K']],on=['batter_id','game_date'],how='left',validate='many_to_one')
 starts=state(e.loc[e.is_physical_pitch].groupby('half_id',sort=False).head(1))
 # Whole team half (all pitchers); origin before the first actual pitch of own next offense.
 agg=e.groupby('half_id').agg(risp=('actual_risp','max'),loaded=('actual_loaded','max'),any_runner=('runner_1_before','count'),max_RE=('event_RE_before','max'),max_LI=('attack_LI_before','max'),mean_LI=('attack_LI_before','mean'),unconfirmed=('state_replay_confirmed',lambda x:(~x).sum()),pitchers=('appearance_id','nunique')).reset_index()
 # Runner occupancy including runners who appear only on second/third or end-state.
 runners=e[[f'runner_{i}_{w}' for i in [1,2,3] for w in ['before','after']]].notna().any(axis=1)
 agg['any_runner']=agg.half_id.map(runners.groupby(e.half_id).any())
 last=e.groupby('half_id').tail(1).set_index('half_id')
 agg['terminal_result']=agg.half_id.map(last.pa_result);agg['single_pitcher']=agg.half_id.map(last.appearance_id)
 half=halves.merge(agg,on='half_id');half['target_half_index']=half.half_index+1
 # Target half is next half in same game; last defensive half ending game is censored.
 target=halves[['game_pk','half_index','half_id','runs','reached','pa_count','extra_base_hits','strikeouts']].rename(columns={'half_index':'target_half_index','half_id':'target_half','runs':'next_runs','reached':'next_reached','pa_count':'next_PA','extra_base_hits':'next_xbh','strikeouts':'next_K'})
 q=half.merge(target,on=['game_pk','target_half_index'],how='left',validate='one_to_one')
 origin=starts[['half_id','game_pk','game_date','dataset_split','event_order','start_time']+S].rename(columns={'half_id':'target_half','event_order':'origin_order','start_time':'origin_time'})
 q=q.merge(origin,on=['game_pk','target_half'],how='left',validate='many_to_one')
 q=q.merge(allowed[['game_pk','dataset_split','game_date']],on='game_pk',suffixes=('','_scope'))
 q['dataset_split']=q.dataset_split_scope;q['game_date']=q.game_date_scope
 q['origin_id']=q.half_id;q['score']=q.next_runs.gt(0).astype(float).where(q.next_runs.notna())
 q['runs_allowed']=q.runs;q['hits_allowed']=q.hits;q['reached_allowed']=q.half_id.map(terminal.groupby('half_id').reach.sum());q['K_allowed']=q.strikeouts;q['pitch_count']=q.opponent_physical_pitches;q['duration']=q.attack_duration_seconds;q['def_WPA']=-q.attack_WPA_pa_sum;q['def_RE24']=-q.attack_RE24_pa_sum;q['zero_runs']=q.runs.eq(0).astype(int);q['three_up']=q.three_up_three_down.astype(int);q['terminal_K']=q.terminal_result.isin(K).astype(int)
 q['role']=q.single_pitcher.map(a.set_index('appearance_id').official_starter);q['role_interaction']=q.role*q.zero_runs
 q['first_swing']=q.target_half.map(terminal.groupby('half_id').head(1).set_index('half_id').first_swing)
 q['next_reach_rate']=q.target_half.map(terminal.groupby('half_id').reach.mean());q['next_K_rate']=q.next_K/q.next_PA.replace(0,np.nan)
 # Fixed-origin future team PAs: use next own attack start, then later same-team PA, within game only.
 team_pa=terminal.sort_values(['game_pk','event_order']).copy()
 for h0 in range(1,11):
  for col in ['reach','K','first_swing','runs_scored']:
   team_pa[f'{col}_h{h0}']=team_pa.groupby(['game_pk','batting_team_id'],sort=False)[col].shift(1-h0)
 first_pa=team_pa.groupby('half_id').head(1).set_index('half_id')
 for hh in range(1,11):
  for col in ['reach','K','first_swing','runs_scored']:
   q[f'{col}_h{hh}']=q.target_half.map(first_pa[f'{col}_h{hh}'])
 regular=q.completed_three_outs&q.half_index.lt(18)
 cohorts={'P01':q.loc[regular].copy(),'P02':q.loc[regular&q.zero_runs.eq(1)&(q.three_up.eq(1)|q.any_runner)].copy(),'P03':q.loc[regular&q.zero_runs.eq(1)].copy(),'P04':q.loc[regular&q.zero_runs.eq(1)&q.terminal_result.isin(K|BALL_OUT)].copy(),'P08':q.loc[regular&q.zero_runs.eq(1)&q.max_LI.notna()].copy(),'P12':q.loc[regular&q.pitchers.eq(1)&q.role.notna()].copy()}
 cohorts['P12']['role']=cohorts['P12'].role.astype(int)
 # Appearance entry state and fixed-origin pure PA horizons, never cross game or change pitcher.
 ap=a.merge(c,on=['appearance_id','game_pk','venue_id','venue_name'],validate='one_to_one').merge(o,on=['appearance_id','game_pk'],suffixes=('','_result'),validate='one_to_one').merge(ability,on=['appearance_id','game_pk'],validate='one_to_one')
 ap['origin_id']=ap.appearance_id;ap['origin_order']=ap.entry_event_order;ap['origin_time']=ap.entry_time
 ap['inning']=ap.entry_inning;ap['half']=ap.entry_half;ap['margin']=ap.entry_margin;ap['outs']=ap.entry_outs;ap['base']=ap[[f'entry_runner_{i}' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1);ap['venue']=ap.venue_id;ap['team']=ap.pitching_team_id;ap['opponent']=ap.opposing_team_id;ap['pitcher']=ap.pitcher_id;ap['batter']=ap.entry_batter_id;ap['WE']=ap.entry_pitcher_side_WE;ap['RE']=ap.entry_attack_RE;ap['LI']=ap.entry_attack_LI
 ap=ap.merge(day.rename(columns={'batter_id':'batter'})[['batter','game_date','batter_prior_reach','batter_prior_K']],on=['batter','game_date'],how='left',validate='many_to_one')
 pure=pa_map.loc[~pa_map.mixed_pitcher&pa_map.actual_terminal_pitcher,['game_pk','at_bat_number','appearance_id']]
 pt=terminal.merge(pure,on=['game_pk','at_bat_number','appearance_id'],validate='one_to_one').sort_values(['game_pk','event_order'])
 # Require actual first PA pure, and no skipped mixed PA for fixed PA horizon.
 term_rank=terminal.sort_values(['game_pk','event_order']).copy();term_rank['rank']=term_rank.groupby('appearance_id').cumcount()+1
 pt=pt.merge(term_rank[['event_id','rank']],on='event_id',validate='one_to_one')
 for hh in range(1,11):
  v=pt.loc[pt['rank'].eq(hh)].set_index('appearance_id')
  for col in ['reach','K','first_swing','runs_scored']:ap[f'{col}_h{hh}']=ap.appearance_id.map(v[col])
 ap['zero']=ap.observed_zero_runs.astype(float)
 # P05 exact outcomes of prior inherited runners strictly before prior exit. 
 resolved=ir.runner_result.isin(['stranded','out'])&ir.resolved_event_order.le(ir.appearance_exit_order)
 failed=ir.runner_result.eq('scored')&ir.scored_during_appearance.eq(True)&ir.resolved_event_order.le(ir.appearance_exit_order)
 ir['resolved']=resolved;ir['failed']=failed
 fire=ir.groupby('appearance_id').agg(inherited_n=('runner_id','size'),success=('resolved','all'),failure=('failed','any'))
 fire['fireman']=np.where(fire.failure,0,np.where(fire.success,1,np.nan))
 per=e.groupby('appearance_id').agg(prior_def_RE24=('attack_RE24_pa',lambda x:-x.sum(min_count=1)),prior_def_WPA=('attack_WPA_pa',lambda x:-x.sum(min_count=1)))
 prev=ap.sort_values(['game_pk','pitching_team_id','entry_event_order']).copy()
 prev['next_id']=prev.groupby(['game_pk','pitching_team_id']).appearance_id.shift(-1)
 prior=prev.loc[prev.official_starter.eq(0)&prev.next_id.notna(),['appearance_id','next_id','exit_event_order','observed_opponent_runs_during','official_numberOfPitches']].merge(fire,on='appearance_id',how='inner').merge(per,on='appearance_id',how='left')
 prior=prior.rename(columns={'appearance_id':'previous_id','next_id':'appearance_id','exit_event_order':'previous_exit','observed_opponent_runs_during':'prior_runs_allowed','official_numberOfPitches':'prior_pitch_count'})
 p5=ap.merge(prior,on='appearance_id',validate='one_to_one',suffixes=('_own_prior',''));p5=p5.loc[p5.entry_event_order.gt(p5.previous_exit)&p5.official_starter.eq(0)&p5.fireman.notna()].copy();p5['reach']=p5.reach_h1
 cohorts['P05']=p5
 # P06 exact fixed contract, with current state from ap (no postgame features in model).
 pp=ap.merge(p06[['appearance_id','P06_A','P06_B','P06_C','common_model_features_observed','Y_save','Y_lead_maintained','Y_observed_runs','H_attack_start_margin','H_attack_end_margin','H_attack_runs','H_attack_reached','H_attack_hits','H_attack_strikeouts','H_attack_walk_hbp','H_attack_extra_base_hits','H_attack_pa_count','H_attack_three_up_three_down','H_attack_risp_terminal_pa_count','H_attack_lob','H_attack_attack_duration_seconds','H_attack_attack_WPA_pa_sum','H_attack_attack_RE24_pa_sum','H_intervening_events','H_intervening_runs','H_intervening_pitches','H_intervening_PA','intervening_status']],on='appearance_id',validate='one_to_one')
 attack=read('pitcher_previous_attack');pp=pp.merge(attack[['appearance_id','runner_2_end','runner_3_end']],on='appearance_id',how='left',validate='one_to_one');pp['RISP_LOB']=pp.runner_2_end.notna()|pp.runner_3_end.notna()
 pp['attack_scored']=pp.H_attack_runs.gt(0).astype(int)
 pp['attack_category']=np.select([pp.H_attack_runs.isna(),pp.H_attack_start_margin.lt(0)&pp.H_attack_end_margin.gt(0),pp.H_attack_start_margin.eq(0)&pp.H_attack_end_margin.gt(0),pp.H_attack_start_margin.gt(0)&pp.H_attack_runs.gt(0),pp.H_attack_three_up_three_down.eq(True),pp.H_attack_runs.eq(0)&pp.RISP_LOB,pp.H_attack_runs.eq(0)&pp.H_attack_reached.gt(0)],['unknown','comeback_lead','take_lead','insurance','three_up','RISP_no_score','reach_no_score'],default='other')
 pp['save']=pp.Y_save;pp['lead_maintained']=pp.Y_lead_maintained;pp['runs']=pp.Y_observed_runs
 for typ in ['A','B','C']:cohorts['P06-'+typ]=pp.loc[pp[f'P06_{typ}']&pp.common_model_features_observed].copy()
 # P07 chronological actual observed runs. Strict time checks across appearances.
 ap['entry_ts']=pd.to_datetime(ap.entry_time,utc=True,format='mixed',errors='coerce');ap['exit_ts']=pd.to_datetime(ap.exit_time,utc=True,format='mixed',errors='coerce')
 ap=ap.sort_values(['pitcher_id','entry_ts','game_pk']).copy()
 for col in ['streak','last1_actual','last3_actual','last5_actual','last10_actual','future_zero_h1','future_zero_h2','future_zero_h3','future_zero_h5']:ap[col]=np.nan
 for pid,dd in ap.groupby('pitcher_id'):
  records=list(dd.itertuples());past=[]
  for j,row in enumerate(records):
   earlier=[p for p in records[:j] if pd.notna(p.exit_ts) and pd.notna(row.entry_ts) and p.exit_ts<row.entry_ts]
   if len(earlier)>=2:
    vals=[int(p.observed_opponent_runs_during) for p in earlier];st=0
    for val in reversed(vals):
     if val!=0:break
     st+=1
    ap.loc[row.Index,'streak']=st
    for w in [1,3,5,10]:ap.loc[row.Index,f'last{w}_actual']=sum(vals[-w:]) if len(vals)>=w else np.nan
    for horizon in [1,2,3,5]:
     k=j+horizon-1
     if k<len(records) and records[k].dataset_split==row.dataset_split:ap.loc[row.Index,f'future_zero_h{horizon}']=float(records[k].observed_opponent_runs_during==0)
 ap['streak2']=ap.streak.ge(2).astype(int);cohorts['P07']=ap.loc[ap.streak.notna()].copy()
 # P11 use partial segments, complete event metric coverage and adjacent state arithmetic.
 seg=scope(read('pitcher_appearance_segments'),allowed)
 firstseg=e.groupby('segment_id').head(1).set_index('segment_id')
 z=e.groupby('segment_id').agg(event_n=('event_id','size'),RE_n=('event_RE24','count'),DRE=('event_RE24',lambda x:-x.sum(min_count=1))).reset_index()
 seg=seg.merge(z,on='segment_id',validate='one_to_one')
 seg['start_base']=seg.segment_id.map(firstseg.base);seg['start_RE']=seg.segment_id.map(firstseg.event_RE_before)
 seg['DRE_expected']=seg.start_RE-seg.runs
 seg['identity_error']=seg.DRE-seg.DRE_expected
 seg['partial']=seg.start_outs.gt(0)|seg.start_base.ne('000')
 seg['complete_metric']=seg.event_n.eq(seg.RE_n)&seg.identity_error.abs().le(1e-8)
 write(seg[['segment_id','game_pk','start_outs','start_base','end_outs','runs','DRE','DRE_expected','identity_error','partial','complete_metric']],'P11_mathematical_overlap_audit.csv')
 s11=seg.loc[seg.end_outs.eq(3)&seg.partial&seg.complete_metric].merge(q,on=['game_pk','half_id'],suffixes=('_segment',''),validate='many_to_one')
 s11=s11.loc[s11.half_index.lt(18)].copy();s11['origin_id']=s11.segment_id;s11['runs_allowed']=s11.runs_segment;s11['zero_runs']=s11.runs_allowed.eq(0).astype(int);s11['def_RE24']=s11.DRE;s11['positive_DRE']=s11.DRE.gt(0).astype(int)
 cohorts['P11']=s11
 # P09/P10 source candidates audit only, retain previous no-support/control reason.
 for n in ['P09_initial_PA_followup','P10_event_time_lead_loss_candidates']:
  d=scope(read(n,H),allowed);write(d.groupby('dataset_split').size().reset_index(name='n'),n+'_counts.csv')
 unmatched=e.loc[e.is_physical_pitch&~e.statcast_matched].copy()
 write(unmatched[['game_pk','inning','half_id','appearance_id','pitcher_id','batting_team_id','fielding_team_id','at_bat_number','event_id','event_order','event_type']],'unmatched_293_pitch_audit.csv')
 write(unmatched.groupby(['game_pk','inning']).size().reset_index(name='n'),'unmatched_by_game_inning.csv')
 write(pd.DataFrame([dict(events=len(e),matched=int(e.statcast_matched.sum()),unmatched=len(unmatched),unconfirmed=int((~e.state_replay_confirmed).sum()),appearances=len(a),completed_PA=len(terminal),unknown_inherited=int(ir.runner_result.eq('unknown').sum()))]),'data_counts.csv')
 return cohorts

def stratify(d,role=False,runs=False):
 s=d.inning.sub(1).floordiv(3).clip(0,3).astype(str)+'|'+d.half.astype(str)+'|'+d.margin.clip(-3,3).astype(str)+'|'+d.outs.astype(str)+'|'+d.base.astype(str)
 if runs:s=s+'|'+d.runs_allowed.clip(0,3).astype(str)
 return s
def support(d,exposure,role=False,runs=False):
 d=d.copy();d['stratum']=stratify(d,role,runs)
 d['group']=d[exposure].astype(int)
 if role:d['group']=d.group+2*d.role.astype(int)
 wanted=list(range(4 if role else 2))
 cells={}
 for split in ['train','validation']:
  tab=d.loc[d.dataset_split.eq(split)].groupby(['stratum','group']).size().unstack(fill_value=0).reindex(columns=wanted,fill_value=0)
  cells[split]=set(tab.index[tab.ge(2).all(axis=1)])
 keep=cells['train']&cells['validation']
 d['in_support']=d.stratum.isin(keep)
 return d
def adjustment(d,exposure,y,role=False,linear=False,cluster='game_pk'):
 d=d.copy();d['Y']=d[y].astype(float)
 if len(d)<20:return None
 if linear:
  # Within-state slope with cluster sandwich. Conditioning on registered coarse S strata.
  x=d[exposure].astype(float);z=x-x.groupby(d.stratum).transform('mean')
  y0=d.Y-d.Y.groupby(d.stratum).transform('mean');ss=(z*z).sum()
  if ss<=1e-12:return None
  effect=float((z*y0).sum()/ss);inf=z*(y0-effect*z)/ss
 else:
  groups=d.groupby(['stratum','group']).Y.agg(['mean','size']).reset_index()
  weights=d.groupby('stratum').size()/len(d)
  means=groups.pivot(index='stratum',columns='group',values='mean')
  coef={0:-1,1:1} if not role else {0:1,1:-1,2:-1,3:1}
  effect=float(sum(coef[k]*(means[k]*weights).sum() for k in coef))
  cell=d.merge(groups,on=['stratum','group'],validate='many_to_one')
  inf=cell.group.map(coef)*cell.stratum.map(weights)/cell['size']*(cell.Y-cell['mean'])
  d=cell
 cl=pd.Series(np.asarray(inf)).groupby(np.asarray(d[cluster])).sum();n=len(cl)
 se=float(np.sqrt((cl*cl).sum()*n/max(n-1,1)))
 return dict(effect=effect,ci_low=effect-1.96*se,ci_high=effect+1.96*se,p_value=float(2*norm.sf(abs(effect)/se)) if se>0 else np.nan,n=len(d),clusters=n)
def bh(p):
 p=np.asarray(p,float);z=np.nan_to_num(p,nan=1.);order=np.argsort(z);rank=z[order]*len(z)/np.arange(1,len(z)+1);q=np.empty(len(z));q[order]=np.minimum(1,np.minimum.accumulate(rank[::-1])[::-1]);return q
def model(cols,family,kind,variant='base'):
 cat=[c for c in cols if c in CAT or c=='attack_category'];num=[c for c in cols if c not in cat]
 prep=ColumnTransformer([('num',Pipeline([('imp',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scale',StandardScaler())]),num),('cat',Pipeline([('imp',SimpleImputer(strategy='constant',fill_value='unknown')),('enc',OneHotEncoder(handle_unknown='infrequent_if_exist',min_frequency=20,max_categories=64,sparse_output=False,dtype=np.float32))]),cat)])
 if family=='linear':
  est=LogisticRegression(C=.1 if variant=='strong' else 1,max_iter=300,random_state=SEED) if kind=='binary' else PoissonRegressor(alpha=1 if variant=='strong' else .1,max_iter=300) if kind=='count' else Ridge(alpha=10 if variant=='strong' else 1)
 else:
  opts=dict(max_iter=80,max_leaf_nodes=7,min_samples_leaf=40,l2_regularization=50 if variant=='strong' else 10,early_stopping=False,random_state=SEED)
  est=HistGradientBoostingClassifier(**opts) if kind=='binary' else HistGradientBoostingRegressor(loss='poisson' if kind=='count' else 'squared_error',**opts)
 return Pipeline([('pre',prep),('estimator',est)])
def predict(m,x,kind):return m.predict_proba(x)[:,1] if kind=='binary' else m.predict(x)
def matrices(d,cols):
 x=d[cols].copy()
 for c in cols:
  if c in {'venue','team','opponent','pitcher','batter'}:x[c]=pd.to_numeric(x[c],errors='coerce').astype('Int64').astype('string').astype(object).where(x[c].notna(),np.nan)
  elif c in CAT or c=='attack_category':x[c]=x[c].astype('string').astype(object).where(x[c].notna(),np.nan)
  else:x[c]=pd.to_numeric(x[c],errors='coerce').replace([np.inf,-np.inf],np.nan)
 return x
def losses(y,p,kind):
 if kind=='binary':
  p=np.clip(p,1e-12,1-1e-12);return -y*np.log(p)-(1-y)*np.log1p(-p)
 if kind=='count':
  p=np.clip(p,1e-12,None);return 2*(np.where(y>0,y*np.log(np.maximum(y,1e-12)/p),0)-y+p)
 return (y-p)**2
def boot(y,a,b,groups,kind):
 x=losses(y,a,kind);z=losses(y,b,kind);_,ix=np.unique(groups.astype(str),return_inverse=True);n=ix.max()+1
 cnt=np.bincount(ix);sx=np.bincount(ix,weights=x);sz=np.bincount(ix,weights=z)
 rng=np.random.default_rng(SEED);draw=rng.integers(n,size=(300,n));aa=sx[draw].sum(1)/cnt[draw].sum(1);bb=sz[draw].sum(1)/cnt[draw].sum(1)
 if kind=='continuous':aa=np.sqrt(aa);bb=np.sqrt(bb);s=np.sqrt(x.mean());h=np.sqrt(z.mean())
 else:s=x.mean();h=z.mean()
 effect=float(h-s);bs=bb-aa;se=bs.std(ddof=1)
 return dict(s_loss=s,h_loss=h,difference=effect,relative_improvement=-effect/s if s else np.nan,ci_low=float(np.quantile(bs,.025)),ci_high=float(np.quantile(bs,.975)),p_value=float(2*norm.sf(abs(effect)/se)) if se>0 else np.nan,clusters=n)
def summary_pred(y,p,kind):
 d=dict(MAE=float(np.abs(y-p).mean()),RMSE=float(np.sqrt(np.mean((y-p)**2))),mean_observed=float(y.mean()),mean_prediction=float(p.mean()))
 if kind=='binary':
  d['log_loss']=log_loss(y,np.clip(p,1e-12,1-1e-12),labels=[0,1]);d['brier']=brier_score_loss(y,p);d['AUC']=roc_auc_score(y,p) if len(np.unique(y))==2 else np.nan
 elif kind=='count':d['poisson_deviance']=mean_poisson_deviance(y,np.clip(p,1e-12,None))
 return d

def analyze(cohorts):
 results=[];flow=[];descriptive=[];pred_results=[];pred_summary=[];m_rows=[];stability=[];registry=[];horizons=[];balance=[];cohort_manifest=[];errors=[]
 (OUT/'models').mkdir()
 P06_ATTACK=['H_attack_runs','H_attack_hits','H_attack_reached','H_attack_strikeouts','H_attack_walk_hbp','H_attack_extra_base_hits','H_attack_pa_count','attack_category','H_attack_attack_duration_seconds','attack_to_entry_seconds']
 P06_DEF=['H_intervening_events','H_intervening_runs','H_intervening_pitches','H_intervening_PA']
 def fit_pair(id,d,y,sc,hc,kind='binary',family='linear',horizon='main',method='A',variant='base',cluster='game_pk',save=True):
  cols0=list(dict.fromkeys(sc));cols1=list(dict.fromkeys(sc+hc));keep=d[y].notna()&d.in_support
  tr=d.loc[keep&d.dataset_split.eq('train')];va=d.loc[keep&d.dataset_split.eq('validation')]
  if len(tr)<50 or len(va)<20 or (kind=='binary' and (tr[y].nunique()<2 or va[y].nunique()<2)):return None
  preds=[];mods=[]
  for side,cs in [('S',cols0),('SH',cols1)]:
   m=model(cs,family,kind,variant)
   with threadpool_limits(limits=3),warnings.catch_warnings():
    warnings.simplefilter('ignore');m.fit(matrices(tr,cs),tr[y].astype(float));p=predict(m,matrices(va,cs),kind)
   preds.append(p);mods.append(m)
   if save:
    name=f'{id}_{y}_{horizon}_{method}_{family}_{side}.joblib';joblib.dump(m,OUT/'models'/name,compress=1)
    registry.append(dict(id=id,y=y,horizon=horizon,method=method,family=family,side=side,features='|'.join(cs),train=len(tr),validation=len(va),path=name,sha256=sha(OUT/'models'/name)))
   pred_summary.append(dict(id=id,y=y,horizon=horizon,method=method,family=family,side=side,**summary_pred(va[y].to_numpy(float),p,kind)))
  z=boot(va[y].to_numpy(float),*preds,va[cluster].to_numpy(),kind)
  pred_results.append(dict(id=id,y=y,kind=kind,horizon=horizon,method=method,family=family,train=len(tr),validation=len(va),**z))
  q=va[['origin_id','game_pk','pitcher','batter','team','origin_order','origin_time','dataset_split']].copy();q['id']=id;q['y_name']=y;q['horizon']=horizon;q['method']=method;q['family']=family;q['Y']=va[y];q['prediction_S']=preds[0];q['prediction_SH']=preds[1];q['M']=preds[1]-preds[0]
  if horizon=='main':m_rows.append(q)
  else:horizons.append(dict(id=id,y=y,horizon=horizon,train=len(tr),validation=len(va),mean_M=q.M.mean(),mean_abs_M=q.M.abs().mean(),**z))
  return q
 for id,(unit,exposure,y,eligibility,hc) in SPECS.items():
  if id not in cohorts:
   results.append(dict(id=id,status='検証不能',reason='prior support / equivalent risk set not established'));continue
  d=cohorts[id].copy();sc=S.copy();cluster='pitcher' if id=='P07' else 'game_pk'
  if id=='P12':sc+=['role']
  if id=='P08':
   threshold=d.loc[d.dataset_split.eq('train'),'max_LI'].median();d['LI_high']=d.max_LI.ge(threshold).astype(int);exposure='LI_high'
   write(pd.DataFrame([{'threshold':threshold,'source':'train median'}]),'P08_LI_threshold.csv')
  if id.startswith('P06'):hc=P06_ATTACK+P06_DEF
  if id=='P11':hc=['def_RE24'];sc+=['runs_allowed','zero_runs']
  # Fixed required origins and exposure; missing Y remains censored.
  base_n=len(d);d=d.loc[d[exposure].notna()&d.inning.notna()&d.margin.notna()&d.outs.notna()].copy()
  d=support(d,exposure,role=id=='P12',runs=id=='P11')
  for split,q in d.groupby('dataset_split'):
   for group,g in q.groupby('group'):
    flow.append(dict(id=id,split=split,group=group,eligible=len(g),observed=int(g[y].notna().sum()),support=int((g.in_support&g[y].notna()).sum()),future_missing=int(g[y].isna().sum()),raw_candidates=base_n))
    descriptive.append(dict(id=id,split=split,group=group,n=len(g),observed=int(g[y].notna().sum()),mean=g[y].mean(),sd=g[y].std()))
   for col in sc:
    if col in d and col not in CAT:
     z=q.loc[q[y].notna()];aa=z.loc[z[exposure].eq(1),col];bb=z.loc[z[exposure].eq(0),col];den=np.sqrt((aa.var()+bb.var())/2);balance.append(dict(id=id,split=split,column=col,SMD=(aa.mean()-bb.mean())/den if den>0 else np.nan))
  d.to_csv(OUT/f'cohort_{id}.csv.gz',index=False)
  cohort_manifest.append(dict(id=id,rows=len(d),support=int(d.in_support.sum()),file=f'cohort_{id}.csv.gz'))
  validation=d.loc[d.dataset_split.eq('validation')&d.in_support&d[y].notna()]
  if validation.empty:results.append(dict(id=id,status='検証不能',reason='no common support'));continue
  linear=id in ['P08','P11']
  if id=='P08':stat_exp='max_LI'
  elif id=='P11':stat_exp='def_RE24'
  else:stat_exp=exposure
  z=adjustment(validation,stat_exp,y,role=id=='P12',linear=linear,cluster=cluster)
  if z is None:results.append(dict(id=id,status='検証不能',reason='no within-state variation'));continue
  results.append(dict(id=id,status='estimated',exposure=stat_exp,Y=y,method='within-state slope' if linear else 'four-cell interaction probability difference' if id=='P12' else 'standardized adjusted probability/mean difference',**z))
  kind='count' if id=='P06-C' else 'binary'
  q1=fit_pair(id,d,y,sc,hc,kind=kind,cluster=cluster);q2=fit_pair(id,d,y,sc,hc,kind=kind,family='hist',cluster=cluster)
  if q1 is not None and q2 is not None:
   m=q1.merge(q2,on='origin_id',suffixes=('_lin','_hist'),validate='one_to_one')
   stability.append(dict(id=id,n=len(m),sign_agreement=np.mean(np.sign(m.M_lin)==np.sign(m.M_hist)),spearman=m.M_lin.corr(m.M_hist,method='spearman'),mean_abs_M_linear=m.M_lin.abs().mean(),mean_abs_M_hist=m.M_hist.abs().mean()))
   # Fixed equal weights and stronger regularization, representative all main eligible.
   vals=m.Y_lin.to_numpy(float);a0=(m.prediction_S_lin+m.prediction_S_hist)/2;b0=(m.prediction_SH_lin+m.prediction_SH_hist)/2
   pred_results.append(dict(id=id,y=y,kind=kind,horizon='main',method='D_equal',family='ensemble',train=int(d.loc[d.dataset_split.eq('train')&d.in_support,y].notna().sum()),validation=len(m),**boot(vals,a0,b0,m[cluster+'_lin'].to_numpy(),kind)))
   fit_pair(id,d,y,sc,hc,kind=kind,method='C_strong',variant='strong',cluster=cluster)
  if id.startswith('P06'):
   for name,baseline,history in [('M1-M0',sc,P06_ATTACK),('M2-M0',sc,P06_DEF),('M3-M2',sc+P06_DEF,P06_ATTACK),('M3-M1',sc+P06_ATTACK,P06_DEF)]:
    fit_pair(id,d,y,baseline,history,kind=kind,method=name,cluster=cluster)
  if id=='P11':
   for name,baseline,history in [('M1-M0',S,['runs_allowed','zero_runs']),('M2-M0',S,['def_RE24']),('M3-M0',S,['runs_allowed','zero_runs','def_RE24']),('M3-M2',S+['def_RE24'],['runs_allowed','zero_runs'])]:
    fit_pair(id,d,y,baseline,history,method=name,cluster=cluster)
  # Main fixed-origin individual PA response; separate horizon family.
  if id=='P07':future=[(f'future_zero_h{h}',h) for h in [1,2,3,5]]
  else:
   target='first_swing' if id=='P04' else 'reach'
   future=[(f'{target}_h{h}',h) for h in range(1,11)]
  for col,h0 in future:
   if col in d:fit_pair(id,d,col,sc,hc,horizon=f'h{h0}',cluster=cluster,save=False)
  write(pd.DataFrame(results),'partial_hypothesis_results.csv');write(pd.DataFrame(pred_results),'partial_prediction_results.csv');print('DONE',id,len(d),len(validation),flush=True)
 r=pd.DataFrame(results);r['q_value']=bh(r.p_value);r['classification']=np.where(r.status.ne('estimated'),'検証不能',np.where(r.q_value.lt(.05),np.where(r.id.eq('P01')&r.effect.lt(0),'逆方向の関連','探索的支持'),'支持未確認'))
 write(r,'hypothesis_adjusted_results.csv');write(pd.DataFrame(flow),'cohort_flow.csv');write(pd.DataFrame(descriptive),'hypothesis_descriptive_statistics.csv');write(pd.DataFrame(balance),'covariate_balance.csv')
 pr=pd.DataFrame(pred_results);pr['family_BH']=np.where(pr.horizon.eq('main'),'main','fixed_horizon');pr['q_value']=pr.groupby('family_BH').p_value.transform(bh);pr['decision']=np.where(pr.q_value.lt(.05)&pr.ci_high.lt(0),'improved',np.where(pr.q_value.lt(.05)&pr.ci_low.gt(0),'worse','unconfirmed'));write(pr,'prediction_loss_comparison.csv');write(pd.DataFrame(pred_summary),'prediction_performance.csv');write(pd.DataFrame(registry),'model_registry.csv');write(pd.DataFrame(stability),'momentum_model_stability.csv')
 m=pd.concat(m_rows,ignore_index=True);m.to_csv(OUT/'momentum_estimates.csv.gz',index=False)
 write(m.groupby(['id','method','family']).M.agg(['count','mean','median','std','min','max',lambda x:x.abs().mean(),lambda x:x.gt(0).mean()]).reset_index(),'momentum_distribution.csv')
 write(pd.DataFrame(horizons),'fixed_origin_results.csv');write(pd.DataFrame(cohort_manifest),'cohort_manifest.csv')
 print(r[['id','effect','q_value','classification']].to_string(index=False),flush=True)

if __name__=='__main__':
 allowed=main_plan();cohorts=prepare(allowed);analyze(cohorts)
