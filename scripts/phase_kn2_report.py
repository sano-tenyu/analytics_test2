"""Safe reports/figures from K-N2's registered development outputs."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from phase_kn2_analysis import clustered

def make(out):
    cfg=out/'figures'
    cfg.mkdir()
    def read(name):return pd.read_csv(out/(name+'.csv'))
    def figure(name,draw):
        fig,ax=plt.subplots(figsize=(7.8,4.5),layout='constrained')
        draw(ax)
        fig.savefig(cfg/(name+'.png'),dpi=160)
        plt.close(fig)
    rel=read('reliability')
    def cal(ax):
        ax.plot([.1,.6],[.1,.6],color='grey',ls=':')
        for who in ['reach','first_swing','first_ff']:
            d=rel[(rel.target==who)&(rel.group=='overall')&(rel.n>=100)].sort_values('predicted')
            ax.plot(d.predicted,d.observed,marker='o',label=who)
        ax.set(xlabel='Out-of-time predicted probability',ylabel='Observed rate',title='M2 calibration, 2026 train B3–B5 (bins n ≥ 100)')
        ax.legend(frameon=False)
    figure('calibration',cal)
    z=pd.read_csv(out/'forward_predictions.csv.gz',usecols=['game_pk','block','future_reach_h1','U','U_mean5','next_matched_M2','next_matched_M3','next_matched_M4','next_matched_M5'])
    def hist(ax):
        for c in ['U','U_mean5']:
            d=z.loc[z.block.ge(3),c].dropna()
            ax.hist(d,bins=np.linspace(-1,1,42),density=True,histtype='step',label=f'{c} (n={len(d):,})')
        ax.set(xlabel='Signed surprise',ylabel='Density',title='Origin surprise and 5-PA history (B3–B5)')
        ax.legend(frameon=False)
    figure('surprise_history',hist)
    a=read('association_and_behavior')
    def effects(ax):
        d=a[a.spec.isin(['HST-01-h1','HST-01-h3','HST-01-h5','common-h1','common-h3','common-h5'])].dropna(subset=['effect_pp','ci_low_pp','ci_high_pp'])
        for group,part in d.groupby(d.spec.str.startswith('common')):
            ax.errorbar(part.h,part.effect_pp,yerr=[part.effect_pp-part.ci_low_pp,part.ci_high_pp-part.effect_pp],fmt='o-',label='Common windows' if group else 'Each available horizon')
        ax.axhline(0,color='grey',lw=1);ax.set(xticks=[1,3,5],xlabel='PA ahead from fixed origin',ylabel='Reach rate (pp per +0.10 mean U)',title='Exploratory fixed-origin estimates with 95% intervals')
        ax.legend(frameon=False)
    figure('fixed_origin',effects)
    flow=read('observation_flow')
    def obs(ax):
        for c in ['observed','history_observed']:
            ax.plot(flow.h,100*flow[c]/flow.eligible_origins,'o-',label=c)
        ax.set(xticks=[1,3,5],ylim=(0,100),xlabel='PA ahead',ylabel='Percent of eligible origins',title='Follow-up and complete 5-PA history')
        ax.legend(frameon=False)
    figure('followup',obs)
    def shape(ax):
        d=read('history_shape')
        ax.scatter(d.x,100*d.mean_residual,s=20+60*d.n/d.n.max())
        ax.axhline(0,color='grey',lw=1);ax.set(xlabel='Mean U in 5 prior completed PAs',ylabel='Mean observed minus M2 (pp)',title='Descriptive 2026 development bins, no causal adjustment')
    figure('history_residual_shape',shape)
    def action(ax):
        d=a[a.spec.isin(['ACT-01-first_swing','ACT-01-reach','ACT-01-strikeout','ACT-01-walk','ACT-01-chase_rate'])].dropna(subset=['effect_pp','ci_low_pp','ci_high_pp'])
        ax.errorbar(d.effect_pp,np.arange(len(d)),xerr=[d.effect_pp-d.ci_low_pp,d.ci_high_pp-d.effect_pp],fmt='o')
        ax.axvline(0,color='grey',lw=1)
        ax.set(yticks=np.arange(len(d)),yticklabels=d.spec.str.replace('ACT-01-',''),xlabel='Rate difference (pp), 95% interval',title='Matched team history: actions and outcomes, separate denominators')
    figure('behavior_results',action)
    rows=[]
    m=z.block.ge(3)&z.future_reach_h1.notna()&z[['next_matched_'+k for k in ['M2','M3','M4','M5']]].notna().all(axis=1)
    d=z[m]
    if len(d):
        y=d.future_reach_h1.to_numpy()
        loss=lambda p:-y*np.log(p)-(1-y)*np.log1p(-p)
        old=loss(d.next_matched_M2.to_numpy())
        for k in ['M3','M4','M5']:
            dif=loss(d['next_matched_'+k].to_numpy())-old
            g=pd.DataFrame({'game':d.game_pk,'diff':dif}).groupby('game').agg(total=('diff','sum'),n=('diff','size'))
            rng=np.random.default_rng(202602)
            samples=rng.integers(len(g),size=(1000,len(g)))
            means=g.total.to_numpy()[samples].sum(1)/g.n.to_numpy()[samples].sum(1)
            rows.append(dict(model=k,n=len(d),games=len(g),delta_log_loss=dif.mean(),ci_low=np.quantile(means,.025),ci_high=np.quantile(means,.975),scope='paired game bootstrap only; cross-game player dependence not recalibrated'))
    pd.DataFrame(rows).to_csv(out/'matched_loss_intervals.csv',index=False,mode='x')
    # Lightweight stress check for the conservative three-axis variance on independent synthetic draws.
    sim=[]
    for effect in [0,.04]:
        rng=np.random.default_rng([2086,int(effect*1000)])
        for rep in range(400):
            g=np.repeat(np.arange(60),16);u=rng.integers(80,size=len(g));v=rng.integers(120,size=len(g))
            groups=pd.DataFrame(dict(game_pk=g,pitcher_start=u,batter_start=v))
            hist=rng.normal(size=len(g))+.22*rng.normal(size=80)[u]
            outcome=effect*hist+rng.normal(size=len(g))+.30*rng.normal(size=60)[g]+.30*rng.normal(size=80)[u]+.20*rng.normal(size=120)[v]
            hist-=hist.mean();outcome-=outcome.mean()
            beta=np.dot(hist,outcome)/np.dot(hist,hist)
            se=clustered(hist*(outcome-beta*hist)/np.dot(hist,hist),groups)
            sim.append(dict(truth=effect,rep=rep,estimate=beta,reject=abs(beta)>1.96*se,covered=abs(beta-effect)<=1.96*se))
    pd.DataFrame(sim).to_csv(out/'synthetic_cluster_check.csv',index=False,mode='x')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);make(p.parse_args().out)
