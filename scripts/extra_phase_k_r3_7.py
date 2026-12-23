"""Fixed/updated comparisons, continuous finite-window decay, and event opportunity audit."""
from pathlib import Path
import argparse,json
import pandas as pd
import numpy as np
import joblib
from scipy.optimize import minimize_scalar
import run_phase_k_r3_7 as m
import run_phase_k_r3_6 as prev
import run_phase_k_r3_3 as old

def main(o):
    d=joblib.load(o/'prepared_temporal.joblib');v=pd.read_csv(o/'allowed_games.csv');assert set(d.game_pk)<=set(v.game_pk)
    cv=pd.read_csv(o/'selected_decay.csv');rho=cv.shared_rho.iloc[0];f=m.rho_name(rho)
    valid=d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()
    u=d[valid&d.J_Y_score_1.notna()&d.fixed_20.notna()&d.exp20_08.notna()].copy()
    cols=[f'lag_{k}' for k in range(1,21)];u=u[u[cols].notna().all(axis=1)]
    dates=sorted(u.loc[u.dataset_split.eq('train'),'game_date'].unique());blocks=np.array_split(dates,5);calls=[]
    # Continuous alpha-independent rho over same fixed 20 completed PA history, train-only.
    def objective(r):
        u['cont20']=u[cols].to_numpy()@(r**np.arange(20));loss=[]
        for block in blocks[3:]:
            a=u[u.dataset_split.eq('train')&u.game_date.lt(block[0])];b=u[u.game_date.isin(block)]
            pp=prev.fit_pred(a,b,m.S+['cont20'],'J_Y_score_1','binary','linear');loss.append(prev.loss(b.J_Y_score_1,pp,'binary'))
        calls.append(dict(rho=r,mean_loss=np.mean(loss)));return np.mean(loss)
    opt=minimize_scalar(objective,bounds=(0,1),method='bounded',options={'xatol':.015,'maxiter':15})
    # Include exact endpoints in selection; optimizer is exploratory because objective need not be unimodal.
    objective(0);objective(1);best=min(calls,key=lambda x:x['mean_loss']);m.save(calls,o,'continuous_decay_cv.csv')
    u['cont20']=u[cols].to_numpy()@(best['rho']**np.arange(20));a=u[u.dataset_split.eq('train')];b=u[u.dataset_split.eq('validation')]
    p0=prev.fit_pred(a,b,m.S,'J_Y_score_1','binary','linear');p1=prev.fit_pred(a,b,m.S+['cont20'],'J_Y_score_1','binary','linear');m.save([dict(rho=best['rho'],theoretical_half_life=m.half_life(best['rho']),train=len(a),validation=len(b),**old.boot(b.J_Y_score_1.to_numpy(),p0,p1,b.game_pk.to_numpy(),'binary'))],o,'continuous_decay_result.csv')
    # Compare exact same 20 PA window in real time and update count. No unavailable time as zero.
    x=u[u['time_5'].notna()];a=x[x.dataset_split.eq('train')];b=x[x.dataset_split.eq('validation')]
    p0=prev.fit_pred(a,b,m.S+['exp20_08'],'J_Y_score_1','binary','linear');p1=prev.fit_pred(a,b,m.S+['time_5'],'J_Y_score_1','binary','linear')
    m.save([dict(baseline='count exponential 20',model='elapsed 5 min half-life 20',train=len(a),validation=len(b),**old.boot(b.J_Y_score_1.to_numpy(),p0,p1,b.game_pk.to_numpy(),'binary'))],o,'same20_time_comparison.csv')
    # Fixed h3/h5 vs updated h1 on identical outcome target. All completed PA pointers, no eligibility-based re-ranking.
    d=d.sort_values(['game_pk','first_order']).reset_index(drop=True);d['row_id']=d.index
    done=d[d.completed].copy();keys=['game_pk','home_sign'];rows=[]
    # Main model h1 trained on valid origin only; updated at actual future PA, never used as fixed-origin predictor.
    base=done[done.valid_origin&done.core_analysis_eligible.eq(True)&done.fixed_5.notna()&done.J_Y_score_1.notna()]
    tr=base[base.dataset_split.eq('train')];va=base[base.dataset_split.eq('validation')]
    for h in [3,5]:
        ptr=done.groupby(keys).row_id.shift(1-h);pointers=pd.Series(ptr.to_numpy(),index=done.row_id)
        q=va.copy();q['future_row']=q.row_id.map(pointers);q=q[q.future_row.isin(va.row_id)&q[f'J_Y_score_{h}'].notna()]
        future=d.loc[q.future_row.astype(int)].copy();assert len(future)==len(q)
        equal=np.isclose(q[f'J_Y_score_{h}'].to_numpy(),future.J_Y_score_1.to_numpy());assert equal.all(), 'fixed/updated label mismatch'
        train_h=tr[tr[f'J_Y_score_{h}'].notna()]
        p0=prev.fit_pred(train_h,q,m.S+[f],f'J_Y_score_{h}','binary','linear')
        p1=prev.fit_pred(tr,future,m.S+[f],'J_Y_score_1','binary','linear')
        rows.append(dict(h=h,train_fixed=len(train_h),train_updated=len(tr),validation=len(q),**old.boot(q[f'J_Y_score_{h}'].to_numpy(),p0,p1,q.game_pk.to_numpy(),'binary')))
    m.save(rows,o,'fixed_vs_updated.csv')
    # Reversal on preceding completed bundle only; compare subsequent current PA, coarse-state overlap.
    rev=pd.read_csv(o/'reversal_events.csv',usecols=['spec','game_pk','at_bat_number','kind']);rev=rev[rev.spec.eq('q90_hysteresis')].drop_duplicates(m.KEY)
    d=d.merge(rev[m.KEY].assign(reversal=True),on=m.KEY,how='left',validate='one_to_one');d['previous_reversal']=d.groupby('game_pk').reversal.shift().eq(True)
    u=d[d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()&d.J_Y_score_1.notna()].copy()
    u['stratum']=u.inning.clip(upper=10).astype(str)+'|'+u.margin.clip(-3,3).astype(str)+'|'+u.outs.astype(str)+'|'+u.base.astype(str);u['group']=u.previous_reversal.astype(int);u['Y']=u.J_Y_score_1
    ss=[]
    for split,x in u.groupby('dataset_split'):
        g=x.groupby(['stratum','group']).size().unstack(fill_value=0);ss.append(set(g[g.min(axis=1)>=2].index))
    common=set.intersection(*ss);q=u[u.stratum.isin(common)&u.dataset_split.eq('validation')]
    z=old.adjustment(q,'group','Y') if len(q) else None;m.save([dict(event='prior bundle state reversal',support_strata=len(common),n=len(q),exposed=int(q.group.sum()),**{k:v for k,v in (z or {}).items() if k!='n'})],o,'reversal_future_association.csv')
    # Official action counts, no choice-set denominator and no causal comparison.
    e=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','event_type','play_result']);assert set(e.game_pk)==set(v.game_pk)
    e=e.merge(v[['game_pk','dataset_split']],on='game_pk');m.save(e.groupby(['dataset_split','event_type'],dropna=False).size().reset_index(name='n'),o,'decision_event_registry.csv')
    print('extra complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
