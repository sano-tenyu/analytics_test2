"""Registered secondary outcomes and sensitivity, independent of primary direction."""
from pathlib import Path
import json
import numpy as np,pandas as pd
from scipy.stats import norm
import run_phase_k_r3_3 as m
O=m.OUT
def main():
 (O/'secondary_analysis_plan.json').write_text(json.dumps({'family':'all declared secondary/sensitivity comparisons BH; main comparison untouched','half_outcomes':['runs','reach rate','K rate','extra-base hit rate','swing/chase/zone_swing/whiff/first swing'],'appearance_outcomes':['actual runs','research reach rate','K rate','BB rate','pitch speed','strike zone ratio','swing/whiff/chase','RE24','WPA','pitch mix'],'P03':['loaded','RE>=1','RE>=1.5','max RE continuous','LI>=2'],'P08':['max LI median','low<0.5 vs high>=2 empirical LI','mean LI continuous'],'P07':'actual streak categories, official R/ER sensitivities, within-pitcher and state FE; no future features','P01':'runs bins 0,1,2,3+ and continuous slope','P02':'three-up with all K/mixed K/ball-outs and runners','P06':'prior attack categories and entry timing; B lead maintained distinct from official A'},indent=2))
 e=m.read('pitcher_appearance_events')
 p=e.loc[e.is_physical_pitch&e.statcast_matched].copy()
 p['zone_swing_num']=p.swings.where(p.zone_known.eq(1)&p.in_zone.eq(1),0)
 p['zone_swing_den']=(p.zone_known.eq(1)&p.in_zone.eq(1)&p.swing_trials.eq(1)).astype(int)
 p['zone_swing_num']=p.zone_swing_num.where(p.zone_swing_den.eq(1),0)
 half=p.groupby('half_id').agg(swing_num=('swings','sum'),swing_den=('swing_trials','sum'),chase_num=('chases','sum'),chase_den=('out_zone','sum'),whiff_num=('whiffs','sum'),whiff_den=('swings','sum'),zone_swing_num=('zone_swing_num','sum'),zone_swing_den=('zone_swing_den','sum')).reset_index()
 for name in ['swing','chase','whiff','zone_swing']:half[name+'_rate']=half[name+'_num']/half[name+'_den'].replace(0,np.nan)
 term=e.loc[e.pa_terminal].copy()
 term['research_reach']=term.pa_result.isin(m.REACH).astype(int)
 term['K']=term.pa_result.isin(m.K).astype(int)
 term['BB']=term.pa_result.eq('walk').astype(int)
 ar=term.groupby('appearance_id').agg(research_reach_rate=('research_reach','mean'),K_rate=('K','mean'),BB_rate=('BB','mean'),pa_den=('event_id','size')).reset_index()
 speed=p.groupby('appearance_id').agg(avg_speed=('release_speed_mph','mean'),speed_den=('release_speed_mph','count'),pitch_observed=('event_id','size')).reset_index()
 ar=ar.merge(speed,on='appearance_id',how='outer',validate='one_to_one')
 pitchmix=p.groupby(['appearance_id','pitch_type']).size().reset_index(name='n');pitchmix['den']=pitchmix.groupby('appearance_id').n.transform('sum');pitchmix['fraction']=pitchmix.n/pitchmix.den;pitchmix.to_csv(O/'appearance_pitch_mix_observed.csv.gz',index=False)
 rows=[];desc=[];unadj=[]
 def adjusted(id,d,x,y,scope='secondary',continuous=False,role=False):
  q=d.loc[d[x].notna()&d[y].notna()&d.inning.notna()&d.margin.notna()&d.outs.notna()].copy()
  if q.empty:return
  if continuous:
   q['stratum']=m.stratify(q)
   # Use main support, no outcome-dependent support definition.
   q=q.loc[q.in_support]
  else:q=m.support(q,x,role=role);q=q.loc[q.in_support]
  va=q.loc[q.dataset_split.eq('validation')]
  if len(va)<20:return
  z=m.adjustment(va,x,y,role=role,linear=continuous,cluster='pitcher' if id=='P07' else 'game_pk')
  if z:rows.append(dict(id=id,exposure=x,Y=y,scope=scope,**z))
 for id in ['P01','P02','P03','P04','P05','P06-A','P06-B','P06-C','P07','P08','P12']:
  d=pd.read_csv(O/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
  exp=m.SPECS[id][1];y=m.SPECS[id][2]
  if id=='P08':exp='LI_high'
  for (split,g),q in d.groupby(['dataset_split','group']):
   unadj.append(dict(id=id,split=split,group=g,n=len(q),Y=y,observed=int(q[y].notna().sum()),mean=q[y].mean(),sd=q[y].std()))
  if id in ['P01','P02','P03','P04','P08','P12']:
   d=d.merge(half,left_on='target_half',right_on='half_id',how='left',validate='many_to_one',suffixes=('','_action'))
   # Explicit next-half PA outcomes, plus action denominators.
   d['next_xbh_rate']=d.next_xbh/d.next_PA.replace(0,np.nan)
   for yy in ['next_runs','next_reach_rate','next_K_rate','next_xbh_rate','swing_rate','chase_rate','whiff_rate','zone_swing_rate']:
    adjusted(id,d,exp,yy,role=id=='P12')
   if id=='P01':
    d['runs_group']=pd.cut(d.runs_allowed,[-1,0,1,2,np.inf],labels=['0','1','2','3+'])
    adjusted(id,d,'runs_allowed','score',scope='dose continuous',continuous=True)
    group='runs_group'
   elif id=='P02':
    d['subtype']=np.select([d.three_up.eq(1)&d.K_allowed.eq(3),d.three_up.eq(1)&d.K_allowed.gt(0),d.three_up.eq(1)],['3K','mixed K','no K'],default='runner_zero');group='subtype'
   elif id=='P03':
    for c,flag in [('RE_ge1',d.max_RE.ge(1)),('RE_ge1_5',d.max_RE.ge(1.5)),('LI_ge2',d.max_LI.ge(2)),('loaded_flag',d.loaded.eq(True))]:
     source='max_RE' if c.startswith('RE') else 'max_LI' if c.startswith('LI') else 'loaded'
     d[c]=flag.astype(float).where(d[source].notna());adjusted(id,d,c,'score',scope='threshold sensitivity')
    adjusted(id,d,'max_RE','score',scope='continuous',continuous=True);group=None
   elif id=='P08':
    d['LI_extreme']=np.where(d.max_LI.ge(2),1,np.where(d.max_LI.lt(.5),0,np.nan));adjusted(id,d,'LI_extreme','score',scope='empirical LI sensitivity');adjusted(id,d,'mean_LI','score',scope='mean LI sensitivity',continuous=True);group=None
   else:group=None
  else:
   d=d.merge(ar,on='appearance_id',how='left',validate='one_to_one')
   for yy in ['observed_opponent_runs_during','research_reach_rate','K_rate','BB_rate','avg_speed','swings_rate','whiffs_rate','chases_rate','in_zone_rate']:
    if yy in d:adjusted(id,d,exp,yy)
   if id.startswith('P06'):
    group='attack_category'
    d['entry_mid_inning']=d.entry_outs.gt(0)|d.base.ne('000')|d.entry_balls.gt(0)|d.entry_strikes.gt(0)
    for b,g in d.groupby('entry_mid_inning'):
     adjusted(id,g,exp,y,scope=f'entry_mid_inning={b}')
   elif id=='P07':
    d['streak_group']=pd.cut(d.streak,[-1,0,1,2,4,np.inf],labels=['0','1','2','3-4','5+']);group='streak_group'
    adjusted(id,d,'streak','zero',scope='continuous streak',continuous=True)
    d['official_streak2']=d.consecutive_prior_zero_run_appearances.ge(2).astype(float).where(d.consecutive_prior_zero_run_appearances.notna())
    adjusted(id,d,'official_streak2','official_zero_runs',scope='official definition sensitivity')
    # Player fixed effects plus coarse state FE via alternating demeaning (linear probability).
    v=d.loc[d.dataset_split.eq('validation')&d.in_support&d.zero.notna()].copy().reset_index(drop=True)
    v['stratum']=m.stratify(v);x=v.streak2.astype(float);yy=v.zero.astype(float)
    for j in range(100):
     x=x-x.groupby(v.pitcher).transform('mean');x=x-x.groupby(v.stratum).transform('mean')
     yy=yy-yy.groupby(v.pitcher).transform('mean');yy=yy-yy.groupby(v.stratum).transform('mean')
    ss=(x*x).sum()
    if ss>0:
     effect=float((x*yy).sum()/ss);inf=x*(yy-effect*x)/ss;z=inf.groupby(v.pitcher).sum();se=np.sqrt((z*z).sum()*len(z)/max(len(z)-1,1))
     rows.append(dict(id=id,exposure='streak2',Y='zero',scope='player + state FE linear probability',effect=effect,ci_low=effect-1.96*se,ci_high=effect+1.96*se,p_value=2*norm.sf(abs(effect)/se) if se>0 else np.nan,n=len(v),clusters=len(z)))
   else:group=None
  if group:
   for (split,g),z in d.groupby(['dataset_split',group],observed=True):
    desc.append(dict(id=id,classification=group,group=g,split=split,n=len(z),Y=y,observed=int(z[y].notna().sum()),mean=z[y].mean()))
 r=pd.DataFrame(rows);r['q_value']=m.bh(r.p_value)
 r.to_csv(O/'hypothesis_sensitivity_results.csv',index=False);pd.DataFrame(desc).to_csv(O/'secondary_group_distributions.csv',index=False);pd.DataFrame(unadj).to_csv(O/'hypothesis_unadjusted_results.csv',index=False)
 print('secondary',len(r),flush=True)
if __name__=='__main__':main()
