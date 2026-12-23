"""Independent auditing and interpretive figures for K-R3-6."""
from pathlib import Path
import argparse,json,subprocess
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import mutual_info_score
import run_phase_k_r3_6 as m

def main(o):
    audit=[]
    def ck(name,yes,details=''):
        audit.append(dict(check=name,passed=bool(yes),details=details))
    contract=json.loads((o/'analysis_contract.json').read_text());v=pd.read_csv(o/'allowed_games.csv')
    sp=pd.read_csv(m.BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split'])
    ck('fixed split',v.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364})
    ck('final IDs absent',not set(v.game_pk)&set(sp.loc[sp.dataset_split.eq('test'),'game_pk']))
    ck('exact split',len(v.merge(sp,on=['game_pk','dataset_split']))==2069)
    for path,h in contract['inputs'].items():ck('protected '+Path(path).name,m.sha(Path(path))==h)
    # Previous phase artifacts sealed in the previous model manifest.
    for row in pd.read_csv(m.PREVIOUS/'model_artifact_manifest.csv').itertuples():
        f=m.PREVIOUS/'models'/row.path;ck('previous model '+row.path,f.exists() and m.sha(f)==row.sha256)
    e=pd.read_csv(o/'official_event_values.csv.gz',low_memory=False);d=pd.read_csv(o/'bundle_formula_values.csv.gz',low_memory=False)
    ck('event IDs unique',e.event_id.is_unique);ck('bundle key unique',not d.duplicated(m.KEY).any());ck('event scope',set(e.game_pk)==set(v.game_pk));ck('bundle scope',set(d.game_pk)==set(v.game_pk))
    ck('event order',e.groupby('game_pk').event_order.diff().dropna().gt(0).all())
    t=pd.read_csv(o/'telescope_audit.csv')
    for label in ['WPA','RE']:
        x=t.loc[t[f'{label}_contiguous'],f'{label}_error'];ck(label+' telescope',x.abs().max()<1e-10,f'{len(x)} continuous intervals; max {x.abs().max()}')
    ck('WE bounded',d.WE.dropna().between(0,1).all());ck('LI nonnegative',d.LI.dropna().ge(0).all())
    np.testing.assert_allclose(d['F01'],d['F03-A'],equal_nan=True);ck('F01 endpoint',True)
    np.testing.assert_allclose(d['F02'],d['F03-E'],equal_nan=True);ck('F02 endpoint',True)
    np.testing.assert_allclose(d['F03-C'],.5*(d.F01+d.F02),equal_nan=True);ck('separated recombination',True)
    np.testing.assert_allclose(d['F03-C'],d['W06-0'],equal_nan=True);ck('LI exponent zero',True)
    np.testing.assert_allclose(d['F04-C'],.5*d.F01+.5*d.F02*np.sqrt(d.LI),equal_nan=True);ck('RE only LI',True)
    ck('sign preserved same sign',((d.F01*d.F02>0)&(d.F01*d['F03-C']<0)).sum()==0)
    ck('home perspective WPA',np.allclose(d.WPA,d.home_sign*(d.home_WE_after-d.home_WE_before),equal_nan=True))
    ck('RE24 event arithmetic',np.allclose(e.RE24_reference,e.runs_scored+e.RE_after_reference-e.RE_before_reference,equal_nan=True))
    norm=pd.read_csv(o/'normalization_comparison.csv');train=d[d.dataset_split.eq('train')&d.game_date.le(contract['warmup_through'])]
    for col in ['WPA','RE24']:
        scale=norm.loc[norm.method.eq('N02')&norm.metric.eq(col),'scale'].item();ck('warmup only scale '+col,abs(scale-train[col].std(ddof=0))<1e-10)
    records=[]
    for split,x in d.groupby('dataset_split'):
        fields=['WE','WPA','RE','RE24','LI'];z=x[fields].dropna()
        corr=z.corr().to_numpy();vif=np.diag(np.linalg.pinv(corr))
        for col,val in zip(fields,vif):records.append(dict(split=split,metric=col,VIF=val,n=len(z)))
        for i,l in enumerate(fields):
            for r in fields[i+1:]:
                a=pd.qcut(z[l],10,duplicates='drop').cat.codes;b=pd.qcut(z[r],10,duplicates='drop').cat.codes
                records.append(dict(split=split,metric=f'{l}/{r}',mutual_information=mutual_info_score(a,b),n=len(z)))
    m.save(records,o,'dependence_vif_mi.csv')
    # Fixed half-end and appearance boundary audits.
    u=pd.read_csv(o/'play_bundle_values.csv.gz',usecols=m.KEY+['half_id','appearance_id','outs_after','runs','RE','RE_after','RE24','WPA','first_order','last_order','home_before','away_before','home_after','away_after','confirmed','completed'])
    u=u.sort_values(['game_pk','first_order'])
    ck('bundle disjoint',u.groupby('game_pk').first_order.shift(-1).sub(u.last_order).dropna().gt(0).all())
    boundaries=[]
    for name,key in [('half','half_id'),('appearance','appearance_id')]:
        for k,x in u.groupby(key,sort=False):
            full=x.RE24.notna().all();same=x.half_id.nunique()==1
            boundaries.append(dict(unit=name,id=k,n=len(x),same_half=same,end_three_outs=x.outs_after.iloc[-1]==3,runs=x.runs.sum(),RE24=x.RE24.sum(min_count=len(x)),expected=x.RE_after.iloc[-1]-x.RE.iloc[0]+x.runs.sum() if full and same else np.nan))
    m.save(boundaries,o,'boundary_audit.csv')
    # Descriptive differences: signs, LI amplification and rank sensitivity.
    rows=[]
    for split,x in d.groupby('dataset_split'):
        for col in ['F03-B','F03-C','F03-D','F04-B','F04-C','F04-D','F04-E','F05-A','F05-B','F05-C','F04-clip','F04-floor','W06-2','W05']:
            y=x[[col,'F01','F02']].dropna();c=x.loc[y.index,'F03-C']
            rows.append(dict(split=split,formula=col,n=len(y),mean_abs=y[col].abs().mean(),q99_abs=y[col].abs().quantile(.99),rank_WPA=y[col].corr(y.F01,method='spearman'),rank_RE24=y[col].corr(y.F02,method='spearman'),sign_change_vs_equal=(np.sign(y[col])!=np.sign(c)).mean()))
    m.save(rows,o,'formula_behavior.csv')
    # 2 examples chosen by earliest date and smallest game ID, independently of formula values.
    fig=o/'figures';fig.mkdir(exist_ok=True)
    for split in ['train','validation']:
        g=v[v.dataset_split.eq(split)].sort_values(['game_date','game_pk']).game_pk.iloc[0];x=d[d.game_pk.eq(g)].merge(u[m.KEY+['first_order','home_before','away_before']],on=m.KEY).sort_values('first_order');idx=np.arange(len(x))
        f,axes=plt.subplots(6,1,figsize=(12,12),sharex=True)
        axes[0].plot(idx,x.home_before-x.away_before,label='Home score margin');axes[0].legend()
        axes[1].plot(idx,x.home_WE_before,label='Home WE');axes[1].legend()
        axes[2].plot(idx,x.RE,label='Batting RE');axes[2].plot(idx,x.LI,label='LI');axes[2].legend()
        axes[3].plot(idx,x.WPA*x.home_sign,label='Home WPA');axes[3].plot(idx,x.RE24*x.home_sign,label='Home RE24');axes[3].legend()
        for col in ['F01','F02','F03-C','F04-C','F05-A']:axes[4].plot(idx,x[col]*x.home_sign,label=col,alpha=.8)
        axes[4].legend(ncol=5)
        axes[5].plot(idx,(x['F03-C']*x.home_sign).rolling(5,min_periods=5).sum(),label='5-bundle home sum');axes[5].legend()
        for ax in axes:
            for i in np.flatnonzero(x.half_id.ne(x.half_id.shift())):ax.axvline(i,color='.8',lw=.5)
            ax.grid(alpha=.15)
        axes[-1].set_xlabel('Official at-bat bundle');f.suptitle(f'{split}: game {g}');f.tight_layout();f.savefig(fig/f'{split}_{g}_timeline.png',dpi=140);plt.close(f)
    fig0,ax=plt.subplots(figsize=(7,5));z=d[d.dataset_split.eq('train')][['WPA','RE24']].dropna();ax.hexbin(z.WPA,z.RE24,gridsize=55,mincnt=1,bins='log',cmap='viridis');ax.set(xlabel='WPA (batting)',ylabel='RE24 (runs)',title='Training play values');fig0.tight_layout();fig0.savefig(fig/'WPA_RE24_relation.png',dpi=150);plt.close(fig0)
    m.save(audit,o,'independent_audit.csv')
    print('audit',sum(x['passed'] for x in audit),'/',len(audit),flush=True)
    assert all(x['passed'] for x in audit)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
