"""Paired diagnostic on two earlier synthetic data-generating mechanisms."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from scipy.stats import t
from pre1721_sim import generate,estimate,Z

def run(out):
    rng=np.random.default_rng(22087)
    rows=[]
    actors=np.arange(120).repeat(16)
    for case in ['A06','rare']:
        for i in range(2000):
            c,x,keep,m,data=generate(rng,case)
            y,d=data['reach']
            saved=estimate(c,x,keep,m,y,d,'exact',case)
            if saved is None:
                rows.append(dict(case=case,rep=i,status='unsupported'))
                continue
            e,v,se,ess=saved
            counts=np.bincount((2*c+x.astype(int))[keep],minlength=8).reshape(4,2)
            cells=counts.min(1)>=5
            w=counts.sum(1)/counts[cells].sum()
            leave=np.zeros((120,3)); df=119
            for state in np.flatnonzero(cells):
                for group in [0,1]:
                    k=keep&(c==state)&(x==group)
                    n=np.bincount(actors[k],minlength=120)
                    sums=np.stack([np.bincount(actors[k],weights=col,minlength=120) for col in y[k].T],axis=1)
                    den=n.sum()-n
                    if den.min()==0: df=0;continue
                    leave+=w[state]*(2*group-1)*(sums.sum(0)-sums)/den[:,None]
                    df=min(df,(n>0).sum()-1)
            leave=np.column_stack((leave,leave[:,1:].mean(1)))
            jk=np.sqrt((119/120)*((leave-leave.mean(0))**2).sum(0))
            oldcrit=Z*se
            newcrit=t.ppf(1-.05/8,df)*jk if df>0 else np.full(4,np.nan)
            rows.append(dict(case=case,rep=i,status='ok' if df>0 else 'hold',df=df,essE=ess[0],essC=ess[1],old=int((abs(e)>oldcrit).any()),new=int((abs(e)>newcrit).any()) if df>0 else np.nan,old_width_pp=200*oldcrit[0],new_width_pp=200*newcrit[0]))
    pd.DataFrame(rows).to_csv(out,index=False,mode='x')
if __name__=='__main__':run(Path(sys.argv[1]))
