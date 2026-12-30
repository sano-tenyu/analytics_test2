"""Create registered K-N4 summary tables and figures from sealed outputs."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from phase_kn3_data import save

EVENTS=[
 ('E01','単打／長打／本塁打','PA terminal H2','PA/h1','A01-derived','same half next batter'),
 ('E02','四球・死球','PA terminal H2','PA/h1','inventory','classifiable PA'),
 ('E03','連続出塁・連続凡退・三振','PA sequence','same half','A05-derived','adjacent number and eligibility'),
 ('E04','先制・同点・勝ち越し・逆転・追加点','half/PA score','half or PA','support/concede','offensive scoreboard orientation'),
 ('E05','二死得点・大量得点','PA/half score','PA or half','inventory','score agreement'),
 ('E06','得点圏成功・失敗・残塁・無得点','PA and official event states','half','escape','confirmed states + PA bounds'),
 ('E07','三者凡退・三者連続三振','half terminal states','half','escape control','no recorded runners + 3 verified PA rows'),
 ('E08','併殺・奪三振での脱出','PA terminal and official states','half','escape subtypes','three outs and no score'),
 ('E09','満塁／二死満塁の無失点','official states','half','escape subtypes','bases encoded 111, terminal 3'),
 ('E10','失策・四死球による失敗','official event/PA','PA','inventory','no causal attribution'),
 ('E11','同点・勝ち越し・逆転を許す／連続失点','confirmed state + runs','PA','concede','PA continuity and pure actors'),
 ('E12','投手交代','K-N3 official ledger','T07','K-N3 and KN4 sensitivity','pitcher IDs rather than strings'),
]
ROUTES=[
 ('KN4-P01','投手本人→同一投手','concede-A-h1-zone_rate','concede-A-h1-reach','同一登板・隣接の観測可能PA'),
 ('KN4-P02','打者本人→本人','P02-self-previous-reach-first-swing',None,'同一試合の次本人打席'),
 ('KN4-P03','打者→後続味方打者','A01-derived-HR-following-first-swing',None,'本塁打と他の得点打席'),
 ('KN4-P04','味方打線→味方投手','support-A-h1-zone_rate','support-A-h1-reach','攻守を交代して同一投手'),
 ('KN4-P05','味方守備→次攻撃','escape-A-h1-first_swing','escape-A-h1-reach','次半回に打席を観測'),
 ('KN4-P06','前任→後任投手','concede-new_pitcher-zone_rate','concede-new_pitcher-reach','IDが変わった枝。公式照合を本比較と分ける'),
 ('KN4-P07','相手打線→自チーム投手','concede-A-h1-zone_rate','concede-A-h1-reach','P01と同じPAの別記述'),
 ('KN4-P08','相手守備→自チーム打線',None,None,'守備への直接関与を追えるリンクが不足。P03を代用しない'),
 ('KN4-P09','同チームの次攻守','escape-A-h1-first_swing','escape-A-h1-half_scored','P05のチーム結果枝'),
 ('KN4-P10','一方の出来事→相手','concede-B-h1-zone_rate','concede-B-h1-reach','相手の得点後。同じイベントを別の証拠に数えない'),
]


def extra(out):
    x=pd.read_csv(out/'all_comparisons.csv')
    save(out,'event_definitions',pd.DataFrame(EVENTS,columns=['event_id','label','source','clock','kn4_analysis','eligibility']))
    spills=[]
    for code,label,action,result,notes in ROUTES:
        row=dict(route=code,label=label,timing_and_scope=notes)
        for k,spec in [('action',action),('outcome',result)]:
            d=x[x.spec.eq(spec)]
            if spec and not d.empty:
                for col in ('spec','effect','ci_low','ci_high','n','q','ess_E','ess_C','status'):
                    row[f'{k}_{col}']=d.iloc[0].get(col)
            else:
                row[f'{k}_status']='unavailable'
        spills.append(row)
    save(out,'spillover_routes',spills)
    separation=[]
    for ev,action in [('support','zone_rate'),('escape','first_swing'),('concede','zone_rate')]:
        p=x.set_index('spec')
        a=p.loc[f'{ev}-A-h1-{action}']; r=p.loc[f'{ev}-A-h1-reach']
        cls=lambda z:'hold' if z.status!='estimated' or pd.isna(z.q) else 'exploratory association' if z.q<.05 else 'uncertain'
        separation.append(dict(event=ev,action=action,action_state=cls(a),action_n=a.n,action_q=a.q,
             result='reach',result_state=cls(r),result_n=r.n,result_q=r.q,
             classification=5 if 'hold' in (cls(a),cls(r)) else 1 if (cls(a)==cls(r)=='exploratory association') else
             2 if cls(a)=='exploratory association' else 3 if cls(r)=='exploratory association' else 4))
    save(out,'action_outcome_comparison',separation)
    a=x.reindex(columns=['spec','effect','ci_low','ci_high','mde80','ess_E','ess_C','units','status']).copy()
    for margin in [1,2,3,5]:
        a[f'within_{margin}_pp']=a.units.eq('pp')&a.ci_low.gt(-margin)&a.ci_high.lt(margin)
        a[f'ratio_needed_if_same_yield_and_cluster_{margin}_pp']=(a.mde80/margin)**2
    save(out,'minimum_detectable_difference',a)
    save(out,'confirmation_candidates',[
        dict(id='KN4-ESCAPE',priority='first candidate',exposure='zero-run RISP escape vs clean three-up/three-down',
             actor='first hitter of former defending team',primary='first physical pitch swing',secondary='reach/team next-half scoring',
             clock='one side change, h1',gate='official first physical pitch plus prior half all states; >=5 arms per stratum; both ESS>=50; fresh-year sample planned at 1,2,3,5 pp'),
        dict(id='KN3-DEF-OFF',priority='distinct related contrast',exposure='5 prior defense PAs average U (not the same as RISP escape)',
             actor='former defending team first hitter',primary='swing',secondary='reach',clock='next half h1',
             gate='forward calibrated low tail, signed history, no double counting, pitch reconstruction'),
        dict(id='KN4-SUPPORT',priority='conditional',exposure='at least 1 immediate half run vs 0',actor='same continuing pitcher',
             primary='Zone rate',secondary='reach allowed',clock='first observed PA in next defense',gate='requires comparable pitch tracking and fatigue/role support'),
        dict(id='KN4-CONCEDE',priority='conditional',exposure='run from margin abs<=1 vs no run at same post state',
             actor='same pitcher',primary='Zone rate',secondary='reach allowed',clock='T01 next PA',
             gate='PA/PA event scoring and continuing pitcher; causal selection unresolved; retrospective result-only variant separate'),
    ])
    save(out,'unresolved',[
        dict(issue='Full independent physical pitch logs, defensive direct participation/DH',affected='escape, first-swing, mirror routes',status='missing independent verification'),
        dict(issue='WE/WPA/RE/RE24/LI lineage; objective rest timestamps',affected='importance/quality/behavior',status='not included'),
        dict(issue='Known pre-decision lineup and catcher target',affected='pitch selection, forward validation, psychology',status='not identifiable here'),
        dict(issue='Same-game return, team/coach and conditioning on continuation',affected='support/concede/intervention',status='observational selection'),
        dict(issue='Rare support, historical pitch-code alignment',affected='confirmation admission',status='held pending independent QA'),
    ])


def render(out):
    figures=out/'figures'; figures.mkdir()
    x=pd.read_csv(out/'all_comparisons.csv')
    volume=pd.read_csv(out/'event_counts.csv')
    threshold=pd.read_csv(out/'pending_hypotheses.csv')
    trend=pd.read_csv(out/'pitcher_pre_post.csv')
    candidate=pd.read_csv(out/'condition_discovery.csv')
    frozen=pd.read_csv(out/'internal_evaluation.csv')
    legacy=pd.read_csv(out/'kn3_direction_replay.csv')
    def plot(n,title,xlabel,ylabel,callback):
        fig,ax=plt.subplots(figsize=(9,5.2),layout='constrained')
        ax.grid(alpha=.18)
        callback(ax)
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
        fig.savefig(figures/n,dpi=155)
        plt.close(fig)
    def count(ax,labels,values):
        b=ax.barh(labels,values,color='#4C7C9B')
        ax.bar_label(b,padding=3,fmt='%.0f')
        ax.set_xlim(0,max(values)*1.20)
        ax.invert_yaxis()
    def forest(ax,items):
        data=items.reset_index(drop=True)
        ax.axvline(0,ls=':',color='gray')
        missing=0
        for i,r in data.iterrows():
            label=str(r.spec)+'  n='+str(int(r.n)) if pd.notna(r.get('n')) else str(r.spec)
            has=pd.notna(r.get('effect')) and pd.notna(r.get('ci_low')) and pd.notna(r.get('ci_high'))
            if has:
                ax.errorbar(r.effect,i,xerr=[[r.effect-r.ci_low],[r.ci_high-r.effect]],fmt='o',color='#225F81')
            else:
                label+='  [hold]'
                missing+=1
            data.loc[i,'label']=label
        if not data.empty:
            ax.set_yticks(range(len(data)),data.label,fontsize=8)
            ax.set_ylim(-.6,len(data)-.4)
            ax.invert_yaxis()
    def names(ax,specs):
        forest(ax,x[x.spec.isin(specs)])
    def effort(ax):
        t=x[x.family.eq('primary')]
        y=np.arange(len(t))
        ax.barh(y-.16,t.E,height=.33,label='E supported',color='#155B8A')
        ax.barh(y+.16,t.C,height=.33,label='C supported',color='#9BC0D0')
        ax.scatter(t.ess_E,y-.16,color='#B63335',label='Arm ESS')
        ax.scatter(t.ess_C,y+.16,color='#B63335')
        ax.set_yticks(y,t.spec,fontsize=8)
        ax.legend()
    def steps(ax,event,endpoint):
        for arm,g in trend.query('event==@event and endpoint==@endpoint').groupby('arm'):
            ax.plot(g.step,100*g['mean'],'o-',label='Exposure' if arm else 'Control')
            for r in g.itertuples():
                ax.annotate(str(r.n),(r.step,r.mean*100),xytext=(0,6),textcoords='offset points',fontsize=7,ha='center')
        ax.axvline(0,ls=':',color='gray')
        ax.legend()
    urgent=threshold[~threshold.hypothesis_id.str.startswith('KN4-')].feasibility.value_counts()
    plot('01_pending.png','Prespecified pending hypotheses','Hypotheses','Feasibility class',lambda ax:count(ax,urgent.index,urgent.values))
    plot('02_events.png','Event counts across development games','Recorded opportunities','Event',lambda ax:count(ax,volume.event,volume.n))
    plot('03_support.png','Primary comparisons: nominal support vs effective size','Eligible supported rows and ESS','',effort)
    for j,event,endpoint,words in [
        (4,'support','zone_rate','Run support: pitcher behavior'),(5,'support','reach','Run support: results'),
        (6,'escape','first_swing','RISP escape: hitter behavior'),(7,'escape','reach','RISP escape: offensive results')]:
        ids=[f'{event}-A-h1-{endpoint}',f'{event}-B-h1-{endpoint}',f'{event}-A-h1-adjusted-{endpoint}']
        if j==7: ids.extend(['escape-A-h1-half_scored','escape-loaded_vs_clean-half_scored'])
        if j==4: ids.extend(['support-A-h1-first_strike','support-A-h1-ball_rate'])
        plot(f'{j:02d}_{event}_{endpoint}.png',words,'Risk/rate difference, percentage points (95% CI)','',lambda ax,ids=ids:names(ax,ids))
    plot('08_concede_behavior.png','Close-game conceding: descriptive trajectory','PA offset; 0 = first next PA','Zone rate (%)',
         lambda ax:steps(ax,'concede','zone_rate'))
    plot('09_concede_result.png','Close-game conceding: descriptive trajectory','PA offset; 0 = first next PA','Reach allowed (%)',
         lambda ax:steps(ax,'concede','reach'))
    pack=lambda key: x[x.spec.str.contains(key,regex=True)&x.endpoint.isin(['zone_rate','first_swing'])]
    plot('10_surprise.png','Continuous surprise / run residual','Points per +0.10 in corresponding units','',
         lambda ax:forest(ax,pack('dose-surprise-all')))
    plot('11_importance_proxy.png','Late and close: operational importance proxy','Points per +0.10 surprise','',
         lambda ax:forest(ax,pack('dose-surprise-(?:high_proxy|other_proxy)')))
    plot('12_asymmetry.png','Positive and negative surprise tails estimated separately','Points per +0.10 surprise','',
         lambda ax:forest(ax,pack('dose-surprise-(?:success|failure)')))
    routes=pd.read_csv(out/'spillover_routes.csv')
    def route_plot(ax):
        for i,r in routes.iterrows():
            y=x[x.spec.eq(r.action_spec)] if pd.notna(r.action_spec) else x.iloc[:0]
            for _,q in y.iterrows():
                if pd.notna(q.effect):
                    ax.errorbar(q.effect,i,xerr=[[q.effect-q.ci_low],[q.ci_high-q.effect]],fmt='o',color='#245D86')
        ax.axvline(0,color='gray',ls=':')
        ax.set_yticks(range(len(routes)),routes.route,fontsize=8)
    plot('13_spillover.png','Actor-to-actor pathways, action endpoint; blanks indicate holds','Percentage points (95% CI)','Route',route_plot)
    def hplot(ax):
        for j,event in enumerate(('support','escape','concede')):
            e='first_swing' if event=='escape' else 'zone_rate'
            match=x[x.spec.isin(f'{event}-A-h{h}-{e}' for h in (1,2,3,5,10))].dropna(subset=['effect'])
            if len(match):
                h=match.spec.str.extract(r'-h(\d+)-')[0].astype(int)
                ax.errorbar(h+j*.06,match.effect,yerr=[match.effect-match.ci_low,match.ci_high-match.effect],fmt='o-',label=event)
        ax.axhline(0,color='gray',ls=':')
        ax.legend()
    plot('14_horizons.png','Fixed origin; h10 uses extended clock','Subsequent opportunity','Action contrast (pp, 95% CI)',hplot)
    plot('15_action_outcome.png','Primary behavior and result endpoints','Percentage points (95% CI)','',
         lambda ax:forest(ax,x[x.family.eq('primary')]))
    candidate=candidate.assign(spec=candidate.event+' '+candidate.condition,n=candidate.n_in+candidate.n_out)
    plot('16_discovery_conditions.png','Condition interactions in B3/B4, before B5','Percentage-point difference (95% CI)','',
         lambda ax:forest(ax,candidate))
    merged=frozen.rename(columns={'spec':'frozen_spec'}).copy()
    merged['spec']=merged['frozen_spec']+' (B5)'
    if not frozen.empty:
        picked=frozen[['event','condition']].merge(candidate,on=['event','condition'])
        picked['spec']=picked.spec+' (B3/B4)'
        merged=pd.concat([picked,merged],ignore_index=True)
    plot('17_internal_evaluation.png','Frozen interactions in B5 vs B3/B4','Difference (pp, 95% CI)','',lambda ax:forest(ax,merged))
    comp=legacy.rename(columns={'effect_pp':'effect','ci_low_pp':'ci_low','ci_high_pp':'ci_high'})
    comp['spec']='KN3 U: '+comp.spec
    kn4=x[x.spec.isin(['escape-A-h1-first_swing','escape-A-h1-reach'])]
    plot('18_kn3_kn4.png','Different exposures: continuous defense U vs RISP escape','Percentage points (95% CI)','',
         lambda ax:forest(ax,pd.concat([comp,kn4],ignore_index=True)))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    args=p.parse_args()
    extra(args.out)
    render(args.out)
