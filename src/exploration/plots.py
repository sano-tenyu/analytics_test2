"""Research plots generated from training observations only."""
from pathlib import Path
import numpy as np
import pandas as pd
import os,tempfile
os.environ.setdefault('MPLCONFIGDIR',str(Path(tempfile.gettempdir())/'mlb_phase_f_plot_cache'))
os.environ.setdefault('XDG_CACHE_HOME',str(Path(tempfile.gettempdir())/'mlb_phase_f_plot_cache/xdg'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def generate_figures(output,p,cases,u,ad,primary,horizon):
    root=output/'figures'
    for name in ['overall_eda','hypotheses','adjusted_comparisons','horizon','games']:(root/name).mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
    def save(fig,folder,name):
        fig.savefig(root/folder/(name+'.svg'),bbox_inches='tight');fig.savefig(root/folder/(name+'.png'),dpi=150,bbox_inches='tight');plt.close(fig)
    for col in ['inning','margin','batting_we_before','li_before','re24','reached_last_3pa','reached_last_5pa','team_consecutive_reached']:
        fig,ax=plt.subplots(figsize=(7,4));x=p.loc[p.core,col].dropna()
        if x.nunique()<30:x.value_counts().sort_index().plot.bar(ax=ax,color='#1b7880')
        else:ax.hist(x,bins=40,color='#1b7880')
        ax.set(xlabel=col,ylabel='Training PA count',title='Training core | '+col);save(fig,'overall_eda',col)
    baseline=pd.read_csv(output/'f_baseline_summary.csv')
    counts=baseline[baseline.population.eq('train_halves')&baseline.indicator.str.startswith('runs=')].copy()
    counts['runs']=counts.indicator.str.split('=').str[-1].astype(float)
    fig,ax=plt.subplots(figsize=(7,4));ax.bar(counts.runs,counts.value,color='#147c85');ax.set(xlabel='Runs in half-inning',ylabel='Training half-inning count');save(fig,'overall_eda','half_inning_runs')
    fig,ax=plt.subplots(figsize=(7,4))
    p[p.core].groupby('side')[['Y_current_pa_hit','Y_current_pa_strikeout','Y_current_pa_walk']].mean().plot.bar(ax=ax)
    ax.set(ylabel='Completed PA rate',title='Training outcomes by batting side');save(fig,'overall_eda','outcomes_by_side')
    for n,c in sorted(cases.items()):
        raw=u[u.hypothesis_id.eq(n)].iloc[0];adjust=primary[primary.hypothesis_id.eq(n)].iloc[0]
        fig,axes=plt.subplots(1,2,figsize=(12,4));fig.subplots_adjust(wspace=.55)
        axes[0].bar(['A','B'],[raw.get('mean_A',np.nan),raw.get('mean_B',np.nan)],color=['#147c85','#b87037'])
        axes[0].set(ylabel=c.outcome_unit,title='Group means | unadjusted')
        for i,(name,row) in enumerate([('unadjusted',raw),('adjusted',adjust)]):
            if pd.notna(row.effect):axes[1].errorbar(row.effect,i,xerr=[[max(0,row.effect-row.ci_low)],[max(0,row.ci_high-row.effect)]],fmt='o',color=['#8f9da5','#147c85'][i],capsize=3)
        axes[1].axvline(0,color='gray',lw=.8);axes[1].set(yticks=[0,1],yticklabels=['unadjusted','S adjusted'],xlabel='A minus B ('+c.outcome_unit+')')
        fig.suptitle(f'H{n:02d} | A/B before {int(raw.n_A_before)}/{int(raw.n_B_before)}; after {int(adjust.n_A)}/{int(adjust.n_B)} | '+str(adjust.status));save(fig,'hypotheses',f'H{n:02d}')
    for unit in ['probability','runs','count']:
        ids=[n for n,c in cases.items() if c.outcome_unit==unit];f=primary[primary.hypothesis_id.isin(ids)].sort_values('hypothesis_id')
        fig,ax=plt.subplots(figsize=(8,max(3,len(f)*.31)))
        for i,row in enumerate(f.itertuples()):
            if pd.notna(row.effect):ax.errorbar(row.effect,i,xerr=[[max(0,row.effect-row.ci_low)],[max(0,row.ci_high-row.effect)]],fmt='o',color='#147c85',capsize=2)
            else:ax.text(0,i,'unavailable',color='#777',va='center',fontsize=8)
        ax.axvline(0,color='#888',lw=.8);ax.set(yticks=np.arange(len(f)),yticklabels=['H'+str(x) for x in f.hypothesis_id],xlabel='Adjusted A minus B ('+unit+')',title='Training comparisons | game-cluster 95% CI');save(fig,'hypotheses','forest_'+unit)
    diag=pd.read_csv(output/'f_hypothesis_balance_diagnostics.csv')
    for n in [20,23,27,30,36]:
        f=diag[diag.hypothesis_id.eq(n)&diag.method.eq('standardized')].dropna(subset=['SMD_after']).head(20)
        if not len(f):continue
        fig,ax=plt.subplots(figsize=(8,max(3,len(f)*.24)));ax.scatter(f.SMD_before.abs(),np.arange(len(f)),label='before',color='#b87037');ax.scatter(f.SMD_after.abs(),np.arange(len(f)),label='weighted',color='#147c85');ax.axvline(.1,color='#888',ls='--',lw=.8);ax.set(yticks=np.arange(len(f)),yticklabels=f.covariate,xlabel='Absolute standardized mean difference',title='H'+str(n)+' balance');ax.legend();save(fig,'adjusted_comparisons','balance_H'+str(n))
    from comparison import compare
    for n in [20,27]:
        original=cases[n].data.dropna(subset=['exposure','outcome']).copy()
        _,matched,_=compare(original,['inning','side','margin','outs','base'],'standardized')
        if matched.empty:continue
        fig,axes=plt.subplots(1,3,figsize=(12,3.5))
        for ax,column in zip(axes,['margin','we_bin','pitcher_pitch_count_before']):
            if column not in matched:continue
            edges=np.linspace(original[column].min(),original[column].max()+1e-6,14)
            for group,color in [(1,'#147c85'),(0,'#b87037')]:
                before=original[original.exposure.eq(group)]
                after=matched[matched.exposure.eq(group)]
                ax.hist(before[column],bins=edges,density=True,histtype='step',ls='--',color=color,label=f'{group} before')
                ax.hist(after[column],bins=edges,weights=after._weight,density=True,histtype='step',color=color,label=f'{group} weighted')
            ax.set(xlabel=column,ylabel='Density')
        axes[-1].legend(fontsize=8);fig.suptitle('H'+str(n)+' | before and standardized distributions');save(fig,'adjusted_comparisons','distributions_H'+str(n))
    for history,f in horizon[horizon.cohort.eq('common_five_PA')&horizon.outcome.eq('reached')].groupby('history'):
        fig,ax=plt.subplots(figsize=(7,4));ax.errorbar(f.horizon,f.effect,yerr=[f.effect-f.ci_low,f.ci_high-f.effect],fmt='o-',capsize=3,color='#147c85');ax.axhline(0,color='#888',lw=.8);ax.set(xticks=range(1,6),xlabel='Future PA horizon (fixed starting PA)',ylabel='Adjusted reach probability difference',title=history+' | same five-PA-complete cohort');save(fig,'horizon',history)
    for (history,outcome),f in horizon[horizon.cohort.eq('common_five_PA')&horizon.outcome.isin(['reached','runs_attached'])].groupby(['history','outcome']):
        fig,ax=plt.subplots(figsize=(7,4));ax.plot(f.horizon,f.mean_A,'o-',label='exposed',color='#147c85');ax.plot(f.horizon,f.mean_B,'s--',label='other histories',color='#b87037');ax.set(xticks=range(1,6),xlabel='Future PA from fixed anchor',ylabel='Mean '+outcome,title=history+' | common five-PA cohort');ax.legend();save(fig,'horizon',history+'_'+outcome+'_means')
    selected=[823244]
    # Training examples only, selected using the already explored training data.
    final=p.groupby('game_pk').tail(1)
    for mask in [(final.home_score_after-final.away_score_after).abs().eq(1),(final.home_score_after-final.away_score_after).abs().ge(10)]:
        if mask.any():selected.append(int(final.loc[mask,'game_pk'].iloc[0]))
    for game in dict.fromkeys(selected):
        f=p[p.game_pk.eq(game)].sort_values('at_bat_number')
        if not len(f):continue
        f=f.copy();f['home_wpa']=f.wpa_batting*np.where(f.home.eq(1),1,-1)
        fig,axes=plt.subplots(8,1,figsize=(13,13),sharex=True)
        axes[0].plot(f.at_bat_number,f.home_score_before,label='home',color='#147c85');axes[0].plot(f.at_bat_number,f.away_score_before,label='away',color='#b87037');axes[0].set_ylabel('Pre-PA score');axes[0].legend(loc='upper left',fontsize=8)
        series=[('home_we_before','Home WE'),('home_wpa','Home WPA'),('re_before','Batting RE'),('re24','Batting RE24'),('li_before','Estimated LI'),('team_consecutive_reached','Prior consecutive reach'),('reached_last_3pa','Prior three PA reached')]
        for ax,(c,label) in zip(axes[1:],series):
            ax.plot(f.at_bat_number,f[c],marker='.',lw=.8,color='#147c85');ax.set_ylabel(label)
            for x in f[f.half_inning_index.ne(f.half_inning_index.shift())].at_bat_number:ax.axvline(x,color='#ddd',lw=.6)
            if c=='li_before':ax.axhline(1,color='#b87037',lw=.8)
        for row in f[f.Y_current_pa_runs_attached.gt(0)].itertuples():axes[1].annotate('+'+str(int(row.Y_current_pa_runs_attached)),(row.at_bat_number,row.home_we_before),fontsize=8)
        axes[-1].set_xlabel('Observed PA in game order');fig.suptitle('Training game '+str(game)+' | inning boundaries and attached scoring');fig.tight_layout();save(fig,'games','game_'+str(game))
