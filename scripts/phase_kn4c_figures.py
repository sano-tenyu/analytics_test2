"""Plot aggregate evidence without sharing individual outcomes."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def render(out):
    destination=out/'figures'; destination.mkdir()
    def read(name):
        return pd.read_csv(out/(name+'.csv'))
    def render_one(i,title,xlabel,ylabel,draw):
        fig,ax=plt.subplots(figsize=(9,5),layout='constrained')
        ax.grid(alpha=.18)
        draw(ax)
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
        fig.savefig(destination/(f'{i:02}.png'),dpi=160)
        plt.close(fig)
    def forest(ax,data):
        ax.axvline(0,color='gray',ls=':')
        labels=[]
        for i,r in enumerate(data.itertuples(index=False)):
            good=np.isfinite(r.effect) and np.isfinite(r.ci_low) and np.isfinite(r.ci_high)
            labels.append(r.label+(' [held]' if not good else ''))
            if good:
                ax.errorbar(r.effect,i,xerr=[[r.effect-r.ci_low],[r.ci_high-r.effect]],fmt='o',color='#235F81')
        ax.set_yticks(range(len(labels)),labels,fontsize=8)
        ax.invert_yaxis()
    issue=read('audit_issue_resolution')
    ranks={'resolved':2,'partial':1,'unresolved':0}
    colors={'resolved':'#1C6385','partial':'#A57836','unresolved':'#815C75'}
    def status(ax):
        ax.bar(issue.id,issue.status.map(ranks)+.6,color=issue.status.map(colors))
        ax.set_xticks(range(len(issue)),issue.id,rotation=50)
        ax.set_yticks([.6,1.6,2.6],['Unresolved','Partial','Resolved'])
    render_one(1,'Resolution of Q01–Q21 (third-party re-audit pending)','Issue','',status)
    balance=read('covariate_balance_corrected')
    def balanced(ax):
        ax.scatter(balance.raw_smd,balance.weighted_smd,s=18)
        ax.axhline(.1,ls=':',color='gray');ax.axhline(-.1,ls=':',color='gray')
    render_one(2,'Primary six risk sets (66 measured covariate checks)','Before weighting SMD','After weighting SMD',balanced)
    h=read('surprise_missing_distribution')
    render_one(3,'Defense U by fraction of missing history','Fraction missing in half (band)','Average U',
          lambda ax:ax.plot(h.hist_bin,h.u,'o-'))
    overlap=read('surprise_overlap').query("group in ['common','K-N3 only','K-N4 only']")
    render_one(4,'K-N3 and K-N4 first-swing eligible origin overlap','Pre-support population','Origins',
          lambda ax:ax.bar(overlap.group,overlap.n))
    before=read('before_after_comparisons')
    choose=before[before.reason.isin(['known_all_actual-first_swing','ordinary_outcome_adjustment-first_swing',
                'same observations, saved code and q','full_official_strict'])].copy()
    dual=[]
    for row in choose.itertuples():
        for suffix in ('before','after'):
            if row.reason=='same observations, saved code and q' and 'reach' in row.spec_before:
                continue
            dual.append(dict(label=f'{suffix} {row.spec_after}',effect=getattr(row,'effect_'+suffix),
                                 ci_low=getattr(row,'ci_low_'+suffix),ci_high=getattr(row,'ci_high_'+suffix)))
    render_one(5,'Historical and corrected exposures / measurement rules','pp per source contrast; 95% CI','',
          lambda ax:forest(ax,pd.DataFrame(dual)))
    sim=read('synthetic_calibration_corrected')
    base=sim.query("step==0 and endpoint==0 and input_effect==0 and sample_n==1600")
    def fwer(ax):
        for name,g in base.groupby('method'):
            ax.plot(g.scenario,g.wilson_fwer_upper,'o',label=name)
        ax.axhline(.07,color='gray',ls=':')
        ax.tick_params(axis='x',labelrotation=45)
        ax.legend()
    render_one(6,'Family false-positive Wilson upper bound (including failures)','Null stress scenario','Upper 95% bound',fwer)
    pick=sim.query("step==0 and endpoint==0 and scenario in ['continuous_supported','long_persistence'] and method=='additive'")
    def power(ax):
        for label,g in pick.groupby(['scenario','sample_n']):
            g=g.sort_values('input_effect');ax.plot(100*g.input_effect,g.holm_all,'o-',label=str(label))
        ax.axhline(.8,color='gray',ls=':');ax.legend()
    render_one(7,'Empirical Holm power in fixed designs','True difference (pp per 0.10 U for continuous)','Power (all repeats)',power)
    render_one(8,'Normal approximation versus empirical family power','Approximate power','Empirical power',
          lambda ax:(ax.scatter(pick.modeled_power_at_nominal,pick.holm_all),ax.plot([0,1],[0,1],':',color='gray')))
    clocks=read('persistence_by_clock').query("origin_population=='all observed at h' and endpoint=='reach'")
    def follow(ax):
        for group,q in clocks.groupby(['origin_id','clock']):
            ax.plot(q.h,q.result_observed/q.eligible,'o-',label=f'{group[0]} {group[1]}')
        ax.legend(fontsize=7,ncol=2)
    render_one(9,'Separate fixed-origin clocks and reach outcomes','Horizon on the labeled clock','Observed / eligible',follow)
    power_rows=read('sample_size_corrected').query("family==6 and variance_ratio==1 and spec=='escape-A-h1-first_swing' and variant=='legacy_replay'")
    def numbers(ax):
        for y,q in power_rows.groupby('yield_ratio'):
            ax.plot(q.target,q.equivalent_games,'o-',label=f'yield {y}')
        ax.legend()
    render_one(10,'Analytic sample sensitivity only (old binary definition)','Target difference (pp)','Equivalent games',numbers)
    d=pd.DataFrame([{'label':'Codex old: clean three up/down (n=8,397)','effect':-2.973,'ci_low':-6.401,'ci_high':.455},
                    {'label':'Gemini: no RISP zero-run (n=16,712)','effect':-2.190,'ci_low':-3.552,'ci_high':-.490},
                    {'label':'Codex strict full official inventory (n=0)','effect':np.nan,'ci_low':np.nan,'ci_high':np.nan}])
    render_one(11,'Different comparators on overlapping 2026 training data','First-swing difference (pp, 95% CI)','',lambda ax:forest(ax,d))
    n=read('corrected_comparisons')
    d=n[n.spec.isin(['known_all_actual-first_swing','known_all_actual-reach'])&n.inference.eq('additive')].copy()
    d['label']=d.spec
    render_one(12,'All PA history observed with within-cell support','pp per +0.10 defending U','',lambda ax:forest(ax,d))
    cand=read('unified_confirmation_candidates')
    render_one(13,'Confirmation candidates: preparation B, opening C','Gate category','Number of candidates',
          lambda ax:ax.bar(['Prepare conditionally','Opening blocked'],[cand.preparation.eq('B').sum(),cand.opening.eq('C').sum()]))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    render(p.parse_args().out)
