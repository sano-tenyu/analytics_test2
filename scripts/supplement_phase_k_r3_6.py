"""Predeclared supplementary stability, fixed-component removal, and decision opportunities."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
import run_phase_k_r3_6 as m
import run_phase_k_r3_3 as old

def main(o):
    contract=json.loads((o/'analysis_contract.json').read_text());v=pd.read_csv(o/'allowed_games.csv');ids=set(v.game_pk)
    d=joblib.load(o/'prepared.joblib');m.assert_scope(d,ids)
    hist=pd.read_csv(o/'history_features.csv.gz',usecols=m.KEY+['residual_history'])
    d=d.merge(hist,on=m.KEY,validate='one_to_one')
    first=pd.read_csv(o/'official_event_values.csv.gz',usecols=m.KEY+['event_type','appearance_id','event_order','half_id','home_sign','WPA_independent','RE24_reference']).sort_values(['game_pk','event_order'])
    origin=first.drop_duplicates(m.KEY)[m.KEY+['event_type']];d=d.merge(origin,on=m.KEY,validate='one_to_one')
    valid=d.event_type.eq('pitch')&d.pitcher_id.eq(pd.to_numeric(d.pitcher_start,errors='coerce'))&d.batter_id.eq(pd.to_numeric(d.batter_start,errors='coerce'))
    common=d.completed&valid&d.core_analysis_eligible.eq(True)&d.game_date.gt(contract['warmup_through'])&d[['F01','F02','F05-A','residual_history']].notna().all(axis=1)
    norm=pd.read_csv(o/'normalization_comparison.csv');sw=norm.loc[norm.method.eq('N02')&norm.metric.eq('WPA'),'scale'].item();sr=norm.loc[norm.method.eq('N02')&norm.metric.eq('RE24'),'scale'].item()
    pars=json.loads((o/'feature_parameters.json').read_text());high=pars['high_RE_q75']
    alpha=pd.Series(np.select([d.WE.lt(.1)|d.WE.gt(.9),d.inning.ge(7)&d.WE.between(.35,.65),d.RE.ge(high)],[.2,.8,.3],default=.5),index=d.index).where(d.WE.notna()&d.RE.notna())
    w=d.WPA/sw;r=d.RE24/sr;L=np.sqrt(d.LI);U=4*d.WE*(1-d.WE)
    def hist5(c):return sum((c*d.home_sign).groupby(d.game_pk).shift(j) for j in range(1,6))*d.home_sign
    formulas={'fixed_remove_WPA':(1-alpha)*r*L,'fixed_remove_RE24':alpha*w*L,'fixed_remove_LI':alpha*w+(1-alpha)*r,'fixed_remove_WE':(.5*w+.5*r)*L,'fixed_remove_RE':m.composite(w,r,pd.Series(np.select([d.WE.lt(.1)|d.WE.gt(.9),d.inning.ge(7)&d.WE.between(.35,.65)],[.2,.8],default=.5),index=d.index).where(d.WE.notna()),li=d.LI,gamma=.5)}
    # For no WE retain RE-based .3/.7 regime; omit WE condition only.
    formulas['fixed_remove_WE']=m.composite(w,r,pd.Series(np.where(d.RE.ge(high),.3,.5),index=d.index).where(d.RE.notna()),li=d.LI,gamma=.5)
    for name,x in formulas.items():d[name]=hist5(x)
    score='J_Y_score_1';use=d[common&d[score].notna()];tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')]
    pred={name:m.fit_pred(tr,va,m.S+cols,score,'binary','linear') for name,cols in {'B0':[],'B4':['F03-C'],'B6':['F05-A'],'B11':['WE_U','RE_sq','LI_sqrt','U_RE'],**{name:[name] for name in formulas}}.items()}
    rows=[]
    for name in formulas:rows.append(dict(baseline='B6',model=name,mode='fixed formula parameters; prediction model refitted',**old.boot(va[score].to_numpy(float),pred['B6'],pred[name],va.game_pk.to_numpy(),'binary')))
    for name in ['B4','B6']:rows.append(dict(baseline='B11',model=name,mode='current-state-only comparator',**old.boot(va[score].to_numpy(float),pred['B11'],pred[name],va.game_pk.to_numpy(),'binary')))
    r0=pd.DataFrame(rows);r0['q_value']=old.bh(r0.p_value);m.save(r0,o,'fixed_component_ablation.csv')
    # Distinct training windows and modest whole-game refit bootstrap.
    dates=sorted(tr.game_date.unique());st=[]
    for label,fit in [('full',tr),('first_two_thirds',tr[tr.game_date.le(dates[int(len(dates)*2/3)])]),('last_two_thirds',tr[tr.game_date.ge(dates[int(len(dates)/3)])])]:
        a=m.fit_pred(fit,va,m.S,score,'binary','linear');b=m.fit_pred(fit,va,m.S+['F03-C'],score,'binary','linear')
        st.append(dict(window=label,train=len(fit),validation=len(va),sign_agreement=np.mean(np.sign(b-a)==np.sign(pred['B4']-pred['B0'])),**old.boot(va[score].to_numpy(float),a,b,va.game_pk.to_numpy(),'binary')))
    m.save(st,o,'training_window_stability.csv')
    rng=np.random.default_rng(m.SEED);games=tr.game_pk.unique();by={k:x for k,x in tr.groupby('game_pk')};rows=[]
    for i in range(12):
        fit=pd.concat([by[k] for k in rng.choice(games,len(games),replace=True)],ignore_index=True)
        a=m.fit_pred(fit,va,m.S,score,'binary','linear');b=m.fit_pred(fit,va,m.S+['F03-C'],score,'binary','linear')
        rows.append(dict(rep=i,train=len(fit),loss_difference=m.loss(va[score],b,'binary')-m.loss(va[score],a,'binary'),sign_agreement=np.mean(np.sign(b-a)==np.sign(pred['B4']-pred['B0'])),mean_abs_M=np.abs(b-a).mean()))
    m.save(rows,o,'training_game_bootstrap.csv')
    # Half/appearance histories are observed separately, with their own eligibility.
    rows=[]
    for c in ['previous_half','previous_appearance']:
        use0=use[use[c].notna()];t=use0[use0.dataset_split.eq('train')];z=use0[use0.dataset_split.eq('validation')]
        if len(t)<100 or len(z)<100:continue
        a=m.fit_pred(t,z,m.S,score,'binary','linear');b=m.fit_pred(t,z,m.S+[c],score,'binary','linear')
        rows.append(dict(history=c,target=score,train=len(t),validation=len(z),**old.boot(z[score].to_numpy(float),a,b,z.game_pk.to_numpy(),'binary')))
    m.save(rows,o,'half_appearance_history_results.csv')
    # Decision availability: full sealed official event ledger; no choice-set denominator inferred.
    full=pd.read_csv(m.PREV/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','event_id','event_type','play_result','appearance_id','is_physical_pitch','pa_terminal']);m.assert_scope(full,ids)
    full=full.merge(v[['game_pk','dataset_split']],on='game_pk',validate='many_to_one')
    m.save(full.groupby(['dataset_split','event_type'],dropna=False).size().reset_index(name='n'),o,'official_event_type_counts.csv')
    m.save(full.groupby(['dataset_split','play_result'],dropna=False).size().reset_index(name='n'),o,'official_play_type_counts.csv')
    full['selected_for_value']=full.event_id.isin(pd.read_csv(o/'official_event_values.csv.gz',usecols=['event_id']).event_id)
    full[['game_pk','event_id','event_type','play_result','selected_for_value']].to_csv(o/'official_event_scope.csv.gz',index=False)
    # Next personal appearance: strict event coverage, train and validation in chronological order.
    a=pd.read_csv(m.PREV/'05_reconstructed_datasets_v2/pitcher_appearances.csv.gz',usecols=['game_pk','appearance_id','pitcher_id','game_date','scheduled_start_utc','appearance_order','dataset_split','official_starter','official_runs']);m.assert_scope(a,ids)
    # Fielding perspective; RE24 known across inning resets because events are computed separately.
    first['w_field']=-first.home_sign*0 # overwritten below: home WPA sign into fielding perspective
    first['w_field']=-first.home_sign*first.WPA_independent;first['r_field']=-first.RE24_reference
    ag=first.groupby('appearance_id').agg(n=('event_order','size'),w_n=('w_field','count'),r_n=('r_field','count'),w=('w_field','sum'),r=('r_field','sum')).reset_index()
    ag['F']=.5*(ag.w/sw+ag.r/sr);ag['F']=ag.F.where(ag.n.eq(ag.w_n)&ag.n.eq(ag.r_n))
    a=a.merge(ag[['appearance_id','F']],on='appearance_id',how='left',validate='one_to_one').sort_values(['pitcher_id','game_date','scheduled_start_utc','appearance_order'])
    a['last_appearance_F']=a.groupby('pitcher_id').F.shift();a['last_date']=a.groupby('pitcher_id').game_date.shift();a.loc[a.last_date.eq(a.game_date),'last_appearance_F']=np.nan
    # P07 outcome target excludes responsibility ambiguity; use its observed actual run label.
    p7=pd.read_csv(m.PREVIOUS/'cohort_P07.csv.gz',low_memory=False);m.assert_scope(p7,ids)
    a=p7.merge(a[['appearance_id','last_appearance_F']],on='appearance_id',validate='one_to_one');a=a[a.in_support&a.last_appearance_F.notna()&a.game_date.gt(contract['warmup_through'])&a.zero.notna()]
    t=a[a.dataset_split.eq('train')];z=a[a.dataset_split.eq('validation')]
    rr=[]
    if len(t)>=100 and len(z)>=100:
        a0=m.fit_pred(t,z,old.S,'zero','binary','linear');b=m.fit_pred(t,z,old.S+['last_appearance_F'],'zero','binary','linear')
        rr.append(dict(history='prior personal appearance',target='P07 actual observed zero runs',train=len(t),validation=len(z),**old.boot(z.zero.to_numpy(float),a0,b,z.pitcher_id.to_numpy(),'binary')))
    m.save(rr if rr else [dict(history='prior personal appearance',target='P07 actual observed zero runs',train=len(t),validation=len(z),status='insufficient observed complete event coverage')],o,'personal_appearance_prediction.csv')
    print('supplement complete',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
