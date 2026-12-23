"""Materialize fixed-origin point predictions according to frozen models and score definitions."""
from pathlib import Path
import sys,json
import numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache
import run_phase_k_r3_3 as m
O=m.OUT
def main():
 e=m.read('pitcher_appearance_events');t=e.loc[e.pa_terminal].sort_values(['game_pk','event_order']).copy()
 inputs=[]
 for split in ['train','validation']:
  p,r,n=load_cache(m.OLD/'07_shy_reconstruction/v3'/f'{split}_reconstructed.joblib')
  inputs.append(p[['game_pk','at_bat_number','J_runs']])
 y=pd.concat(inputs);t=t.merge(y,on=['game_pk','at_bat_number'],validate='one_to_one')
 t['score']=t.J_runs.gt(0).astype(float).where(t.J_runs.notna())
 for h in range(1,11):
  t[f'score_h{h}']=t.groupby(['game_pk','batting_team_id']).score.shift(1-h)
 f=t.groupby('half_id').head(1).set_index('half_id')
 # Lead maintained through h actual completed PA, including all intervening scoring events.
 events=e.sort_values(['game_pk','event_order']).copy()
 margin=(events.home_after-events.away_after).where(events.inning_half.eq('top'),events.away_after-events.home_after)
 events['lead_held']=margin.gt(0).groupby(events.appearance_id).cummin()
 term=events.loc[events.pa_terminal].copy();term['h']=term.groupby('appearance_id').cumcount()+1
 lead=term.set_index(['appearance_id','h']).lead_held
 registry=pd.read_csv(O/'model_registry.csv');old=pd.read_csv(O/'fixed_origin_results.csv')
 rows=[];points=[]
 for id in ['P01','P02','P03','P04','P05','P06-A','P06-B','P06-C','P07','P08','P12']:
    spec=registry.loc[registry.id.eq(id)&registry.horizon.eq('main')&registry.method.eq('A')&registry.family.eq('linear')]
    if len(spec)!=2:continue
    c0=spec.loc[spec.side.eq('S'),'features'].iloc[0].split('|');c1=spec.loc[spec.side.eq('SH'),'features'].iloc[0].split('|')
    d=pd.read_csv(O/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
    requests=[]
    for y0 in old.loc[old.id.eq(id),'y']:requests.append((y0,'individual_existing',int(y0.rsplit('h',1)[1])))
    if id in ['P01','P02','P03','P08','P12']:
     for h in range(1,11):
      col=f'future_score_h{h}';d[col]=d.target_half.map(f[f'score_h{h}']);requests.append((col,'individual_scoring_confirmed_D2',h))
    if id=='P06-B':
     for h in range(1,11):
      col=f'lead_held_through_h{h}';ix=pd.MultiIndex.from_arrays([d.appearance_id,np.repeat(h,len(d))]);d[col]=lead.reindex(ix).to_numpy(dtype=float);requests.append((col,'cumulative_lead_maintenance',h))
    for col,kind,h in requests:
     z=d.loc[d.in_support&d[col].notna()];tr=z.loc[z.dataset_split.eq('train')];va=z.loc[z.dataset_split.eq('validation')]
     if len(tr)<50 or len(va)<20 or tr[col].nunique()<2 or va[col].nunique()<2:continue
     ps=[]
     for cs in [c0,c1]:
      mod=m.model(cs,'linear','binary')
      with threadpool_limits(limits=2):mod.fit(m.matrices(tr,cs),tr[col]);ps.append(m.predict(mod,m.matrices(va,cs),'binary'))
     q=va[['origin_id','game_pk','pitcher','team','origin_order','origin_time']].copy();q['id']=id;q['h']=h;q['Y_name']=col;q['estimand']=kind;q['Y']=va[col];q['prediction_S']=ps[0];q['prediction_SH']=ps[1];q['M']=ps[1]-ps[0];points.append(q)
     result=m.boot(va[col].to_numpy(float),*ps,va['pitcher' if id=='P07' else 'game_pk'].to_numpy(),'binary')
     rows.append(dict(id=id,h=h,Y=col,estimand=kind,train=len(tr),validation=len(va),mean_M=q.M.mean(),mean_abs_M=q.M.abs().mean(),**result))
    print('POINTS',id,flush=True)
 pd.concat(points).to_csv(O/'fixed_origin_point_estimates.csv.gz',index=False)
 pd.DataFrame(rows).to_csv(O/'fixed_origin_detailed_results.csv',index=False)
if __name__=='__main__':main()
