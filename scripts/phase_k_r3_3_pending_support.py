"""Strict support re-audit of P09 and aligned retrospective B1 control P10."""
import numpy as np,pandas as pd,json
from pathlib import Path
import run_phase_k_r3_3 as m
OUT=m.OUT
def main():
 plan={'P09':'first pure completed PA, no reached A vs reached B, exclude ambiguous results, strict exact inning/half/margin clip/outs/base; next five same defense PAs known','P10-A':'A official BS lead-loss event in completed defensive half ending tied, B1 all before/after score tied in completed defensive half; next own attack first observation common state; primary first pitch swing','P10-B':'same A/B1 halves, next distinct new relief entry by same defending team, same tied entry; compare pitch type S or X proportion only if existing exact strike-rate definition confirmed','gates':'at least 2/group per stratum across both partitions; validation >=20 per group; descriptive only if insufficient; P10 retrospective separate'}
 (OUT/'pending_hypothesis_support_plan.json').write_text(json.dumps(plan,indent=2))
 a=m.read('pitcher_appearances');c=m.read('pitcher_appearance_context');e=m.read('pitcher_appearance_events');p9=m.read('P09_initial_PA_followup',m.H)
 t=e.loc[e.pa_terminal].sort_values(['game_pk','event_order']).copy()
 t['target5_order']=t.groupby(['game_pk','fielding_team_id']).event_order.shift(-5)
 for col in ['home_after','away_after']:t['future5_'+col]=t.groupby(['game_pk','fielding_team_id'])[col].shift(-5)
 p9=p9.merge(t[['event_id','target5_order','future5_home_after','future5_away_after']],on='event_id',validate='one_to_one')
 p9['first_no_reach']=~p9.pa_result.isin(m.REACH);p9=p9.loc[p9.pa_result.isin(m.REACH|m.BALL_OUT|m.K)&p9.target5_order.notna()].copy()
 p9['Y_score5']=((p9.future5_away_after-p9.away_after).where(p9.inning_half.eq('top'),p9.future5_home_after-p9.home_after)>0).astype(float)
 p9['margin']=(p9.home_after-p9.away_after).where(p9.inning_half.eq('top'),p9.away_after-p9.home_after)
 p9['half']=p9.inning_half;p9['outs']=p9.outs_after;p9['base']=p9[[f'runner_{i}_after' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
 p9['stratum']=p9.inning.astype(str)+'|'+p9.half+'|'+p9.margin.clip(-3,3).astype(str)+'|'+p9.outs.astype(str)+'|'+p9.base;p9['group']=p9.first_no_reach.astype(int)
 def supports(d):
  keep=None
  for split in ['train','validation']:
   zz=d.loc[d.dataset_split.eq(split)].groupby(['stratum','group']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
   good=set(zz.index[zz.ge(2).all(axis=1)]);keep=good if keep is None else keep&good
  return d.stratum.isin(keep)
 p9['in_support']=supports(p9)
 p9.to_csv(OUT/'P09_strict_post_PA_five_cohort.csv.gz',index=False)
 p10=m.read('P10_event_time_lead_loss_candidates',m.H)
 e['tied']=e.home_before.eq(e.away_before)&e.home_after.eq(e.away_after)
 tied=e.groupby('half_id').tied.all()
 q=pd.read_csv(OUT/'cohort_P01.csv.gz',low_memory=False,dtype={'base':str});q.base=q.base.str.zfill(3)
 q['BS']=q.half_id.isin(p10.half_id)
 q['B1']=q.half_id.map(tied).fillna(False)
 prior_bs=p10.groupby(['game_pk','fielding_team_id']).event_order.min();q['prior_BS_order']=pd.MultiIndex.from_frame(q[['game_pk','team']]).map(prior_bs);q['B1']=q.B1&~q.prior_BS_order.le(q.origin_order)
 q=q.loc[(q.BS|q.B1)&q.margin.eq(0)].copy();q['group']=q.BS.astype(int)
 q['stratum']=m.stratify(q);q['in_support']=supports(q)
 q.to_csv(OUT/'P10_A_B1_aligned_cohort.csv.gz',index=False)
 # At next distinct relief entry strictly after half completed; same tied-entry conditions.
 p=a.merge(c,on=['appearance_id','game_pk','venue_id','venue_name'],validate='one_to_one')
 b=[]
 for r in q.itertuples():
  # Defense of prior half equals batting team of next half.
  z=p.loc[p.game_pk.eq(r.game_pk)&p.pitching_team_id.eq(r.team)&p.entry_event_order.gt(r.last_event_order)&p.official_starter.eq(0)].sort_values('entry_event_order')
  if len(z):
   row=z.iloc[0].to_dict();row['BS']=r.BS;row['origin_half']=r.half_id;row['origin_half_index']=r.half_index;b.append(row)
 p10b=pd.DataFrame(b)
 if not p10b.empty:
  p10b=p10b.loc[p10b.entry_margin.eq(0)].copy();p10b['prior_BS_order']=pd.MultiIndex.from_frame(p10b[['game_pk','pitching_team_id']]).map(prior_bs);p10b=p10b.loc[p10b.BS|~p10b.prior_BS_order.le(p10b.entry_event_order)]
  # Same relief may be reached from several earlier tied halves; use latest prior qualifying half once.
  p10b=p10b.sort_values('origin_half_index').drop_duplicates('appearance_id',keep='last')
  p10b['group']=p10b.BS.astype(int);p10b['stratum']=p10b.entry_inning.sub(1).floordiv(3).astype(str)+'|'+p10b.entry_half+'|'+p10b.entry_outs.astype(str)+'|'+p10b[[f'entry_runner_{i}' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
  p10b['in_support']=supports(p10b)
  p10b.to_csv(OUT/'P10_B_B1_aligned_cohort.csv.gz',index=False)
 rows=[]
 for id,d in [('P09',p9),('P10-A',q),('P10-B',p10b)]:
  if d.empty:continue
  for (split,group),f in d.groupby(['dataset_split','group']):
   rows.append(dict(id=id,split=split,group=group,n=len(f),support=int(f.in_support.sum()),Y_observed=int(f.first_swing.notna().sum()) if id=='P10-A' else len(f) if id=='P09' else np.nan))
 pd.DataFrame(rows).to_csv(OUT/'pending_support_audit.csv',index=False)
 print(pd.DataFrame(rows).to_string(index=False))
if __name__=='__main__':main()
