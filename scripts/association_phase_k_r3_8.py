"""Prespecified association sensitivity and observed-state interval counts."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import joblib
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old
from scipy.stats import norm

def main(o):
    d=joblib.load(o/'prepared_full.joblib');e=d[d.eligible].copy();tr0=e[e.dataset_split.eq('train')];va0=e[e.dataset_split.eq('validation')]
    rows=[]
    # All h1-5 score outcomes, both adjustment sets, centered residuals and nonlinear sensitivity.
    for family in ['linear','hist']:
        for adj,cols in [('S',[]),('SH',m.H)]:
            ab=m.design(tr0,va0);pF=pd.Series(m.predict(tr0,va0,cols,'N06','continuous',family,ab),index=va0.index)
            sd=tr0.N06.std()
            for h in range(1,6):
                y=f'J_Y_score_{h}';tr=tr0[tr0[y].notna()];va=va0[va0[y].notna()];p=m.predict(tr,va,cols,y,'binary',family);x=(va.N06-pF.loc[va.index]).to_numpy()/sd;res=va[y].to_numpy()-p
                x=x-x.mean();res=res-res.mean();ss=np.dot(x,x);b=np.dot(x,res)/ss;z=pd.Series(x*(res-b*x)/ss).groupby(va.game_pk.to_numpy()).sum();se=np.sqrt((z*z).sum()*len(z)/max(len(z)-1,1))
                rows.append(dict(family=family,adjustment=adj,h=h,n=len(va),effect=b,ci_low=b-1.96*se,ci_high=b+1.96*se,p_value=2*norm.sf(abs(b/se)),F_residual_sd=np.std(x),F_original_sd=sd))
    r=pd.DataFrame(rows);r['q_value']=r.groupby(['family','adjustment']).p_value.transform(old.bh);m.save(r,o,'association_model_sensitivity.csv')
    # Observed candidate-state duration; event completion states only, missing/game end censored.
    s=pd.read_csv(o/'state_series.csv.gz');s=s.merge(d[m.KEY+['first_order','last_order','bundle_end','completed','half_id']],on=m.KEY,validate='many_to_one')
    ep=[]
    for (spec,game),x in s.groupby(['id','game_pk'],sort=False):
        x=x.sort_values('first_order');vals=x.post_home.to_numpy();start=None
        for i,z in enumerate(vals):
            if start is not None and (not np.isfinite(z) or z!=vals[start]):
                a=x.iloc[start:i];reason='missing_censored' if not np.isfinite(z) else 'reversal' if z==-vals[start] else 'neutral'
                ep.append(dict(id=spec,game_pk=game,split=x.split.iloc[0],state=vals[start],start_pa=a.at_bat_number.iloc[0],end_pa=x.at_bat_number.iloc[i],completed_PA=a.completed.sum(),reason=reason,censored=reason=='missing_censored'))
                start=None
            if np.isfinite(z) and z!=0 and start is None:start=i
        if start is not None:
            a=x.iloc[start:];ep.append(dict(id=spec,game_pk=game,split=x.split.iloc[0],state=vals[start],start_pa=a.at_bat_number.iloc[0],end_pa=a.at_bat_number.iloc[-1],completed_PA=a.completed.sum(),reason='game_end_censored',censored=True))
    p=pd.DataFrame(ep);m.save(p,o,'state_intervals.csv');m.save(p.groupby(['id','split','reason']).agg(n=('game_pk','size'),median_PA=('completed_PA','median'),mean_PA=('completed_PA','mean')).reset_index(),o,'state_interval_summary.csv')
    # Correct boolean aggregation for oracle coverage: explicit numeric from stored per-replicate booleans.
    syn=pd.read_csv(o/'synthetic_repetition_results.csv');syn['coverage_numeric']=syn.oracle_coverage.map({True:1.,False:0.,'True':1.,'False':0.})
    summary=pd.read_csv(o/'synthetic_summary.csv');summary['oracle_coverage']=summary.case.map(syn.groupby('case').coverage_numeric.mean());m.save(summary,o,'synthetic_summary_final.csv')
    print('association sensitivity and intervals complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
