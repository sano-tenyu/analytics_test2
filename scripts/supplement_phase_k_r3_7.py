"""Candidate episode detection, representative robustness, and independent audits."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from scipy.optimize import minimize_scalar
from scipy.stats import norm
import run_phase_k_r3_7 as m
import run_phase_k_r3_6 as prev
import run_phase_k_r3_3 as old

def classify(values,on,off,consecutive=1):
    """Online hysteresis, unknown is a censored gap; confirmation on kth observation."""
    states=np.full(len(values),np.nan);s=0;candidate=0;count=0
    for i,x in enumerate(values):
        if not np.isfinite(x):s=0;candidate=0;count=0;continue
        raw=1 if x>=on else -1 if x<=-on else 0
        if s and ((s==1 and x<=off) or (s==-1 and x>=-off)):s=0
        if raw and raw!=s:
            count=count+1 if raw==candidate else 1;candidate=raw
            if count>=consecutive:s=raw;count=0;candidate=0
        else:count=0;candidate=0
        states[i]=s
    return states

def state_audit(d,o):
    t=d[d.dataset_split.eq('train')]['rho_0.8_post_home'].dropna()
    thresholds=[('fixed1',1.),*[('sd'+str(k),t.std()*k) for k in [.5,1,1.5,2]],*[('q'+str(k),t.abs().quantile(k/100)) for k in [75,90,95]],('IQR', (t.quantile(.75)-t.quantile(.25))/1.349)]
    specs=[(name,v,v,1) for name,v in thresholds]+[('q90_hysteresis',t.abs().quantile(.9),t.abs().quantile(.9)*.5,1),('q90_confirm3',t.abs().quantile(.9),t.abs().quantile(.9)*.5,3)]
    m.save(pd.DataFrame(specs,columns=['spec','on','off','confirm']),o,'threshold_candidates.csv')
    intervals=[];transitions=[];summary=[];reversals=[];events=[];series=[]
    for spec,on,off,k in specs:
        for game,x in d.groupby('game_pk',sort=False):
            vals=x['rho_0.8_post_home'].to_numpy();states=classify(vals,on,off,k);split=x.dataset_split.iloc[0]
            # Full game time axis retained; state defined at event completion, home team perspective.
            start=None;last_active=0;last_index=None
            for i,s in enumerate(states):
                before=states[i-1] if i else 0
                if i and np.isfinite(before) and np.isfinite(s):transitions.append(dict(spec=spec,split=split,from_state=int(before),to_state=int(s)))
                if start is not None and (not np.isfinite(s) or s!=states[start]):
                    end=i;typ='missing_censored' if not np.isfinite(s) else 'reversal' if s==-states[start] else 'neutral'
                    y=x.iloc[start:end];duration=(x.bundle_end.iloc[end]-x.bundle_end.iloc[start]).total_seconds() if pd.notna(x.bundle_end.iloc[end]) and pd.notna(x.bundle_end.iloc[start]) else np.nan
                    p=y['rho_0.8_post_home'];intervals.append(dict(spec=spec,game_pk=game,split=split,direction=int(states[start]),start_at_bat=int(y.at_bat_number.iloc[0]),end_at_bat=int(x.at_bat_number.iloc[end]),bundles=len(y),completed_PA=int(y.completed.sum()),official_event_order_span=int(x.last_order.iloc[end]-y.last_order.iloc[0]),seconds=duration,max_abs=p.abs().max(),mean_abs=p.abs().mean(),cumulative_abs=p.abs().sum(),start_value=p.iloc[0],exit_value=vals[end],reason=typ,half_crossed=y.half_id.nunique()>1,pitcher_changed=y.pitcher_change.any(),censored=typ=='missing_censored'))
                    start=None
                if np.isfinite(s) and s!=0 and start is None:
                    start=i
                    if last_active and s==-last_active:
                        j=last_index;reversals.append(dict(spec=spec,game_pk=game,split=split,at_bat_number=x.at_bat_number.iloc[i],kind='direct' if i-j==1 else 'via_neutral',gap_bundles=i-j,from_value=vals[j],to_value=vals[i],pa_result=x.pa_result.iloc[i],runs=x.runs.iloc[i],half_change=x.half_change.iloc[i],pitcher_change=x.pitcher_change.iloc[i]))
                if not np.isfinite(s):last_active=0;last_index=None
                elif s!=0:last_active=s;last_index=i
                if spec=='q90_hysteresis':
                    series.append(dict(game_pk=game,at_bat_number=x.at_bat_number.iloc[i],split=split,state=s,F=vals[i],threshold_on=on,threshold_off=off))
                    event= x.pa_result.iloc[i] if pd.notna(x.pa_result.iloc[i]) else 'runner_or_other'
                    event_class=[event]
                    if x.runs.iloc[i]>0:event_class.append('runs')
                    if x.margin.iloc[i]<0 and x.margin.iloc[i]+x.runs.iloc[i]>=0:event_class.append('tie_or_goahead')
                    if x.half_change.iloc[i]:event_class.append('half_change')
                    if x.pitcher_change.iloc[i]:event_class.append('pitcher_change')
                    if x.gap_seconds.iloc[i]>600:event_class.append('long_gap')
                    if x.outs_after.iloc[i]==3 and x.runs.iloc[i]==0 and str(x.base.iloc[i])[-2:]!='00':event_class.append('RISP_escape_last_bundle')
                    for ev in event_class:
                        events.append(dict(split=split,event=ev,observed=np.isfinite(s) and np.isfinite(before),start=np.isfinite(s) and s!=0 and before==0,reversal=np.isfinite(s) and np.isfinite(before) and s*before==-1,sign_reversal=i>0 and np.isfinite(vals[i]) and np.isfinite(vals[i-1]) and vals[i]*vals[i-1]<0))
            if start is not None:
                y=x.iloc[start:];p=y['rho_0.8_post_home'];intervals.append(dict(spec=spec,game_pk=game,split=split,direction=int(states[start]),start_at_bat=int(y.at_bat_number.iloc[0]),end_at_bat=int(y.at_bat_number.iloc[-1]),bundles=len(y),completed_PA=int(y.completed.sum()),official_event_order_span=int(y.last_order.iloc[-1]-y.last_order.iloc[0]),seconds=(y.bundle_end.iloc[-1]-y.bundle_end.iloc[0]).total_seconds(),max_abs=p.abs().max(),mean_abs=p.abs().mean(),cumulative_abs=p.abs().sum(),start_value=p.iloc[0],exit_value=p.iloc[-1],reason='game_end_censored',half_crossed=y.half_id.nunique()>1,pitcher_changed=y.pitcher_change.any(),censored=True))
    ep=pd.DataFrame(intervals);m.save(ep,o,'state_intervals.csv');m.save(reversals,o,'reversal_events.csv')
    t=pd.DataFrame(transitions).groupby(['spec','split','from_state','to_state']).size().reset_index(name='n');t['probability']=t.n/t.groupby(['spec','split','from_state']).n.transform('sum');m.save(t,o,'state_transition.csv')
    summary=ep.groupby(['spec','split','reason']).agg(intervals=('game_pk','size'),median_PA=('completed_PA','median'),mean_PA=('completed_PA','mean'),short=('completed_PA',lambda x:(x<=1).mean()),median_seconds=('seconds','median')).reset_index();m.save(summary,o,'episode_summary.csv')
    e=pd.DataFrame(events);e=e[e.observed];m.save(e.groupby(['split','event']).agg(n=('observed','size'),starts=('start','sum'),reversals=('reversal','sum'),sign_reversals=('sign_reversal','sum')).reset_index(),o,'event_origin_summary.csv')
    pd.DataFrame(series).to_csv(o/'state_series.csv.gz',index=False)
    # Candidate-state survival only; reversal is a competing termination, missing/game end censor.
    rows=[]
    for split,x in ep[ep.spec.eq('q90_hysteresis')].groupby('split'):
        surv=1.
        for h in range(1,21):
            risk=(x.completed_PA>=h).sum();natural=(x.completed_PA.eq(h)&x.reason.eq('neutral')).sum();rev=(x.completed_PA.eq(h)&x.reason.eq('reversal')).sum();cens=(x.completed_PA.eq(h)&x.censored).sum()
            if risk:surv*=1-(natural+rev)/risk
            rows.append(dict(split=split,h=h,risk=risk,neutral=natural,reversal=rev,censored=cens,survival=surv))
    m.save(rows,o,'candidate_state_survival.csv')

def supplementary(d,c,o):
    s=pd.read_csv(o/'selected_decay.csv');shared=s.shared_rho.iloc[0];f=m.rho_name(shared);m.save(s,o,'decay_selection_summary.csv')
    use=d[d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()&d.J_Y_score_1.notna()].copy()
    tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')];target='J_Y_score_1'
    baseline=prev.fit_pred(tr,va,m.S,target,'binary','linear');main=prev.fit_pred(tr,va,m.S+[f],target,'binary','linear')
    rows=[]
    # Same cohort per comparison; full-prefix T01, time candidates, F12 residual mixture.
    def evaluate(name,u,cols,comparison):
        a=u[u.dataset_split.eq('train')];b=u[u.dataset_split.eq('validation')]
        if len(a)<100 or len(b)<100:return
        p=prev.fit_pred(a,b,m.S,target,'binary','linear');res=prev.fit_pred(a,b,m.S+cols,target,'binary','linear')
        rows.append(dict(spec=name,group=comparison,n_train=len(a),n_validation=len(b),**old.boot(b[target].to_numpy(),p,res,b.game_pk.to_numpy(),'binary')))
    evaluate('T01 complete prefix',use[use.cumulative_full.notna()],['cumulative_full'],'complete_prefix')
    time=use[use[[f'time_{k}' for k in [.5,1,3,5,10,20,30,60]]].notna().all(axis=1)]
    for k in [.5,1,3,5,10,20,30,60]:evaluate(f'T04 {k} min',time,[f'time_{k}'],'time')
    evaluate('T03 count on time cohort',time,[f],'time')
    residual=pd.read_csv(o/'forward_residual_history.csv.gz');u=use.merge(residual,on=m.KEY,validate='one_to_one');u=u[u.residual_history.notna()]
    evaluate('F12 mixture',u,[f,'residual_history'],'residual');evaluate('T03 only',u,[f],'residual')
    m.save(rows,o,'supplementary_comparisons.csv')
    # Sample-window stability with fixed reference and numerical parameters; 100 refits of representative model.
    dates=sorted(tr.game_date.unique());st=[]
    for label,t in [('first_two_thirds',tr[tr.game_date.le(dates[int(len(dates)*2/3)])]),('last_two_thirds',tr[tr.game_date.ge(dates[int(len(dates)/3)])])]:
        a=prev.fit_pred(t,va,m.S,target,'binary','linear');b=prev.fit_pred(t,va,m.S+[f],target,'binary','linear');st.append(dict(window=label,train=len(t),sign_agreement=np.mean(np.sign(b-a)==np.sign(main-baseline)),**old.boot(va[target].to_numpy(),a,b,va.game_pk.to_numpy(),'binary')))
    m.save(st,o,'training_window_stability.csv')

def bootstrap_only(d,c,o):
    s=pd.read_csv(o/'selected_decay.csv');shared=s.shared_rho.iloc[0];f=m.rho_name(shared)
    use=d[d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()&d.J_Y_score_1.notna()].copy()
    tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')];target='J_Y_score_1'
    baseline=prev.fit_pred(tr,va,m.S,target,'binary','linear');main=prev.fit_pred(tr,va,m.S+[f],target,'binary','linear')
    # Whole-game refits of S and S+F with fixed reference and rho.
    rng=np.random.default_rng(m.SEED);groups={k:x for k,x in tr.groupby('game_pk')};games=np.array(list(groups));rep=[]
    for i in range(100):
        t=pd.concat([groups[k] for k in rng.choice(games,len(games),replace=True)],ignore_index=True)
        a=prev.fit_pred(t,va,m.S,target,'binary','linear');b=prev.fit_pred(t,va,m.S+[f],target,'binary','linear')
        rep.append(dict(rep=i,train=len(t),rho=shared,loss_difference=prev.loss(va[target],b,'binary')-prev.loss(va[target],a,'binary'),sign_agreement=np.mean(np.sign(b-a)==np.sign(main-baseline)),spearman=pd.Series(b-a).corr(pd.Series(main-baseline),method='spearman')))
        if (i+1)%10==0:m.save(rep,o,'training_bootstrap.csv');print('bootstrap',i+1,flush=True)
    m.save(rep,o,'training_bootstrap.csv')

def audit(d,c,o):
    v=pd.read_csv(o/'allowed_games.csv');sp=pd.read_csv(m.BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split']);a=[]
    def ck(name,ok,detail=''):a.append(dict(check=name,passed=bool(ok),details=detail))
    ck('exact fixed split',len(v.merge(sp,on=['game_pk','dataset_split']))==2069)
    ck('no protected game',not set(d.game_pk)&set(sp[sp.dataset_split.eq('test')].game_pk))
    ck('post reference only',d.game_date.gt(c['reference_through']).all());ck('unique keys',not d.duplicated(m.KEY).any())
    ck('nonoverlap',d.groupby('game_pk').first_order.shift(-1).sub(d.last_order).dropna().gt(0).all())
    ck('C sign',np.allclose(d.C_home,d.C*d.home_sign,equal_nan=True))
    ck('zero initial pre',d.groupby('game_pk').head(1)['rho_0.8'].isna().all())
    # Independent explicit weighted sum on selected segments / PA-clock recurrence.
    checks=0;maxerr=0.
    for game,x in d.groupby('game_pk'):
        v0=[];steps=[]
        for i,z in enumerate(x.itertuples()):
            if v0:
                ages=np.array([sum(steps[j+1:]) for j in range(len(v0))]);expected=np.dot(v0,.8**ages)
                actual=x['rho_0.8'].iloc[i]*z.home_sign;maxerr=max(maxerr,abs(expected-actual));checks+=1
            if np.isfinite(z.C_home):v0.append(z.C_home);steps.append(int(z.completed))
            else:v0=[];steps=[]
        if checks>3000:break
    ck('independent explicit exponential',maxerr<1e-9,f'{checks} origins max error {maxerr}')
    # Equal rho linearity; same clock, observed C components; only common segment starts.
    x=np.array([1.,-2,3,0]);y=np.array([0.,1,2,-1])
    ck('linear separation identity',np.allclose(m.recur((x+y)/2,.8)[1],(m.recur(x,.8)[1]+m.recur(y,.8)[1])/2))
    ck('rho 0',np.allclose(m.recur(x,0)[1],x));ck('rho 1',np.allclose(m.recur(x,1)[1],np.cumsum(x)))
    ck('missing reset',np.isnan(m.recur([1,np.nan,2],.8)[0][2]))
    ck('online confirmation',np.allclose(classify([2,2,2],1,.5,3),[0,0,1]))
    r=pd.read_csv(o/'prediction_comparisons.csv');ck('paired loss arithmetic',np.allclose(r.difference,r.h_loss-r.s_loss));ck('BH bounds',r.q_value.between(0,1).all())
    for path,h in c['protected'].items():ck('prior artifact '+Path(path).name,old.sha(Path(path))==h)
    for path,h in c['upstream'].items():ck('sealed upstream '+Path(path).name,old.sha(Path(path))==h)
    m.save(a,o,'independent_audit.csv');print('audit',sum(x['passed'] for x in a),'/',len(a),flush=True);assert all(x['passed'] for x in a)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',choices=['states','supplement','bootstrap','audit'],required=True);a=p.parse_args();d=joblib.load(a.output/'prepared_temporal.joblib');c=json.loads((a.output/'analysis_contract.json').read_text())
    if a.stage=='states':state_audit(d,a.output)
    elif a.stage=='supplement':supplementary(d,c,a.output)
    elif a.stage=='bootstrap':bootstrap_only(d,c,a.output)
    else:audit(d,c,a.output)
if __name__=='__main__':main()
