"""Render the 14 registered figures and consolidate hypothesis / QA tables."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from phase_kn3_data import K2, save


def render(out):
    directory=out/'figures'
    directory.mkdir()
    def read(name):
        return pd.read_csv(out/(name+'.csv'))
    def plot(name,title,xlabel,ylabel,draw):
        fig,ax=plt.subplots(figsize=(9,5),layout='constrained')
        draw(ax)
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
        ax.grid(alpha=.18)
        fig.savefig(directory/(name+'.png'),dpi=160)
        plt.close(fig)
    clock=read('clock_opportunities')
    effect=read('effect_estimates')
    model=read('prediction_differences')
    previous=read('kn2_flow').query('h==1')
    records=read('reach_probability_histogram')
    reliable=read('reliability')
    surprise=read('surprise_distribution')
    shifts=read('pitcher_change_descriptives')
    def number_bars(ax,values,labels):
        bars=ax.barh(labels,values,color='#386F8D')
        ax.bar_label(bars,fmt='%.0f',padding=4)
        ax.set_xlim(0,max(values)*1.15)
        ax.invert_yaxis()
    plot('01_kn2_attrition','K-N2 h1 sequential filter (evaluation B3–B5)','PA origins','Stage',
         lambda ax:number_bars(ax,previous.n,previous.stage.str.replace('_',' ')))
    plot('02_clock_eligible','Recorded h1 results plus complete 5-PA history, by clock','PA origins','Clock',
         lambda ax:number_bars(ax,clock.query('h==1').complete_five,clock.query('h==1').clock))
    def hist(ax):
        for label,group in records.groupby('success'):
            v=group.groupby('low').n.sum()
            ax.step(v.index+.0125,v.values,where='mid',label='Reach' if label else 'No reach')
        ax.axvline(.25,color='grey',ls=':')
        ax.legend()
    plot('03_prior_probability','Prior reach probability, B3–B5 (N=63,008)','Probability','PA',hist)
    def rel(ax):
        groups=reliable.query("dimension=='overall'")
        for name in ('reach','strikeout','scored','first_swing'):
            x=groups[groups.target.eq(name)]
            ax.plot(x.expected,x.actual,'o-',label=f'{name} (n={x.n.sum():,})',ms=3)
        ax.plot([0,1],[0,1],'--',color='grey')
        ax.legend()
    plot('04_reliability','Forward validation within the 2026 training partition','Mean predicted','Observed rate',rel)
    def unexp(ax):
        selected=surprise.query("dimension=='overall'").dropna(subset=['mean'])
        for label,g in selected.groupby('success'):
            ax.scatter(g['mean'],g['n'],label='Reach' if label else 'No reach')
        ax.legend()
        ax.set_yscale('log')
    plot('05_surprise_distribution','Observed reach minus ex ante probability, by probability bands','Mean U in band','PA (log scale)',unexp)
    def dot_intervals(ax,data,metric='effect_pp',lower='ci_low_pp',upper='ci_high_pp'):
        data=data.dropna(subset=[metric,lower,upper]).reset_index(drop=True)
        ax.axvline(0,color='grey',ls='--')
        if not data.empty:
            point=data[metric]
            ax.errorbar(point,range(len(data)),xerr=[point-data[lower],data[upper]-point],fmt='o',color='#2B6988')
            ax.set_yticks(range(len(data)),[f'{s} (n={int(n):,})' for s,n in zip(data.spec,data.n)],fontsize=8)
            ax.invert_yaxis()
    displayed=model[model.endpoint.eq('reach')&model.model.eq('M4')&model.clock.isin(['T01','T02','T03'])]
    plot('06_history_model_comparison','M4 vs M2, identical rows within each displayed comparison','Δ Log Loss (95% game bootstrap CI)','Comparison',
         lambda ax:dot_intervals(ax,displayed,'delta','ci_low','ci_high'))
    ids=['self_batter-reach','teammate-reach','self_pitcher-reach','defense_to_offense-reach','offense_to_defense-reach','opponent_to_offense-reach']
    plot('07_actor_relationships','Individual, team, and opponent transitions','Adjusted percentage points per +0.10 U (95% CI)','',
         lambda ax:dot_intervals(ax,effect[effect.spec.isin(ids)]))
    ids=['self_batter-first_swing','teammate-first_swing','self_pitcher-first_ff','self_pitcher-zone_rate','defense_to_offense-first_swing']
    plot('08_behavior','Swing and pitching behavior, on eligible recorded outcomes','Percentage points per +0.10 U (95% CI)','',
         lambda ax:dot_intervals(ax,effect[effect.spec.isin(ids)]))
    plot('09_behavior_results','Two successive reaches vs one, exact post-state support','Difference in percentage points (95% CI)','',
         lambda ax:dot_intervals(ax,effect[effect.spec.str.startswith('repeat-T03')]))
    plot('10_half_switch','Same-team/other-team after an observed side switch','Percentage points per +0.10 U (95% CI)','',
         lambda ax:dot_intervals(ax,effect[effect.spec.str.contains('offense_to_defense|defense_to_offense|opponent_to_offense')]))
    def switch_plot(ax):
        for name,t in shifts.query("endpoint=='reach'").groupby('group'):
            ax.plot(t.step,t['mean']*100,'o-',label=name)
            for row in t.itertuples():
                ax.annotate(f'{row.n:,}',(row.step,row.mean*100),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8)
        ax.axvline(0,ls=':',color='gray')
        ax.legend()
    plot('11_pitching_change','Observed change vs continued pitching, descriptive counts','Defensive-team PA relative to comparison PA','Reach allowed (%)',switch_plot)
    def rates(ax):
        for label,table in clock.groupby('clock'):
            ax.plot(table.h,table.complete_five/table.origins*100,'o-',label=label)
        ax.legend(ncol=3)
        ax.set_xticks([1,3,5])
    plot('12_observation_retention','Usable outcomes with 5 known history events / all eligible origins','Opportunity on each clock','Percentage',rates)
    def horizon(ax):
        for i,name in enumerate(('T01','T02','T03','T05','T06')):
            sub=effect[effect.spec.str.match(f'^{name}-reach-h[135]$')].dropna(subset=['effect_pp'])
            if sub.empty:
                continue
            v=sub.effect_pp
            ax.errorbar(sub.h+(i-2)*.08,v,yerr=[v-sub.ci_low_pp,sub.ci_high_pp-v],fmt='o-',label=name)
        ax.axhline(0,ls=':',color='gray')
        ax.set_xticks([1,3,5])
        ax.legend()
    plot('13_horizon_effects','Fixed-origin reach results, separate risk sets by clock','Future opportunity','Percentage points per +0.10 U (95% CI)',horizon)
    def bars(ax):
        base=clock.query("clock=='T01'")
        ext=clock.query("clock=='T03'")
        for off,t,name in [(-.17,base,'K-N2 same half'),(.17,ext,'K-N3 offense across halves')]:
            positions=np.arange(3)+off
            b=ax.bar(positions,t.complete_five,width=.33,label=name)
            ax.bar_label(b,padding=3)
        ax.set_xticks(np.arange(3),[1,3,5])
        ax.legend()
    plot('14_kn2_kn3_comparison','The clocks describe different future opportunities','Future opportunity','PA with complete history and future outcome',bars)


def registries(repo,out):
    old=pd.read_csv(repo/K2/'supplement_d01/hypothesis_update.csv')
    tables=pd.read_csv(out/'all_comparisons.csv').set_index('spec')
    related={
        'HST-01':'T03-reach-h1','ACT-01-first_swing':'repeat-T03-first_swing','ACT-01-reach':'repeat-T03-reach',
        'A03':'repeat-T03-reach','D01':'repeat-T03-first_swing','D02':'self_pitcher-first_ff','D02-KN2':'self_pitcher-first_ff',
        'A05':'self_pitcher-reach','A06':'offense_to_defense-reach','TEAM-01':'T03-common-h5-minus-h1',
    }
    rows=[]
    def record(hid,comparison,prior,status):
        item=tables.loc[comparison] if comparison else {}
        return dict(id=hid,comparison=comparison,previous=prior,status=status,n=item.get('n'),q=item.get('q'),
                    estimate=item.get('delta') if item.get('kind')=='prediction' else item.get('effect_pp'),
                    ci_low=item.get('ci_low') if item.get('kind')=='prediction' else item.get('ci_low_pp'),
                    ci_high=item.get('ci_high') if item.get('kind')=='prediction' else item.get('ci_high_pp'),
                    independent_data_requirement=('投球の公式照合、球種・位置の同等性が必要' if any(t in (comparison or '') for t in ['swing','ff','zone','plate'])
                    else 'PAと公式交代・状態の定義および年度未使用性を確認'))
    for row in old.itertuples():
        spec=related.get(row.id)
        if row.id in ('HST-01','ACT-01-first_swing'):
            status='第一候補・別年度支持の事前監査後'
        elif row.id in ('A05','A06','D02','D02-KN2'):
            status='条件付き確認・元の仕様と同一ではない'
        elif str(row.id).startswith('DISC'):
            status='保留・独立条件未成立'
        else:
            status='補助候補' if spec else '既存採否を維持・K-N3で同一定義未比較'
        rows.append(record(row.id,spec,row.kn2_status,status))
    for identity,spec in [('KN3-T02','extended_full-T02-reach-h1-M4'),('KN3-T03-TIME','T03-common-h5-minus-h1'),
                          ('KN3-BATTER','self_batter-first_swing'),('KN3-PITCHER','self_pitcher-zone_rate'),
                          ('KN3-OFF-DEF','offense_to_defense-reach'),('KN3-DEF-OFF','defense_to_offense-reach'),
                          ('KN3-RELIEF','official-change-all-reach'),('KN3-LOWP','lowprob-T03-first_swing')]:
        rows.append(record(identity,spec,'新規または拡張時計','探索候補' if identity!='KN3-LOWP' else '保留候補・支持と較正の精査'))
    save(out,'hypothesis_update',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    render(args.out)
    registries(args.repo,args.out)
