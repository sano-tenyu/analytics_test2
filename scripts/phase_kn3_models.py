"""Calibrate registered endpoints and compare fixed-origin forward forecasts."""
import numpy as np
import pandas as pd

from phase_kn2_models import calibration_summary, forward, matrix, metrics
from phase_kn3_data import CLOCKS, HORIZONS, WINDOWS, history, lookup, reason_counts, save, target_index

SEED = 202603
MODEL_SPECS = [
    ('legacy_common','T01','reach',1,('M2','M3','M4','M5')),
    ('extended_common','T03','reach',1,('M2','M3','M4','M5')),
    ('extended_full','T03','reach',1,('M2','M3','M4','M5')),
    ('history_partial','T03','reach',1,('M2','partial')),
    ('extended_full','T02','reach',1,('M2','M4')),
    ('extended_full','T05','reach',1,('M2','M4')),
    ('extended_full','T06','reach',1,('M2','M4')),
    ('extended_full','T03','strikeout',1,('M2','M4')),
    ('extended_full','T03','scored',1,('M2','M4')),
    ('extended_full','T03','runs',1,('M2','M4')),
]


def ranges(p):
    if p.empty:
        return {}
    low,q05,q25,q50,q75,q95,hi=p.quantile([0,.05,.25,.5,.75,.95,1])
    return dict(n=len(p),mean=p.mean(),sd=p.std(),minimum=low,p05=q05,p25=q25,p50=q50,p75=q75,p95=q95,maximum=hi)


def calibration(f, out):
    x = matrix(f,extended=True)
    scored, _, fit_records = forward(f,f.scored,x)
    f['p_scored_M2'] = scored
    side = f.home_bat.map({0:'top',1:'bottom'})
    f['ability_band'] = pd.cut(f.bat_prior,[-np.inf,.28,.32,.36,np.inf],right=False).astype(str)
    f['ability_band_pit'] = pd.cut(f.pit_prior,[-np.inf,.28,.32,.36,np.inf],right=False).astype(str)
    groups={
        'overall':pd.Series('all',index=f.index),'block':f.block,'role':f.starter,
        'outs':f.outs_before,'score_gap':f.score_diff_before.clip(-4,4),'base_state':f.base_pre,'side':side,
        'batter':f.batter_start,'pitcher':f.pitcher_start,'ability_batter':f.ability_band,'ability_pitcher':f.ability_band_pit,
    }
    cal,prob,bands,dist,hist=[],[],[],[],[]
    edges=np.r_[np.arange(0,1,.025),1.0]
    for target in ('reach','allowed_reach','strikeout','scored','first_swing'):
        source='reach' if target=='allowed_reach' else target
        p=f[f'p_{source}_M2']
        y=f[source]
        valid=f.block.ge(3)&p.notna()&y.notna()
        data=pd.DataFrame(dict(p=p[valid],y=y[valid]))
        data['band']=pd.cut(data.p,edges,include_lowest=True)
        for dim,levels in groups.items():
            for g,tab in data.groupby(levels.loc[data.index],sort=True):
                prob.append(dict(target=target,dimension=dim,group=g,**ranges(tab.p)))
                score=metrics(tab.y.to_numpy(),tab.p.to_numpy())
                # Only estimate a slope for at least 100 plays with both outcomes and meaningful probability spread.
                if len(tab)>=100 and tab.p.std()>.005:
                    score.update(calibration_summary(tab.y.to_numpy(),tab.p.to_numpy()))
                if len(tab)>=20 or dim not in ('batter','pitcher'):
                    cal.append(dict(target=target,dimension=dim,group=g,**score))
                if dim in ('overall','block','role','outs','ability_batter','ability_pitcher'):
                    for b,block in tab.groupby('band',observed=True):
                        bands.append(dict(target=target,dimension=dim,group=g,band=str(b),n=len(block),expected=block.p.mean(),actual=block.y.mean()))
        if target=='reach':
            for block,t in data.assign(block=f.block).groupby('block'):
                for state,section in t.groupby('y'):
                    hist.extend(dict(block=block,success=state,low=float(edges[i]),high=float(edges[i+1]),n=int(n))
                                for i,n in enumerate(np.histogram(section.p,edges)[0]))
    for dim in ('overall','block','role','outs','ability_batter','ability_pitcher','score_gap','base_state'):
        data=f.loc[f.block.ge(3)&f.U.notna(),['U','reach','p_start']].copy()
        data['group']=groups[dim]
        data['p_band']=pd.cut(data.p_start,[0,.25,.30,.35,.40,.50,1],right=False).astype(str)
        for (g,e,pband),t in data.groupby(['group','reach','p_band']):
            dist.append(dict(dimension=dim,group=g,success=e,p_band=pband,**ranges(t.U)))
    save(out,'calibration_models',fit_records)
    save(out,'baseline_distribution',prob)
    save(out,'calibration',cal)
    save(out,'reliability',bands)
    save(out,'reach_probability_histogram',hist)
    save(out,'surprise_distribution',dist)


def opportunities(f,out,clocks):
    rows, by_window, descriptions, reasons, traversals=[],[],[],[],[]
    for clock in CLOCKS:
        H=clocks[clock]
        at=f.post_ok&f.eligible if clock=='T01' else f.origin_ok
        origin=f.block.ge(3)&at
        for w in WINDOWS:
            by_window.append(dict(clock=clock,window=w,origins=int(origin.sum()),
                                  histories=int((origin&H['means'][w].notna()).sum())))
        for h in HORIZONS:
            ix=target_index(f,clock,h)
            y=lookup(f,ix,'reach')
            half=lookup(f,ix,'half_inning_index')
            pitcher=lookup(f,ix,'pitcher_start')
            distance=lookup(f,ix,'game_ordinal')-f.game_ordinal
            away=half.ne(f.half_inning_index)&ix.notna()
            changed=(pitcher.ne(f.pitcher_start)&ix.notna())
            seen=origin&y.notna()
            full=seen&H['means'][5].notna()
            for label,group in [('origin_all',origin),('future_observed',seen),('complete_history',full)]:
                s=f.loc[group]
                descriptions.append(dict(clock=clock,h=h,cohort=label,n=len(s),games=s.game_pk.nunique(),batters=s.batter_start.nunique(),
                                pitchers=s.pitcher_start.nunique(),three_out_rate=s.outs_after.eq(3).mean(),
                                two_out_rate=s.outs_after.eq(2).mean(),average_half_length=s.completed_in_half.mean(),
                                mean_abs_gap=s.gap_post.abs().mean(),state_cells=s[['inning','home_bat','outs_after','base_post','gap_post']].drop_duplicates().shape[0]))
            rows.append(dict(clock=clock,h=h,origins=int(origin.sum()),eligible_future=int(seen.sum()),complete_five=int(full.sum()),
                        partial_one_to_four=int((seen&H['length'].between(1,4)).sum()),games=f.loc[full,'game_pk'].nunique(),
                        batters=f.loc[full,'batter_start'].nunique(),pitchers=f.loc[full,'pitcher_start'].nunique(),cross_half=int((full&away).sum()),
                        same_pitcher=int((full&~changed).sum()),different_pitcher=int((full&changed).sum()),
                        mean_elapsed_game_PA=distance[full].mean(),observed_fraction=seen.sum()/origin.sum()))
            reason_counts(f,clock,h,origin,ix,reasons)
            for crossing,mask in [('same_half',full&~away),('cross_half',full&away)]:
                half_span=half-f.half_inning_index
                traversals.append(dict(clock=clock,h=h,crossing=crossing,n=int(mask.sum()),mean_game_PA=distance[mask].mean(),
                    mean_half_transitions=half_span[mask].mean(),different_pitcher=int((mask&changed).sum()),
                    mean_origin_gap=f.gap_post[mask].mean(),
                    future_opening_gap_mean=lookup(f,ix,'score_diff_before')[mask].mean()))
    save(out,'clock_opportunities',rows)
    save(out,'opportunity_profiles',descriptions)
    save(out,'history_availability',by_window)
    save(out,'censoring',reasons)
    save(out,'transition_counts',traversals)


def loss(y,p,poisson=False):
    if poisson:
        return 2*(np.where(y>0,y*np.log(np.maximum(y,1e-12)/p),0)-(y-p))
    return -(y*np.log(p)+(1-y)*np.log1p(-p))


def paired_intervals(y,p,base,keys,poisson=False):
    delta=loss(y,p,poisson)-loss(y,base,poisson)
    grouped=pd.DataFrame({'d':delta,'game':keys}).groupby('game').d.agg(['sum','size'])
    sums,counts=grouped['sum'].to_numpy(),grouped['size'].to_numpy()
    rng=np.random.default_rng(SEED)
    samples=rng.integers(0,len(sums),(1000,len(sums)))
    drawn=sums[samples].sum(axis=1)/counts[samples].sum(axis=1)
    center=delta.mean()
    lo,hi=np.quantile(drawn,[.025,.975])
    # Null-centered paired bootstrap. Exploratory; resampling unit is the game.
    pvalue=(1+np.count_nonzero(np.abs(drawn-center)>=abs(center)))/(len(drawn)+1)
    return dict(delta=center,ci_low=lo,ci_high=hi,p=pvalue,bootstrap=1000,games=len(sums))


def model_comparison(f,out,clocks,x):
    score,comparison,folds=[],[],[]
    store=f[['game_pk','at_bat_number','block']].copy()
    common_ix=target_index(f,'T01',1)
    common=f.eligible&f.post_ok&clocks['T01']['means'][5].notna()&lookup(f,common_ix,'reach').notna()
    if not lookup(f,target_index(f,'T03',1),'reach')[common].equals(lookup(f,common_ix,'reach')[common]):
        raise ValueError('The shared comparison must use exactly the same targets.')
    for sample,clock,endpoint,h,models in MODEL_SPECS:
        H=clocks[clock]
        idx=target_index(f,clock,h)
        at=f.post_ok&f.eligible if clock=='T01' else f.origin_ok
        if sample.endswith('common'):
            at=at&common
        mask=at&(H['length'].ge(1) if sample=='history_partial' else H['means'][5].notna())
        y=lookup(f,idx,endpoint).where(mask)
        columns={
            'M2':x, 'M3':[H['z5'],H['z1'],H['z0']],
            'M4':[H['means'][5],H['positive'],H['negative']], 'M5':H['lags'],
            'partial':[H['partial'],H['length']/5],
        }
        family={}
        for model in models:
            features=x if model=='M2' else np.column_stack((x,columns[model] if model=='M5' else np.column_stack(columns[model])))
            if not np.isfinite(features[y.notna()]).all():
                raise ValueError(f'Unexpected missing training feature {clock} {model}')
            pred, _, sizes=forward(f,y,features,endpoint=='runs')
            family[model]=pd.Series(pred,index=f.index)
            spec=f'{sample}-{clock}-{endpoint}-h{h}-{model}'
            store[spec]=pred
            folds.extend(dict(spec=spec,**row) for row in sizes)
        evaluated=f.block.ge(3)&pd.DataFrame(family).notna().all(axis=1)
        for name,pred in family.items():
            for b in (0,3,4,5):
                keep=evaluated&(f.block.eq(b) if b else True)
                m=metrics(y[keep],pred[keep],endpoint=='runs')
                if endpoint!='runs':
                    m.update(calibration_summary(y[keep].to_numpy(),pred[keep].to_numpy()))
                score.append(dict(scope=sample,clock=clock,endpoint=endpoint,h=h,model=name,block=b,**m))
            if name!='M2' and evaluated.any():
                pair=paired_intervals(y[evaluated].to_numpy(),pred[evaluated].to_numpy(),family['M2'][evaluated].to_numpy(),
                                      f.game_pk[evaluated].to_numpy(),endpoint=='runs')
                comparison.append(dict(spec=f'{sample}-{clock}-{endpoint}-h{h}-{name}',scope=sample,clock=clock,endpoint=endpoint,
                                       model=name,h=h,n=int(evaluated.sum()),interval_method='paired game bootstrap',
                                       family='main' if clock=='T03' and endpoint=='reach' and name=='M4' else 'prediction_secondary',
                                       **pair))
    save(out,'prediction_performance',score)
    save(out,'prediction_training_timing',folds)
    store.to_csv(out/'forward_predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0},mode='x')
    return comparison
