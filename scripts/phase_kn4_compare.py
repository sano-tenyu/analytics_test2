"""Secondary hypothesis replay, structured ledger, and matched-prediction benchmark."""
import numpy as np
import pandas as pd

from phase_kn2_models import calibration_summary, forward, metrics
from phase_kn3_data import save, target_index
from phase_kn3_models import paired_intervals
from phase_kn4_episodes import at, before, after, reference, comparison_frame
from phase_kn4_stats import CELLS, COVARIATES, exact

OLD='output/phase_k_review_1_8_20261225/hypothesis_master.csv'
FORMAL='output/phase_k_n0_formal_run01/'


def pending(f,half,variants,out):
    rows=[]
    i=target_index(f,'T01',1)
    origin=pd.Series(f.index,index=f.index)
    same_half=f.post_ok&i.notna()
    def contrast(name,y,arm,index,cond,state):
        x=reference(f,index)
        for c in CELLS:
            x[c]=state[c]
        x['exposure']=arm
        x['y']=at(f,index,y)
        r,_,_=exact(x[cond&f.block.ge(3)],diagnostics=False)
        rows.append(dict(spec=name,endpoint=y,method='exact common state',family='retained_hypotheses',units='pp',**r))
    # Same PA success with HR vs other scoring and equivalent post state.
    e=f.events.eq('home_run')
    p=f.runs.gt(0)&f.runs.notna()&f.eligible
    contrast('A01-derived-HR-following-first-swing','first_swing',e.astype(float),i,same_half&p,after(f,origin))
    # Original A05 requires official terminal-only +1. This derivative admits only boundary-contiguous records,
    # but keeps its distinct label because event-complete terminal attribution is not available uniformly.
    previous=target_index(f,'T01',-1)
    end=f.outs_after-f.outs_before
    O=f.events.isin(['field_out','strikeout','sac_fly','sac_bunt'])&end.eq(1)&f.eligible
    N=end.eq(0)&f.eligible
    F=f.copy()
    F['O']=O;F['N']=N
    o0=at(F,previous,'O').eq(True);n0=at(F,previous,'N').eq(True)
    same=((at(f,previous,'pitcher_stint').eq(f.pitcher_stint))&at(f,i,'pitcher_stint').eq(f.pitcher_stint)&
          at(f,previous,'outs_after').eq(f.outs_before))
    contrast('A05-derived-OO-vs-ON-NO','reach',(O&o0).astype(float),i,same_half&same&((O&o0)|(O&n0)|(N&o0)),after(f,origin))
    # Same batter comparison within game, a distinct exploratory axis.
    j=target_index(f,'T05',1)
    contrast('P02-self-previous-reach-first-swing','first_swing',f.reach,j,f.origin_ok&j.notna(),after(f,origin))
    first=f.loc[f.half_first]
    keys=pd.MultiIndex.from_frame(first[['game_pk','half_inning_index']])
    first_ref=pd.Series(first.index,index=keys)
    future= pd.MultiIndex.from_frame(half[['game_pk','half_inning_index']].assign(half_inning_index=half.half_inning_index+2)).map(first_ref)
    idx=pd.Series(future,index=half.index,dtype=float)
    ref=reference(f,idx)
    pre=before(f,idx)
    for c in CELLS:
        ref[c]=pre[c]
    ref['exposure']=half.risp.astype(float)
    ref['y']=at(f,idx,'reach')
    clean=(half.half_complete&half.score_valid&half.runs.eq(0)&half.has_confirmed_events&
           half.inning.le(8)&at(f,idx,'pitcher_start').eq(half.pitcher_end)&
           at(f,idx,'pitcher_stint').eq(f.pitcher_stint.reindex(half.index))&
           at(f,idx,'game_pk').eq(half.game_pk)&at(f,idx,'gap_epoch').eq(half.gap_epoch)&
           at(f,idx,'fielding_team').eq(half.fielding_team)&ref.block.ge(3))
    r,_,_=exact(ref[clean])
    rows.append(dict(spec='A06-derived-continuous-pitcher-next-defense',endpoint='reach',units='pp',
                     method='same next-PA state; no complete official event replay',family='retained_hypotheses',**r))
    return rows


def prediction(f,variants,follow,out):
    scores=[]; timing=[]; differences=[]
    for event in ('escape','support','concede'):
        d=variants[event]
        F=follow[event][1]
        keep=d.completed_origin&d.exposure.notna()
        if event!='escape':
            keep &= d.same_pitcher
        S=pd.get_dummies(d[['post_'+c for c in CELLS]].fillna(-1).astype(str),dtype=float).to_numpy()
        x=d[COVARIATES].fillna(0).copy()
        # Match the K-N2 input units for numerical conditioning of the forward fits.
        x['pitch_load']/=50
        x['bf_load']/=15
        X=x.to_numpy()
        history=at(f,d.origin_index,'U_mean5')
        u=d.surprise
        before=np.column_stack((d.pre_margin.fillna(0),d.pre_outs.fillna(0)))
        common=keep&history.notna()&u.notna()&F.future_index.notna()
        h=history.fillna(0)
        expo=d.exposure.fillna(0)
        models={'M0':np.empty((len(d),0)),'M1':S,'M2':np.column_stack((S,X)),
                'M3':np.column_stack((S,X,h)),
                'M4':np.column_stack((S,X,expo)),
                'M5':np.column_stack((S,X,expo,u.fillna(0),d.importance_proxy.astype(int),before)),
                'M3+event':np.column_stack((S,X,h,expo))}
        for endpoint in (('first_swing','reach') if event=='escape' else ('zone_rate','reach')):
            if endpoint=='zone_rate':
                continue    # PA-average Zone rate is fractional; binary forecasts are restricted to actual indicators.
            y=F[endpoint].where(common)
            pred={}
            for model,x in models.items():
                p,_,log=forward(d,y,x)
                timing.extend(dict(event=event,endpoint=endpoint,model=model,**a) for a in log)
                pred[model]=p
            support=d.block.ge(3).to_numpy()&np.isfinite(np.column_stack(list(pred.values()))).all(axis=1)
            for model,values in pred.items():
                y_true=y[support].to_numpy()
                p=values[support]
                row=metrics(y_true,p)
                if len(y_true):
                    row.update(calibration_summary(y_true,p))
                scores.append(dict(event=event,endpoint=endpoint,model=model,n=len(y_true),
                                   status='estimated' if len(y_true) else 'hold_no_common_forward_sample',
                                   **{k:v for k,v in row.items() if k!='n'}))
                if model in ('M4','M5','M3+event') and len(y_true):
                    base='M3' if model=='M3+event' else 'M2'
                    a=paired_intervals(y_true,p,pred[base][support],d.game_pk[support].to_numpy())
                    differences.append(dict(spec=f'predict-{event}-{endpoint}-{model}-vs-{base}',event=event,endpoint=endpoint,
                                            units='Log Loss',method='forward paired game bootstrap',family='prediction',
                                            status='estimated',n=len(y_true),effect=a['delta'],ci_low=a['ci_low'],ci_high=a['ci_high'],
                                            p=a['p'],games=a['games']))
    save(out,'prediction_metrics',scores)
    save(out,'prediction_timing',timing)
    return differences


def registries(repo,out,rows):
    old=pd.read_csv(repo/OLD)
    formal=pd.read_csv(repo/FORMAL/'hypotheses.csv')
    links=pd.read_csv(repo/FORMAL/'old_new_links.csv')
    kn3=pd.read_csv(repo/'output/phase_k_n3_game_clocks_run01/hypothesis_update.csv')
    kn2=pd.read_csv(repo/'output/phase_k_n2_exploration_run01/supplement_d01/hypothesis_update.csv')
    save(out,'old_new_links',links)
    old.to_csv(out/'legacy_specifications.csv',index=False,mode='x')
    spec={r['spec']:r for r in rows}
    mapping={
        'A01':('B','A01-derived-HR-following-first-swing','8 測定の互換性、2 同状態層','派生。同半回の本塁打対非本塁打得点'),
        'A05':('C','A05-derived-OO-vs-ON-NO','2 共通支持、8 公式端点','正式A05-03は保留。境界整合代理を検討'),
        'A06':('B','A06-derived-continuous-pitcher-next-defense','5 継続登板選択、8 全イベント','正式A06-04は保留。味方打線への波及は別'),
        'A11':('B',None,'9 交代選択の因果識別','K-N3公式照合参照。今回は後任比較の補助'),
        'B01':('B','escape-dose-surprise-success-first_swing','2 支持、8 低確率帯の較正','成功側の連続量。低確率成功の二値再確認は保留'),
        'B02':('B','concede-dose-surprise-success-zone_rate','6 疲労・能力、8 基準確率','攻撃から見た正の得点残差は投手側の失敗'),
        'C01':('A','escape-B5-late','10 独立確認','固定候補とB5内部評価。条件名は実際の凍結台帳を優先'),
        'C07':('B',None,'10 別年度未使用性','今回の逆算候補は新仕様。旧条件は再適合しない'),
        'D01':('A','escape-A-h1-first_swing','8 初球公式復元','K-N3の関連を出来事別に分解。旧連続出塁等と別'),
        'D02':('A','support-A-h1-zone_rate','8 球種・位置、6 戦術','既存公式球種。本人行動分母'),
    }
    for k in ('support','escape','concede'):
        name=f'KN4-{k.upper()}'
        mapping[name]=('A',f'{k}-A-h1-{"first_swing" if k=="escape" else "zone_rate"}','10 独立確認','K-N4の主比較')
    for r in rows:
        if r.get('family')=='internal_discovery' and r.get('event')=='escape':
            mapping['C01']=('A',r['spec'],'10 独立確認','探索時の候補名と内部評価が保存されている')
    re=[]
    for h,(status,answer,reason,note) in mapping.items():
        r=spec.get(answer,{})
        re.append(dict(hypothesis_id=h,feasibility=status,comparison=answer,reason_code=reason,meaning=note,
                       actually_run=bool(r),n=r.get('n'),new_estimate=r.get('effect'),ci_low=r.get('ci_low'),ci_high=r.get('ci_high'),
                       q=r.get('q'),result=r.get('status','not_rerun')))
    save(out,'pending_hypotheses',re)
    new=kn3.merge(formal,left_on='id',right_on='id',how='left',suffixes=('','_formal')).merge(
        kn2[['id','hypothesis','previous']].rename(columns={'hypothesis':'kn2_name','previous':'kn2_previous'}),
        on='id',how='left',validate='one_to_one')
    norms=[]
    for hid,old_rows in old.groupby('hypothesis_id',sort=False):
        a=old_rows.iloc[0]
        category='historical sensitivity' if a.phase in ('K-R1','K-R2') else 'old73'
        norms.append(dict(hypothesis_id=hid,registry=category,hypothesis=a.original_hypothesis,origin=a.phase,
            actor=a.analysis_unit,event=a.event_origin,endpoint=a.Y,clock=a.horizon,method=a.method,scope=a.population,
            n=a.n,effect=a.effect,ci_low=a.ci_low,ci_high=a.ci_high,q=a.q,decision=a.assessment,
            open=a.limitations,evidence=a.source_path,where=a.source_location,parallel_variants=len(old_rows),
            kn4_disposition='旧結果を維持。新IDとのリンク表を参照'))
    extra_names={'KN3-T02':'両チームの試合全体履歴','KN3-T03-TIME':'同じ攻撃側の固定起点の持続',
        'KN3-BATTER':'打者本人の履歴','KN3-PITCHER':'投手本人の履歴','KN3-OFF-DEF':'攻撃から守備',
        'KN3-DEF-OFF':'守備から攻撃','KN3-RELIEF':'公式投手交代','KN3-LOWP':'低確率の成功後'}
    for _,a in new.iterrows():
        h=a.id
        title=a.hypothesis if pd.notna(a.hypothesis) else a.kn2_name if pd.notna(a.kn2_name) else extra_names.get(h,h)
        phase='K-N0' if pd.notna(a.hypothesis) else 'K-N3' if h.startswith('KN3') else 'K-N2'
        entry=mapping.get(h)
        spec_id=entry[1] if entry else None
        r=spec.get(spec_id,{})
        norms.append(dict(hypothesis_id=h,registry='latest55',hypothesis=title,origin=phase,actor=a.actor,event=a.event,
                         endpoint=(a.action if pd.notna(a.action) else '')+' / '+(a.outcome if pd.notna(a.outcome) else ''),
                         clock=a.primary_horizon,method=a.estimand,scope=a.population,n=a.n,effect=a.estimate,ci_low=a.ci_low,
                         ci_high=a.ci_high,q=a.q,decision=a.status,open=a.independent_data_requirement,
                         evidence='K-N0正式台帳; K-N2補助台帳; K-N3仮説台帳',where=h,parallel_variants=1,
                         kn4_disposition=entry[3] if entry else '既存判定を保持。今回は同一定義未検証',
                         kn4_spec=spec_id,kn4_effect=r.get('effect'),kn4_ci_low=r.get('ci_low'),kn4_ci_high=r.get('ci_high'),
                         kn4_n=r.get('n'),kn4_q=r.get('q')))
    for h,name,actor in [('KN4-SUPPORT','援護点と続投投手','味方打線→投手'),('KN4-ESCAPE','ピンチ脱出と次攻撃','味方守備→後続打者'),
                         ('KN4-CONCEDE','接戦失点と同一投手','相手攻撃→同一投手')]:
        line=spec[mapping[h][1]]
        norms.append(dict(hypothesis_id=h,registry='KN4 new',hypothesis=name,origin='K-N4',actor=actor,
                         n=line['n'],effect=line.get('effect'),ci_low=line.get('ci_low'),ci_high=line.get('ci_high'),
                         q=line.get('q'),decision=line['status'],clock='固定起点h1',method=line['method'],
                         scope='2026 train B3–B5',evidence='all_comparisons.csv',where=line['spec'],
                         kn4_disposition='探索・独立確認は未実施'))
    master=pd.DataFrame(norms)
    if len(old[~old.phase.isin(['K-R1','K-R2'])].hypothesis_id.unique())!=73 or len(formal)!=39 or len(kn3)!=55 or master.duplicated(['registry','hypothesis_id']).any():
        raise ValueError('Integrated hypothesis counts changed.')
    save(out,'integrated_hypotheses',master)
