"""Additional fair contrasts, personal histories, information loss and audit preparation."""
from pathlib import Path
import argparse,json
import pandas as pd
import numpy as np
import joblib
import run_phase_k_r3_8 as m
import run_phase_k_r3_7 as t
import run_phase_k_r3_3 as old

def main(o):
    d=joblib.load(o/'prepared_full.joblib');cv=pd.read_csv(o/'parameter_cv.csv');rows=[]
    # Separate alpha-only and rho-only selection on training folds, not joint optimum.
    choices=[]
    for domain,z in cv.groupby('domain'):
        a=z[z.rho.eq(.7)].groupby('alpha').relative_loss.mean().idxmin();r=z[z.alpha.eq(.5)].groupby('rho').relative_loss.mean().idxmin()
        choices.append(dict(domain=domain,selected_alpha_at_rho07=a,selected_rho_at_alpha05=r))
    m.save(choices,o,'separate_parameter_selection.csv');choices=pd.DataFrame(choices)
    for domain,target,k in m.TARGETS[:5]:
        sel=choices[choices.domain.eq(domain)].iloc[0];u=d[d.eligible&d[target].notna()].copy();tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        sw=1/tr.W.std(ddof=0);sr=1/tr.R.std(ddof=0)
        for x in [tr,va]:
            x['N04_selected']=m.selected_feature(x,.7,sel.selected_alpha_at_rho07,sw,sr)
            x['N07_rho_only']=m.selected_feature(x,sel.selected_rho_at_alpha05,.5,sw,sr)
        ab=m.design(tr,va);pred={name:m.predict(tr,va,cs,target,k,ab=ab) for name,cs in {'S':[],'N06':['N06'],'N04_selected':['N04_selected'],'N07_rho_only':['N07_rho_only']}.items()}
        for a,b in [('S','N04_selected'),('S','N07_rho_only'),('N06','N04_selected'),('N06','N07_rho_only')]:rows.append(dict(domain=domain,baseline=a,model=b,train=len(tr),validation=len(va),**m.boot(va[target],pred[a],pred[b],va.game_pk,k)))
    m.save(rows,o,'separate_parameter_comparisons.csv')
    # Exact sign-aware count of past five PA bundles; centering changes value direction.
    z=np.full(len(d),np.nan);sign=d.home_sign.to_numpy();g=d.game_pk.to_numpy();steps=d.completed.astype(int).to_numpy();known=d.C.notna().to_numpy()
    for i in np.flatnonzero(d.fixed_5.notna()):
        j=i-1;n=0;total=0
        while j>=0 and g[j]==g[i] and known[j] and n<5:
            total+=sign[j]*sign[i];n+=steps[j];j-=1
        if n==5:z[i]=total
    d['signed_bundle_count5']=z
    u=d[d.eligible&d.J_Y_score_1.notna()].copy();a=u[u.dataset_split.eq('train')];b=u[u.dataset_split.eq('validation')]
    w=a.WPA.dropna();r=a.RE24.dropna();oldscale=pd.read_csv(m.P6/'normalization_comparison.csv');sw=oldscale.loc[oldscale.method.eq('N02')&oldscale.metric.eq('WPA'),'scale'].item();sr=oldscale.loc[oldscale.method.eq('N02')&oldscale.metric.eq('RE24'),'scale'].item()
    for x in [a,b]:x['Zscore_formula']=.5*((x.W_fixed5*sw-w.mean()*x.signed_bundle_count5)/w.std(ddof=0)+(x.R_fixed5*sr-r.mean()*x.signed_bundle_count5)/r.std(ddof=0))
    ab=m.design(a,b);p0=m.predict(a,b,[],'J_Y_score_1','binary',ab=ab);p1=m.predict(a,b,['Zscore_formula'],'J_Y_score_1','binary',ab=ab)
    m.save([dict(method='Zscore sign-changing',scale_W=w.std(ddof=0),scale_R=r.std(ddof=0),**m.boot(b.J_Y_score_1,p0,p1,b.game_pk,'binary'))],o,'zscore_sensitivity.csv')
    # Participant and teammate context: conditional comparisons on shared observed population.
    rows=[]
    for domain,target,k,own in [('score','J_Y_score_1','binary',['batter_prev_C','own_batter_reach_prev']),('batter_action','Y_first_pitch_swing','binary',['batter_prev_C','own_batter_reach_prev']),('pitcher_action','Y_avg_velocity','continuous',['pitcher_prev_C','pitcher_prior3_C']),('strikeout','J_Y_strikeout_1','binary',['pitcher_prev_C','pitcher_prior3_C'])]:
        u=d[d.eligible&d[target].notna()&d[own].notna().all(axis=1)];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        if len(tr)<100 or len(va)<100:continue
        ab=m.design(tr,va);pred={name:m.predict(tr,va,cols,target,k,ab=ab) for name,cols in {'S':[],'team':['N06'],'personal':own,'team_personal':['N06']+own}.items()}
        for a,b in [('S','team'),('S','personal'),('personal','team_personal')]:rows.append(dict(domain=domain,baseline=a,model=b,train=len(tr),validation=len(va),**m.boot(va[target],pred[a],pred[b],va.game_pk,k)))
    m.save(rows,o,'personal_team_comparisons.csv')
    # Four directional relationships: within a fixed outcome/target perspective, residualized association.
    from persistence_phase_k_r3_8 import assoc
    rows=[]
    for domain,target,k in [('offense_score','J_Y_score_1','binary'),('defense_strikeout','J_Y_strikeout_1','binary'),('pitcher_velocity','Y_avg_velocity','continuous')]:
        u=d[d.eligible&d[target].notna()&d[['off_all','def_all']].notna().all(axis=1)].copy()
        if domain!='offense_score':u['target_off']=-u.def_all;u['target_def']=-u.off_all
        else:u['target_off']=u.off_all;u['target_def']=u.def_all
        tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va);p=m.predict(tr,va,[],target,k,ab=ab)
        for f in ['target_off','target_def']:
            ex=m.predict(tr,va,[],f,'continuous',ab=ab);rows.append(dict(domain=domain,history=f,n=len(va),**assoc(va[target],p,va[f],ex,va.game_pk,tr[f].std())))
    m.save(rows,o,'offense_defense_directional.csv')
    # Quantified information compression: exact sequence hash, approximate equality of aggregate at 0.001 and coarse S.
    u=d[d.eligible].copy();lag=[f'{x}L{k}' for x in ['W','R'] for k in range(1,6)]
    u=u[u[lag].notna().all(axis=1)];u['sequence_hash']=pd.util.hash_pandas_object(u[lag].round(6),index=False).astype(str);u['state_bin']=u.inning.clip(upper=10).astype(str)+'|'+u.margin.clip(-3,3).astype(str)+'|'+u.outs.astype(str)+'|'+u.base.astype(str)
    u['max5']=u[[f'lag_{k}' for k in range(1,6)]].max(axis=1);u['min5']=u[[f'lag_{k}' for k in range(1,6)]].min(axis=1);u['var5']=u[[f'lag_{k}' for k in range(1,6)]].var(axis=1);vals=u[[f'lag_{k}' for k in range(1,6)]].to_numpy();u['reversals5']=((vals[:,1:]*vals[:,:-1])<0).sum(axis=1)
    rows=[]
    for split,x in u.groupby('dataset_split'):
        for cols in [['rho_1'],['N05'],['N06'],['positive5','negative5'],['W_rho0.7','R_rho0.7']]:
            z=x.copy();z['aggregate_code']=pd.util.hash_pandas_object(z[cols].round(3),index=False).astype(str);ag=z.groupby(['state_bin','aggregate_code']).agg(n=('sequence_hash','size'),unique=('sequence_hash','nunique'),max_range=('max5',lambda y:y.max()-y.min()),var_range=('var5',lambda y:y.max()-y.min()),reversal_range=('reversals5',lambda y:y.max()-y.min()))
            collide=ag[ag.unique.gt(1)];rows.append(dict(split=split,formula='+'.join(cols),observations=len(z),collision_groups=len(collide),collision_rows=collide.n.sum(),fraction=collide.n.sum()/len(z),maxima_differ=(collide.max_range>1e-9).sum(),variance_differs=(collide.var_range>1e-9).sum(),reversal_differs=(collide.reversal_range>0).sum(),precision='aggregate rounded .001; sequence rounded .000001; coarse state exact'))
    m.save(rows,o,'information_loss.csv')
    # Same original event and player order retained. Personal appearance C from exact official event values, prior data only.
    ev=pd.read_csv(m.P6/'official_event_values.csv.gz',usecols=['game_pk','appearance_id','home_sign','WPA_independent','RE24_reference'])
    allowed=set(pd.read_csv(o/'allowed_games.csv').game_pk);assert set(ev.game_pk)==allowed
    ev['C']=-.5*(ev.home_sign*ev.WPA_independent/sw+ev.RE24_reference/sr);ag=ev.groupby('appearance_id').C.agg(['size','count','sum']).reset_index();ag['C']=ag['sum'].where(ag['size'].eq(ag['count']))
    ap=pd.read_csv(m.R/'05_reconstructed_datasets_v2/pitcher_appearances.csv.gz',usecols=['game_pk','appearance_id','pitcher_id','game_date','scheduled_start_utc','appearance_order','dataset_split']);assert set(ap.game_pk)==allowed
    ap=ap.merge(ag[['appearance_id','C']],on='appearance_id',how='left');c=json.loads((o/'analysis_contract.json').read_text());ap=ap[ap.game_date.gt(c['reference_through'])].sort_values(['pitcher_id','game_date','scheduled_start_utc','appearance_order']);ap['gap']=(pd.to_datetime(ap.game_date)-pd.to_datetime(ap.groupby('pitcher_id').game_date.shift())).dt.days
    ap['personal_F']=ap.groupby('pitcher_id').C.transform(lambda x:t.recur(x,.7)[0]);a=pd.read_csv(m.pre.PREVIOUS/'cohort_P07.csv.gz',low_memory=False);assert set(a.game_pk)<=allowed
    a=a.merge(ap[['appearance_id','gap','personal_F']],on='appearance_id',validate='one_to_one');a=a[a.in_support&a.gap.gt(0)&a.personal_F.notna()&a.zero.notna()]
    tr=a[a.dataset_split.eq('train')];va=a[a.dataset_split.eq('validation')];H=old.SPECS['P07'][4];pred={name:m.pre.fit_pred(tr,va,old.S+cs,'zero','binary','linear') for name,cs in {'S':[],'SH':H,'SF':['personal_F'],'SHF':H+['personal_F']}.items()}
    m.save([dict(baseline=x,model=y,train=len(tr),validation=len(va),**m.boot(va.zero,pred[x],pred[y],va.pitcher,'binary')) for x,y in [('S','SH'),('S','SF'),('SH','SHF')]],o,'P07_personal_incremental.csv')
    print('diagnostics complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
