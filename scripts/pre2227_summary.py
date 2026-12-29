"""Aggregate only this run's synthetic data and compare the old synthetic replay."""
from pathlib import Path
import sys, numpy as np, pandas as pd
from scipy.stats import norm,chi2,ncx2
from pre2227_audit import read,save,ND

def proportion(k,n):
    if not n:return [np.nan]*4
    p=k/n
    z=norm.ppf(.975); mid=(p+z*z/(2*n))/(1+z*z/n)
    radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return p,np.sqrt(p*(1-p)/n),max(0,mid-radius),min(1,mid+radius)

def run(root):
    rows=[]
    for stage in ['pilot','evaluation']:
        data=pd.read_csv(root/f'sim_v2/{stage}.csv.gz',keep_default_na=False)
        assert not data.duplicated(['case','rep','method']).any()
        for (case,method),g in data.groupby(['case','method']):
            a=g[g.status=='ok']
            for h in ['1','3','5','late']:
                truth=a['truth'+h].astype(float);est=a['est'+h].astype(float);hw=a['halfwidth'+h].astype(float)
                err=est-truth
                row=dict(stage=stage,case=case,method=method,h=h,total=len(g),success=len(a),hold=(g.status=='hold').sum(),failure=(g.status=='variance_failure').sum(),truth=truth.mean(),bias_pp=100*err.mean(),rmse_pp=100*np.sqrt((err**2).mean()),width_pp=200*hw.mean(),ms=g.ms.mean(),kind='合成',source='sim_v2/'+stage+'.csv.gz')
                for col in ['obs1','obs3','obs5','game_end','replaced','missing']: row[col]=g[col].mean()
                for metric,series in [('reject',a['reject'+h]),('cover',abs(err)<=hw),('persistent',a.persistent),('joint_coverage',a.cover_all),('fwer',a.false_any if case not in ('decay','A06_hidden','opposite') else a.false_any.iloc[:0])]:
                    k=int(series.isin([True,'True']).sum());n=len(series)
                    row[metric+'_count']=k;row[metric+'_den']=n
                    for suffix,val in zip(['','_mcse','_low','_high'],proportion(k,n)):row[metric+suffix]=val
                    row[metric+'_per_all']=k/len(g) if n else np.nan
                rows.append(row)
    save(root,'simulation_summary',rows)
    df=pd.read_csv(root/'paired_replications.csv')
    pairs=[]
    for case,g in df.groupby('case'):
        for col in ['old','new']:
            v=g[col].dropna();k=int(v.sum());p,se,lo,hi=proportion(k,len(v))
            pairs.append(dict(case=case,method=col,n=len(g),success=len(v),false_count=k,rate=p,mcse=se,low=lo,high=hi,width_pp=g[col+'_width_pp'].mean(),kind='独立合成・同じ反復',source='paired_replications.csv'))
    save(root,'paired_summary',pairs)
    old=read('verified/replications.csv.gz')
    new=pd.read_csv(root/'prior_replay/replications.csv.gz',usecols=old.columns.tolist(),keep_default_na=False,low_memory=False)
    keys=['case','outcome','method','rep','h']
    for col in old:
        if col in keys or col in ['failed','any_false','persistent']:
            assert old[col].equals(new[col]),col
        else:
            assert np.allclose(pd.to_numeric(old[col],errors='coerce'),pd.to_numeric(new[col],errors='coerce'),equal_nan=True),col
    save(root,'replay_check',[dict(rows=len(old),duplicates=old.duplicated(keys).sum(),seed=251721,fields=','.join(old.columns),kind='旧合成再実行',source='verified と prior_replay')])
    plans=[]
    for n in [1000,2500,5000,10000,20000,40000,80000]:
        # independent effective opportunities. Not converted to games.
        # interaction: four equal cells; slope: sdU=.15 and contrast=.10
        for candidate,variance in [('B01',.32*.68*(.10/.15)**2/n),('C01',16*.32*.68/n)]:
            se=np.sqrt(variance)
            z=norm.ppf(1-.05/6)
            for pp in range(1,6):
                p=norm.sf(z-pp/100/se)+norm.cdf(-z-pp/100/se)
                plans.append(dict(id=candidate,effective_n=n,delta_pp=pp,power=p,kind='仮定のみ',unit='U差.10の率差' if candidate=='B01' else '四群交互作用',source='独立正規近似'))
        for pp in range(1,6):
            q=np.array([.45,.35,.20]);move=np.array([pp/100,-pp/100,0])
            # Equal size two-sample Pearson omnibus noncentrality
            lam=n/4*np.sum(move**2/(q+move/2))
            plans.append(dict(id='D02',effective_n=n,delta_pp=pp,power=ncx2.sf(chi2.ppf(1-.05/3,2),2,lam),kind='仮定のみ',unit='3分類1→2の移動幅',source='非心カイ二乗・二群等数'))
    save(root,'illustrative_power',plans)
if __name__=='__main__':run(Path(sys.argv[1]))
