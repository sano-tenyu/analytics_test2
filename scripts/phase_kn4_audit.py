"""Reproducibility and finite-result checks on newly emitted K-N4 tables."""
import argparse
from pathlib import Path
import platform
import re

import numpy as np
import pandas as pd
import sklearn
import scipy
from phase_kn3_data import save


def audit(out,previous=None,log=None):
    rows=[]
    for name,columns in [('all_comparisons',['effect','ci_low','ci_high','p','q']),('prediction_metrics',['log_loss','brier','calibration_slope'])]:
        if not columns:
            continue
        table=pd.read_csv(out/(name+'.csv'))
        for col in columns:
            actual=table[col].dropna()
            good=np.isfinite(actual).all()
            rows.append(dict(test=name+' '+col,scope='finite estimates excluding missing by design',count=len(actual),passed=good))
    if previous:
        for name in ('event_quality','kn3_direction_replay','all_comparisons','coverage','frozen_conditions','internal_evaluation','prediction_metrics'):
            a=pd.read_csv(out/(name+'.csv'))
            b=pd.read_csv(previous/(name+'.csv'))
            rows.append(dict(test=name,scope='same values over two invocations',count=len(a),passed=a.equals(b)))
    save(out,'numerical_audit',rows)
    if not all(x['passed'] for x in rows):
        raise ValueError('Review numerical audits')
    warning=[]
    if log:
        messages={}
        for line in log.read_text().splitlines():
            m=re.search(r'(\w+Warning): (.*)',line)
            if m:
                messages[m.groups()]=messages.get(m.groups(),0)+1
        warning=[dict(category=a,message=b,n=n) for (a,b),n in sorted(messages.items())]
    save(out,'warning_audit',pd.DataFrame(warning,columns=['category','message','n']))
    save(out,'runtime',[dict(python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__,
                             sklearn=sklearn.__version__,scipy=scipy.__version__,seed=202604)])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--repeat',type=Path)
    p.add_argument('--log',type=Path)
    args=p.parse_args()
    audit(args.out,args.repeat,args.log)
