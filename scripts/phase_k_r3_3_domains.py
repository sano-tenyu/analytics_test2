"""Equal-domain representative count and strikeout predictions, secondary only."""
import json
import numpy as np,pandas as pd
from pathlib import Path
from threadpoolctl import threadpool_limits
import run_phase_k_r3_3 as m
O=m.OUT
def main():
 (O/'domain_supplement_plan.json').write_text(json.dumps({'P01':'count next half runs Poisson deviance','P05':'first target pure PA strikeout binary','P06-B':'first target pure PA strikeout binary','P10-B':'pitch-weighted strike outcome already analyzed','decision':'no admissible choice set; descriptive only'},indent=2))
 r=pd.read_csv(O/'model_registry.csv');results=[];rows=[]
 for id,y,kind in [('P01','next_runs','count'),('P05','K_h1','binary'),('P06-B','K_h1','binary')]:
    q=pd.read_csv(O/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str});q.base=q.base.str.zfill(3)
    q=q.loc[q.in_support&q[y].notna()];tr=q.loc[q.dataset_split.eq('train')];va=q.loc[q.dataset_split.eq('validation')]
    s=r.loc[r.id.eq(id)&r.method.eq('A')&r.family.eq('linear')&r.horizon.eq('main')&r.side.eq('S'),'features'].iloc[0].split('|')
    h=r.loc[r.id.eq(id)&r.method.eq('A')&r.family.eq('linear')&r.horizon.eq('main')&r.side.eq('SH'),'features'].iloc[0].split('|')
    if len(tr)<50 or len(va)<20 or tr[y].nunique()<2:continue
    pp=[]
    for fam,variant in [('linear','base'),('hist','base'),('linear','strong')]:
     ps=[]
     for cols in [s,h]:
      mod=m.model(cols,fam,kind,variant)
      with threadpool_limits(limits=2):mod.fit(m.matrices(tr,cols),tr[y]);ps.append(m.predict(mod,m.matrices(va,cols),kind))
     pp.append(ps)
     results.append(dict(id=id,y=y,kind=kind,method=('A_'+fam if variant=='base' else 'C_strong'),train=len(tr),validation=len(va),**m.boot(va[y].to_numpy(float),*ps,va.game_pk.to_numpy(),kind)))
    p0=(pp[0][0]+pp[1][0])/2;p1=(pp[0][1]+pp[1][1])/2
    results.append(dict(id=id,y=y,kind=kind,method='D_equal',train=len(tr),validation=len(va),**m.boot(va[y].to_numpy(float),p0,p1,va.game_pk.to_numpy(),kind)))
 pd.DataFrame(results).to_csv(O/'domain_secondary_model_results.csv',index=False)
if __name__=='__main__':main()
