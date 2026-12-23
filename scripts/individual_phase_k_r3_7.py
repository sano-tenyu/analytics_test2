"""Representative within-pitcher, across-appearance, event, and component comparisons."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
import run_phase_k_r3_7 as m
import run_phase_k_r3_6 as prev
import run_phase_k_r3_3 as old

def main(o):
    c=json.loads((o/'analysis_contract.json').read_text());d=joblib.load(o/'prepared_temporal.joblib');v=pd.read_csv(o/'allowed_games.csv');ids=set(v.game_pk)
    # Alternative W/R decay, four components, fixed weights, and state-dependent C and rho.
    ds=[]
    for game,x in d.groupby('game_pk',sort=False):
        s=x.home_sign.to_numpy();step=x.completed.astype(int).to_numpy();w=x.W.to_numpy()*s;r=x.R.to_numpy()*s
        y=pd.DataFrame(index=x.index)
        for name,z in [('W',w),('R',r)]:
            for rho in [.5,.9]:y[f'{name}_{rho}']=m.recur(z,rho,step)[0]*s
            for sign in [1,-1]:
                mask=s==sign
                for tag,val in [('pos',np.maximum(sign*z,0)),('neg',np.maximum(-sign*z,0))]:
                    y.loc[x.index[mask],f'{name}_{tag}']=m.recur(val,.8,step)[0][mask]
        rates=1/(1+np.exp(-(1+4*x.home_WE_after.shift()*(1-x.home_WE_after.shift())+.25*x.RE_after.shift()+.25*x.LI.shift())))
        rates=rates.fillna(.8)
        y['state_C_state_rho']=m.recur(x.C_state*s,rates,step)[0]*s
        y['equal_W_R']=.5*x.WIN_08+.5*x.RUN_08
        y['weight25']=.25*x.WIN_08+.75*x.RUN_08;y['weight75']=.75*x.WIN_08+.25*x.RUN_08
        # Remove one element from the representative fixed-rho integrated C.
        y['remove_W']=.5*x.RUN_08;y['remove_R']=.5*x.WIN_08
        ds.append(y)
    d=pd.concat([d,pd.concat(ds).sort_index()],axis=1)
    u=d[d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()&d.J_Y_score_1.notna()].copy()
    tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];target='J_Y_score_1'
    dates=sorted(tr.game_date.unique());blocks=np.array_split(dates,5)
    variants={'T03_fixed08':['rho_0.8'],'T05_equal':['asym_0.8_0.8_pos','asym_0.8_0.8_neg'],'T05_successfast':['asym_0.5_0.9_pos','asym_0.5_0.9_neg'],'T05_failurefast':['asym_0.9_0.5_pos','asym_0.9_0.5_neg'],'T05_bothfast':['asym_0.5_0.5_pos','asym_0.5_0.5_neg'],'T05_bothslow':['asym_0.9_0.9_pos','asym_0.9_0.9_neg'],'T06_same':['WIN_08','RUN_08'],'T06_Wfast':['W_0.5','R_0.9'],'T06_Rfast':['W_0.9','R_0.5'],'T06_four':['W_pos','W_neg','R_pos','R_neg'],'T08_A':['rho_0.8'],'T08_B':['state_C_08'],'T08_C':['state_joint'],'T08_D':['state_C_state_rho'],'alpha25':['weight25'],'alpha75':['weight75'],'alpha50':['equal_W_R'],'remove_WPA':['remove_W'],'remove_RE24':['remove_R']}
    cvs=[]
    for id,cols in variants.items():
        for fold,b in enumerate(blocks[3:],start=3):
            a=tr[tr.game_date.lt(b[0])];z=tr[tr.game_date.isin(b)];p=prev.fit_pred(a,z,m.S+cols,target,'binary','linear');cvs.append(dict(id=id,fold=fold,loss=prev.loss(z[target],p,'binary')))
    m.save(cvs,o,'component_train_cv.csv')
    pp={k:prev.fit_pred(tr,va,m.S+cols,target,'binary','linear') for k,cols in {'B0':[],**variants}.items()}
    rows=[]
    for a,b in [('B0',id) for id in variants]+[('T05_equal','T05_successfast'),('T05_equal','T05_failurefast'),('T06_same','T06_Wfast'),('T06_same','T06_Rfast'),('T06_same','T06_four'),('T08_A','T08_B'),('T08_A','T08_C'),('T08_C','T08_D'),('alpha50','remove_WPA'),('alpha50','remove_RE24')]:
        rows.append(dict(baseline=a,model=b,train=len(tr),validation=len(va),**old.boot(va[target].to_numpy(),pp[a],pp[b],va.game_pk.to_numpy(),'binary')))
    r=pd.DataFrame(rows);r['q_value']=old.bh(r.p_value);m.save(r,o,'component_comparisons.csv')
    # Fixed starting state: compare matched coarse-state groups based only on origin variables.
    u['stratum']=u.inning.clip(upper=10).astype(str)+'|'+u.margin.clip(-3,3).astype(str)+'|'+u.outs.astype(str)+'|'+u.base.astype(str)
    u['group']=np.where(u['rho_0.8']>0,1,0);u['Y']=u.J_Y_score_1
    sets=[]
    for split,z in u.groupby('dataset_split'):
        n=z.groupby(['stratum','group']).size().unstack(fill_value=0);sets.append(set(n[n.min(axis=1)>=5].index))
    both=set.intersection(*sets);z=u[u.stratum.isin(both)&u.dataset_split.eq('validation')]
    a=old.adjustment(z,'group','Y');m.save([dict(analysis='matched coarse state, F positive vs nonpositive',strata=len(both),**(a or {}))],o,'matched_state_contrast.csv')
    # Pitch-level actual official data, current pre-pitch count/state, prior pitch values within same appearance.
    e=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','appearance_id','event_id','event_order','at_bat_number','pitch_number','is_physical_pitch','statcast_matched','home_WE_before','home_WPA_pitch','inning_half','inning','home_before','away_before','outs_before','balls_before','strikes_before','runner_1_before','runner_2_before','runner_3_before','pitcher_id','batter_id','venue_id','release_speed_mph','swings','swing_trials','pitch_type'],low_memory=False)
    assert set(e.game_pk)==ids
    e=e[e.is_physical_pitch].merge(v,on='game_pk',validate='many_to_one').sort_values(['game_pk','event_order'])
    e=e[e.game_date.gt(c['reference_through'])].copy();e['pitcherW']=np.where(e.inning_half.eq('top'),e.home_WPA_pitch,-e.home_WPA_pitch)
    e['pitcherW']=e.pitcherW.where(e.statcast_matched);e['half']=e.inning_half;e['margin']=(e.away_before-e.home_before).where(e.half.eq('top'),e.home_before-e.away_before)
    e['outs']=e.outs_before;e['base']=e[['runner_1_before','runner_2_before','runner_3_before']].notna().astype(int).astype(str).agg(''.join,axis=1);e['venue']=e.venue_id;e['pitcher']=e.pitcher_id;e['batter']=e.batter_id
    e['WE']=np.where(e.half.eq('bottom'),e.home_WE_before,1-e.home_WE_before);e['pitch_count']=e.groupby('appearance_id').cumcount()
    # Ability and fatigue information from earlier-date PA entry context, not current result.
    ctx=d[['appearance_id','official_starter','pitcher_prior_K','pitcher_prior_BB','pitcher_prior_ERA','pitcher_prior_pitches7','pitcher_rest']].drop_duplicates('appearance_id')
    e=e.merge(ctx,on='appearance_id',how='left',validate='many_to_one')
    sc=['inning','half','margin','outs','base','venue','pitcher','batter','WE','balls_before','strikes_before','pitch_count','official_starter','pitcher_prior_K','pitcher_prior_BB','pitcher_prior_ERA','pitcher_prior_pitches7','pitcher_rest']
    for k in [1,3,5,10]:e[f'pitch_history_{k}']=sum(e.groupby('appearance_id').pitcherW.shift(j) for j in range(1,k+1))
    e=e[e.pitch_history_10.notna()&e.release_speed_mph.notna()]
    # Limit calculation to deterministic one in every four physical pitches; no outcome-based sampling.
    e=e[e.event_order.mod(4).eq(0)]
    a=e[e.dataset_split.eq('train')];b=e[e.dataset_split.eq('validation')]
    baseline=prev.fit_pred(a,b,sc,'release_speed_mph','continuous','linear');pr=[]
    for k in [1,3,5,10]:
        pred=prev.fit_pred(a,b,sc+[f'pitch_history_{k}'],'release_speed_mph','continuous','linear');pr.append(dict(history=f'prior {k} physical pitches, pitcher WPA',train=len(a),validation=len(b),**old.boot(b.release_speed_mph.to_numpy(),baseline,pred,b.game_pk.to_numpy(),'continuous')))
    m.save(pr,o,'pitcher_in_stint.csv')
    # Personal appearance sequence, based on observed fielding event values, no pre-reference values.
    ev=pd.read_csv(m.P/'official_event_values.csv.gz',usecols=['game_pk','event_id','appearance_id','home_sign','WPA_independent','RE24_reference']);assert set(ev.game_pk)==ids
    norm0=pd.read_csv(m.P/'normalization_comparison.csv');sw=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('WPA'),'scale'].item();sr=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('RE24'),'scale'].item()
    ev['C_field']=-.5*(ev.home_sign*ev.WPA_independent/sw+ev.RE24_reference/sr)
    ag=ev.groupby('appearance_id').C_field.agg(['size','count','sum']).reset_index();ag['C_a']=ag['sum'].where(ag['size'].eq(ag['count']))
    ap=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearances.csv.gz',usecols=['game_pk','appearance_id','pitcher_id','game_date','scheduled_start_utc','appearance_order','dataset_split']);assert set(ap.game_pk)==ids
    ap=ap.merge(ag[['appearance_id','C_a']],on='appearance_id',how='left',validate='one_to_one');ap=ap[ap.game_date.gt(c['reference_through'])].sort_values(['pitcher_id','game_date','scheduled_start_utc','appearance_order']);ap['day_gap']=(pd.to_datetime(ap.game_date)-pd.to_datetime(ap.groupby('pitcher_id').game_date.shift())).dt.days
    ar=[]
    for pid,x in ap.groupby('pitcher_id'):
        z=pd.DataFrame(index=x.index)
        for rho in [.5,.8,1]:z[f'app_{rho}']=m.recur(x.C_a,rho)[0]
        for h in [3,7]:
            # Actual day elapsed before current appearance: decay past sum by current gap.
            state=0.;have=False;y=[]
            for C,gap in zip(x.C_a,x.day_gap):
                if have and np.isfinite(gap) and gap>0:state*=2**(-gap/h);y.append(state)
                else:y.append(np.nan)
                if np.isfinite(C):state+=C;have=True
                else:state=0;have=False
            z[f'days_{h}']=y
        ar.append(z)
    ap=pd.concat([ap,pd.concat(ar).sort_index()],axis=1)
    p7=pd.read_csv(prev.PREVIOUS/'cohort_P07.csv.gz',low_memory=False);assert set(p7.game_pk)<=ids
    a=p7.merge(ap[['appearance_id','day_gap','app_0.5','app_0.8','app_1','days_3','days_7']],on='appearance_id',validate='one_to_one')
    a=a[a.in_support&a.day_gap.gt(0)&a[['app_0.5','app_0.8','app_1','days_3','days_7']].notna().all(axis=1)&a.zero.notna()]
    t=a[a.dataset_split.eq('train')];z=a[a.dataset_split.eq('validation')];rows=[]
    if len(t)>100 and len(z)>100:
        pred=prev.fit_pred(t,z,old.S,'zero','binary','linear')
        for k in ['app_0.5','app_0.8','app_1','days_3','days_7']:
            pp=prev.fit_pred(t,z,old.S+[k],'zero','binary','linear');rows.append(dict(spec=k,train=len(t),validation=len(z),**old.boot(z.zero.to_numpy(),pred,pp,z.pitcher_id.to_numpy(),'binary')))
    m.save(rows if rows else [dict(status='insufficient complete appearance coverage',train=len(t),validation=len(z))],o,'personal_appearance_results.csv')
    print('personal and component comparisons complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
