"""Design-only normal approximations. No outcome columns are loaded."""
import argparse
from collections import defaultdict
from math import ceil,sqrt
from pathlib import Path
from statistics import NormalDist
import pandas as pd
from scipy.optimize import brentq

ND=NormalDist()
def calculation(e,c,p,delta,de=2,slots=2,goal=.8):
    z=ND.inv_cdf(1-.05/(2*slots))
    threshold=z*sqrt(de*p*(1-p)*(1/e+1/c))
    se=[sqrt(de*((p+s*delta)*(1-p-s*delta)/e+p*(1-p)/c)) for s in (-1,1)]
    prob=min(ND.cdf((delta-threshold)/x)+ND.cdf((-delta-threshold)/x) for x in se)
    multiple=((threshold+ND.inv_cdf(goal)*max(se))/delta)**2
    return prob,multiple

def report(root):
    data=pd.concat([pd.read_csv(p) for p in sorted((root/'design').glob('support_20*.csv'))])
    quality=pd.concat([pd.read_csv(p) for p in sorted((root/'qa').glob('quality_20*.csv'))])
    quality.to_csv(root/'qa/annual_summary.csv',index=False,mode='x')
    data.to_csv(root/'design/support_and_ess.csv',index=False,mode='x')
    qualifying=quality.retrosheet_regular.sum()
    rows=[]
    for (hypothesis,h),part in data.groupby(['hypothesis','endpoint']):
        info=part.groupby('arm').ess.sum(min_count=1)
        a,b=info['E'],info['C']
        if not min(a,b)>0:continue
        for dep in [1,2,3]:
            for goal in [.8,.9]:
                slots=2 if h=='h1' else 8
                f=lambda diff:calculation(a,b,.32,diff,dep,slots,goal)[0]-goal
                mde=100*brentq(f,0.00001,.319) if f(.319)>0 else None
                for pp in range(1,6):
                    power,mult=calculation(a,b,.32,pp/100,dep,slots,goal)
                    rows.append(dict(hypothesis=hypothesis,endpoint=h,delta_pp=pp,goal=goal,design_effect=dep,
                      baseline=.32,slots=slots,ess_E=a,ess_C=b,needed_ess_E=ceil(mult*a),needed_ess_C=ceil(mult*b),
                      proxy_games=qualifying,needed_proxy_games=ceil(mult*qualifying),mde_pp=mde,approx_power=power,
                      note='proxy ESS additive across seasons; assumed baseline/dilution; endpoint only, not joint persistence'))
    pd.DataFrame(rows).to_csv(root/'design/power_and_size.csv',index=False,mode='x')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    report(parser.parse_args().root)
