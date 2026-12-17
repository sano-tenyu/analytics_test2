"""K-R1: read existing results only. No training, inference or feature generation."""
from pathlib import Path
import argparse, ast, csv, hashlib, json, subprocess, sys, unittest
import numpy as np
import pandas as pd

KEY=['game_pk','at_bat_number','pitch_number']
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()

def git(*args):return subprocess.check_output(['git',*args],cwd=REPO,text=True).strip()
def refs():return git('for-each-ref','--format=%(refname) %(objectname)','refs/heads')
def read(path,**kw):return pd.read_csv(path,float_precision='round_trip',low_memory=False,**kw)
def primary_rows(reg,perf):
    x=reg[['series_id','primary_metric']].merge(perf,on='series_id',validate='one_to_many')
    x=x[x.metric.eq(x.primary_metric)].copy()
    if len(x)!=len(reg) or x.series_id.duplicated().any():raise ValueError('primary metric coverage')
    return x.drop(columns='primary_metric')

def status_period(rows):
    if not len(rows):return '未実施'
    if len(rows)!=3:return '不完全'
    return '基準内' if (rows.sign_agreement.ge(.8)&rows.spearman.ge(.5)).all() else '基準未達'

def primary_loss(d,column,metric):
    y=d.y_true.to_numpy();p=d[column].to_numpy();w=d.den.to_numpy()
    if metric=='log_loss':
        p=np.clip(p,1e-15,1-1e-15);v=-(y*np.log(p)+(1-y)*np.log1p(-p))
    elif metric=='mae':v=abs(y-p)
    elif metric=='rmse':v=(y-p)**2
    else:raise ValueError(metric)
    value=np.average(v,weights=w)
    return np.sqrt(value) if metric=='rmse' else value

def same_target(a,b):
    d=a.merge(b,on=KEY,suffixes=('_a','_b'),validate='one_to_one')
    if not np.array_equal(d.y_true_a,d.y_true_b) or not np.array_equal(d.den_a,d.den_b):raise ValueError('unlike Y or opportunity denominator')
    return d

def snapshot(paths):return {str(p):digest(p) for p in paths if p.is_file()}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path);args=ap.parse_args()
    if git('branch','--show-current')!='development_9':raise ValueError('development_9 required')
    k=(REPO/'output/phase_k_m_indicator_validation_20261216').resolve()
    out=args.output or k.parent/'phase_k_r1_diagnostic_review_20261216'
    if out.exists():raise FileExistsError('Use an unused output path; originals never overwritten')
    initial_refs=refs();head=git('rev-parse','HEAD');initial_status=git('status','--short')
    protected=json.loads((k/'protected_files.json').read_text())
    old_paths=[Path(p) for p in protected]+list(k.rglob('*'))+[REPO/p for p in git('ls-files').splitlines() if p!='README.md']
    before=snapshot(dict.fromkeys(old_paths));old_readme=(REPO/'README.md').read_bytes()
    if any(digest(REPO/p)!=h for p,h in json.loads((k/'code_fingerprints.json').read_text()).items()):raise ValueError('K code fingerprint mismatch')
    out.mkdir(parents=True)
    link=REPO/'output'/out.name
    if link!=out:
        if link.exists() or link.is_symlink():raise FileExistsError(link)
        link.symlink_to(out,target_is_directory=True)
    def js(name,value):(out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,default=lambda x:int(x) if isinstance(x,np.integer) else float(x) if isinstance(x,np.floating) else str(x)))
    js('initial_environment.json',dict(branch='development_9',head=head,refs=initial_refs,status=initial_status))
    js('protected_before.json',before)
    (out/'analysis_plan.md').write_bytes((REPO/'docs/phase_k_r1_analysis_plan.md').read_bytes())
    ledger=[];used={};tables={}
    def load(name,root=k):
        path=root/(name+'.csv');d=read(path);d.insert(0,'source_csv_line',np.arange(len(d))+2)
        used[str(path)]=digest(path);tables[str(path)]=dict(rows=len(d),columns=len(d.columns)-1)
        return d
    def save(d,name):d.to_csv(out/(name+'.csv'),index=False,float_format='%.17g')
    def evidence(d,name,keys,root=k):
        for _,r in d.iterrows():
            row=dict(source=str(root/(name+'.csv')),source_sha256=digest(root/(name+'.csv')),source_csv_line=r.get('source_csv_line'),split='validation (reused)',**{c:r.get(c) for c in ['series_id','y','h','s','history','model_family','scope','unit','metric','n','games','n_train','difference','ci_low','ci_high','q_value','conclusion']})
            row['row_key']=';'.join(f'{c}={r.get(c)}' for c in keys);ledger.append(row)
    reg=load('K_series_registry');dec=load('K_indicator_decisions');perf=load('K_performance');basic=load('K_basic');st=load('K_model_state_history_stability');period=load('K_training_period_stability')
    prim=primary_rows(reg,perf);evidence(prim,'K_performance',['series_id','metric']);evidence(reg,'K_series_registry',['series_id'])
    assert len(reg)==391 and reg.series_id.is_unique
    hold=dec[~dec.series_id.isin(reg.series_id)];actual=dec[dec.series_id.isin(reg.series_id)]
    assert len(hold)==1 and hold.series_id.iloc[0]=='decision_M_not_formed'
    assert actual.verdict.value_counts().to_dict()=={'B':373,'C':18}
    save(hold,'decision_withheld_separate')
    frame=reg.drop(columns='source_csv_line').merge(basic[['series_id','n_axis','missing','missing_rate','mean','std','mean_abs','positive','negative','numerical_zero']],on='series_id',validate='one_to_one')
    frame['variance']=frame['std']**2
    frame=frame.merge(prim[['series_id','metric','s_loss','h_loss','difference','ci_low','ci_high','p_value','q_value','conclusion','comparison_family','source_csv_line']],on='series_id',validate='one_to_one').rename(columns={'source_csv_line':'performance_source_csv_line'})
    frame=frame.merge(actual.drop(columns=['source_csv_line','canonical','domain','y','h','unit','scope']),on='series_id',validate='one_to_one')
    acf=load('K_ACF');metrics=load('K_metrics');runs=load('K_runs');bounds=load('K_boundary');paths=load('K_event_path');matched=load('K_ACF_control_matched');cand=load('K_candidates');hperm=load('K_H_permutation_availability');points=load('K_point_metrics')
    for source,d,keys in [('K_basic',basic,['series_id']),('K_training_period_stability',period,['series_id','fold']),('K_model_state_history_stability',st,['reference','comparison']),('K_ACF_control_matched',matched,['series_id','lag','control']),('K_metrics',metrics,['series_id','indicator']),('K_boundary',bounds,['series_id','boundary'])]:evidence(d,source,keys)
    print('Registry and source tables loaded',flush=True)
    # Only sealed K train/validation caches. No models or mixed final-Y input.
    from phase_j.data import load_cache
    tr,_,nowtr=load_cache(k/'train_decorated.joblib');va,_,nowva=load_cache(k/'validation_decorated.joblib')
    for path in ['train_decorated.joblib','validation_decorated.joblib']:used[str(k/path)]=digest(k/path)
    allowed=set(va.game_pk);assert len(allowed)==364 and va.game_date.astype(str).max()[:10]=='2026-08-31'
    assert tr.game_pk.nunique()==1705 and tr.game_date.astype(str).max()[:10]=='2026-08-04'
    audit=[];cache={};group_sets={};unique_pa=set();unique_pitch=set()
    def pair(sid,keep=False):
        if sid in cache:return cache[sid]
        m=reg.set_index('series_id').loc[sid];p=Path(m.path)
        if digest(p)!=m.pair_sha256:raise ValueError('pair hash mismatch')
        ids=read(p,usecols=['game_pk'])
        if not set(ids.game_pk)<=allowed:raise ValueError('pair outside validation partition')
        d=read(p)
        assert not d.duplicated(KEY).any() and d.den.gt(0).all()
        assert np.array_equal(d.M.to_numpy(),(d.p_h-d.p_s).to_numpy())
        assert np.isfinite(d[['y_true','p_s','p_h','M','den']]).all().all()
        used[str(p)]=m.pair_sha256
        if keep:cache[sid]=d
        return d
    for i,m in reg.iterrows():
        d=pair(m.series_id);p=prim[prim.series_id.eq(m.series_id)].iloc[0]
        err=max(abs(primary_loss(d,'p_s',m.primary_metric)-p.s_loss),abs(primary_loss(d,'p_h',m.primary_metric)-p.h_loss))
        assert err<1e-10 and len(d)==m.n
        assert np.isclose(d.M.mean(),basic.set_index('series_id').loc[m.series_id,'mean'],atol=1e-13)
        keyset=set(map(tuple,d[KEY].to_numpy()));group_sets.setdefault((m.scope,m.y,str(m.h)),[]).append((m.series_id,keyset))
        unique_pa.update(zip(d.game_pk,d.at_bat_number))
        unique_pitch.update(tuple(x) for x in d.loc[d.pitch_number.gt(0),KEY].to_numpy())
        audit.append(dict(series_id=m.series_id,n=len(d),games=d.game_pk.nunique(),denominator=d.den.sum(),unit=m.unit,max_primary_loss_error=err,sha_verified=True,validation_only=True,key_unique=True,M_exact=True))
        if i%70==0:print('Verified saved predictions',i+1,391,flush=True)
    save(pd.DataFrame(audit),'prediction_reconciliation')
    coverage=[]
    for _,m in reg.iterrows():
        sid=m.series_id;alternatives=reg[reg.y.eq(m.y)&reg.h.astype(str).eq(str(m.h))&reg.s.eq(m.s)&reg.history.eq(m.history)&reg.scope.eq(m.scope)&reg.model_family.ne(m.model_family)]
        directed=pd.DataFrame();sym=pd.DataFrame()
        if len(alternatives):
            other=alternatives.iloc[0].series_id
            directed=st[st.reference.eq(sid)&st.comparison.eq(other)]
            sym=st[(st.reference.eq(sid)&st.comparison.eq(other))|(st.reference.eq(other)&st.comparison.eq(sid))]
        per=period[period.series_id.eq(sid)];a=acf[acf.series_id.eq(sid)&acf.source.eq('observed')&acf.boundary.eq('all')];met=metrics[metrics.series_id.eq(sid)]
        coverage.append(dict(series_id=sid,model_comparison='実施済み' if len(sym) else '未実施' if len(alternatives) else '対象外（他系列なし）',model_lookup_direction_available=bool(len(directed)),model_sign_agreement=sym.sign_agreement.iloc[0] if len(sym) else np.nan,model_spearman=sym.spearman.iloc[0] if len(sym) else np.nan,training_comparisons=len(per),training_status=status_period(per),acf_status='実施済み' if len(a) else '未実施',acf_lag1=a.loc[a.lag.eq(1),'effect'].iloc[0] if a.lag.eq(1).any() else np.nan,indicator_status='実施済み' if len(met) else '未実施',indicator_rows=len(met),missing_work='条件付きH情報量・因果/心理・学習不確実性・未使用データ再現は未検証'))
    cv=pd.DataFrame(coverage);frame=frame.merge(cv,on='series_id',validate='one_to_one')
    observed=acf[acf.source.eq('observed')&acf.boundary.eq('all')]
    frame['ACF_observed_lags_1_10']=frame.series_id.map({sid:json.dumps({int(row.lag):row.effect for row in g.itertuples()},allow_nan=True) for sid,g in observed.groupby('series_id')}).fillna('未実施')
    frame['indicator_correlations']=frame.series_id.map({sid:json.dumps({row.indicator:dict(pearson=row.effect,spearman=row.spearman,n=row.n,time=row.time) for row in g.itertuples()},ensure_ascii=False,allow_nan=True) for sid,g in metrics.groupby('series_id')}).fillna('未実施')
    runstats=runs.groupby('series_id').agg(n_runs=('length','size'),median_length=('length','median'),max_length=('length','max'),left_censored=('left_censored','sum'),right_censored=('right_censored','sum')).reset_index()
    frame['observed_runs']=frame.series_id.map({row.series_id:json.dumps(dict(n_runs=row.n_runs,median_length=row.median_length,max_length=row.max_length,left_censored=row.left_censored,right_censored=row.right_censored)) for row in runstats.itertuples()}).fillna('未実施')

    expected=np.where((frame.q_value<.05)&frame.ci_low.gt(0),'C','B')
    assert np.array_equal(frame.verdict,expected)
    frame['main_problem']=np.where(frame.verdict.eq('C'),'主損失増加（原因未確定）',np.where(frame.conclusion.eq('lower_loss'),'損失減少あり・採用条件の一部未達または未実施','追加予測価値未確認'))
    frame['sample_unit']=np.where(frame.scope.eq('NOW'),'physical pitch','PA anchor')
    frame['performance_source']='K_performance.csv';save(frame,'specifications_391');save(cv,'criterion_coverage_391')
    save(pd.crosstab(frame.domain,frame.verdict).reset_index(),'verdict_by_domain')
    save(frame.groupby(['domain','scope','model_family','conclusion'],dropna=False).size().reset_index(name='specifications'),'performance_by_domain_model')
    save(frame[frame.verdict.eq('C')],'C_18_details');save(frame[frame.conclusion.eq('lower_loss')],'improvements_all_19')
    save(frame.groupby(['domain','history','model_family','verdict']).size().reset_index(name='count'),'verdict_concentration')
    save(frame.groupby('comparison_family').agg(specifications=('series_id','size'),lower_loss=('conclusion',lambda v:(v=='lower_loss').sum()),higher_loss=('conclusion',lambda v:(v=='higher_loss').sum())).reset_index(),'multiplicity_families')
    overlap=[]
    for group,items in group_sets.items():
        ref,a=items[0]
        for sid,b in items[1:]:overlap.append(dict(scope=group[0],y=group[1],h=group[2],reference=ref,comparison=sid,n_reference=len(a),n_comparison=len(b),intersection=len(a&b),jaccard=len(a&b)/len(a|b)))
    save(pd.DataFrame(overlap),'cohort_overlap')
    del group_sets
    # Stored prediction diagnostics: no fresh predictions and no new tests of significance.
    state=[]
    for _,a in reg[reg.s.eq('S0')].iterrows():
        for _,b in reg[reg.s.isin(['S2','S3','NOW'])&reg.y.eq(a.y)&reg.h.astype(str).eq(str(a.h))&reg.history.eq(a.history)&reg.scope.eq(a.scope)&reg.model_family.eq(a.model_family)].iterrows():
            x=pair(a.series_id);y=pair(b.series_id);d=same_target(x,y)
            if len(d)==0:continue
            da=d.rename(columns={c+'_a':c for c in ['y_true','den','p_s','p_h']});db=d.rename(columns={c+'_b':c for c in ['y_true','den','p_s','p_h']})
            # Select only renamed relevant columns; no duplicate names.
            sa=primary_loss(da,'p_s',a.primary_metric);ha=primary_loss(da,'p_h',a.primary_metric);sb=primary_loss(db,'p_s',a.primary_metric);hb=primary_loss(db,'p_h',a.primary_metric)
            state.append(dict(reference=a.series_id,comparison=b.series_id,y=a.y,h=a.h,scope=a.scope,history=a.history,model_family=a.model_family,metric=a.primary_metric,n=len(d),baseline_S0_loss=sa,baseline_detailed_S_loss=sb,baseline_difference=sb-sa,history_gain_S0=ha-sa,history_gain_detailed=hb-sb,interpretation='same-key descriptive diagnostics; not conditional information or causal test'))
    save(pd.DataFrame(state),'state_common_cohort_diagnostics')
    from history_models.design import HSETS
    hrows=[];hshare=[]
    for h in [f'H{i}' for i in range(1,8)]:
        for c in HSETS[h]:hrows.append(dict(H=h,feature=c,source='src/history_models/design.py:HSETS',generated=False))
        for h2 in [f'H{i}' for i in range(1,8)]:
            a,b=set(HSETS[h]),set(HSETS[h2]);hshare.append(dict(H=h,H2=h2,n=len(a),n2=len(b),shared=len(a&b),jaccard=len(a&b)/len(a|b)))
    save(pd.DataFrame(hrows),'H1_H7_existing_definitions');save(pd.DataFrame(hshare),'H_feature_overlap')
    features=sorted(set(sum((HSETS[f'H{i}'] for i in range(1,8)),[])))
    hs=[];corr=[]
    for part,p in [('train',tr),('validation',va)]:
        q=p.loc[p.J_anchor.eq(True)]
        for c in features:
            if c not in q:hs.append(dict(partition=part,column=c,status='not in decorated cache'));continue
            v=pd.to_numeric(q[c],errors='coerce');hs.append(dict(partition=part,column=c,rows=len(v),missing=v.isna().sum(),missing_rate=v.isna().mean(),nonzero_observed=v.dropna().ne(0).mean(),unique_observed=v.nunique(),status='existing value; nonzero is not universal event occurrence'))
        if part=='train':
            cols=[c for c in features if c in q];cc=q[cols].apply(pd.to_numeric,errors='coerce').corr(method='spearman')
            for i,c in enumerate(cols):
                for d in cols[i+1:]:
                    if pd.notna(cc.loc[c,d]):corr.append(dict(a=c,b=d,spearman=cc.loc[c,d],n_pair=q[[c,d]].notna().all(axis=1).sum(),split='train',causal=False))
    save(pd.DataFrame(hs),'H_existing_missingness_frequency');save(pd.DataFrame(corr),'H_train_correlations')
    # FF same 27,587 physical pitches, annotate existing pre-pitch covariates only.
    sid='K_NOW_FF_velocity_h1_NOW_H7_linear';other=sid.replace('linear','hist')
    aa=pair(sid,True);bb=pair(other,True);ff=same_target(aa,bb)
    assert len(ff)==27587
    ctx=nowva[KEY+['balls','strikes','pitcher_pitch_count_before','pitcher_start','batter_start','stand','p_throws','venue_id','previous_pitch_type']]
    ff=ff.merge(ctx,on=KEY,validate='one_to_one')
    signs=lambda v:np.where(abs(v)<=1e-12,0,np.sign(v))
    ff['sign_agree']=signs(ff.M_a)==signs(ff.M_b)
    ff['count_label']=ff.balls.astype(str)+'-'+ff.strikes.astype(str)
    ff['prior_pitch_count_band']=pd.cut(ff.pitcher_pitch_count_before,[-1,19,49,79,np.inf],labels=['0-19','20-49','50-79','80+'])
    ff['absM_ridge_quartile']=pd.qcut(ff.M_a.abs().rank(method='first'),4,labels=['Q1','Q2','Q3','Q4'])
    strata=[]
    for c in ['count_label','prior_pitch_count_band','pitcher_start','batter_start','stand','p_throws','venue_id','absM_ridge_quartile']:
        for val,g in ff.groupby(c,observed=True,dropna=False):
            strata.append(dict(group=c,level=val,n_pitches=len(g),n_PA=len(g[['game_pk','at_bat_number']].drop_duplicates()),games=g.game_pk.nunique(),sign_agreement=g.sign_agree.mean(),disagreements=(~g.sign_agree).sum(),mean_M_ridge=g.M_a.mean(),mean_M_hgb=g.M_b.mean(),mean_abs_M_ridge=g.M_a.abs().mean(),mean_abs_M_hgb=g.M_b.abs().mean(),observed_velocity_kmh=g.y_true_a.mean(),M_positive_ridge=g.M_a.gt(1e-12).mean(),M_positive_hgb=g.M_b.gt(1e-12).mean(),diagnostic_only=True))
    save(pd.DataFrame(strata),'FF_sign_disagreement_strata');save(ff[KEY+['M_a','M_b','sign_agree','count_label','prior_pitch_count_band','pitcher_start','batter_start','absM_ridge_quartile']],'FF_same_pitch_sign_audit')
    ffsummary=dict(n_pitches=len(ff),n_PA=len(ff[['game_pk','at_bat_number']].drop_duplicates()),games=ff.game_pk.nunique(),sign_agreement=ff.sign_agree.mean(),disagreements=(~ff.sign_agree).sum(),pearson=ff.M_a.corr(ff.M_b),spearman=ff.M_a.corr(ff.M_b,method='spearman'),mean_M_ridge=ff.M_a.mean(),mean_M_hgb=ff.M_b.mean(),mean_abs_M_ridge=ff.M_a.abs().mean(),mean_abs_M_hgb=ff.M_b.abs().mean(),player_equal_weight_sign_agreement=ff.groupby('pitcher_start').sign_agree.mean().mean(),unit='km/h',current_pitch_type='target condition FF; not explanatory feature')
    js('FF_same_pitch_summary.json',ffsummary)
    save(frame[frame.y.eq('FF_velocity')|frame.y.eq('zone')],'pitcher_FF_zone_all_specs');save(period[period.series_id.eq(sid)],'FF_existing_training_stability')
    # Detailed two PA gains, preserving outcome/denominator units.
    gain_ids=['K_PA_swing_h3_S0_H7_linear','K_PA_whiff_h1_S0_H7_linear']
    gains=frame[frame.series_id.isin(gain_ids)].copy();assert len(gains)==2
    gains['loss_reduction_percent']=-100*gains.difference/gains.s_loss
    save(gains,'batter_two_improvements')
    save(frame[frame.y.isin(['swing','whiff'])&frame.scope.eq('PA')],'batter_two_gain_sensitivities')
    outcomes=load('K_outcome_groups');rel=load('K_relationship')
    save(outcomes[outcomes.series_id.isin(gain_ids+[sid,other])],'behavior_actual_outcome_groups');save(rel[rel.series_id.isin(gain_ids+[sid,other])],'behavior_actual_residual_relations')
    evidence(outcomes[outcomes.series_id.isin(gain_ids+[sid,other])],'K_outcome_groups',['series_id','group','level']);evidence(rel[rel.series_id.isin(gain_ids+[sid,other])],'K_relationship',['series_id'])
    # Temporal summaries and candidate sensitivity. No new thresholds.
    save(acf[acf.source.eq('observed')&acf.boundary.eq('all')],'observed_ACF_lags_1_10');save(matched,'matched_endpoint_controls');save(bounds,'boundary_sign_flips');save(paths,'event_updated_M_paths');save(hperm,'H_permutation_effective_coverage')
    save(runs.groupby('series_id').agg(n_runs=('length','size'),median_length=('length','median'),max_length=('length','max'),left_censored=('left_censored','sum'),right_censored=('right_censored','sum')).reset_index(),'observed_runs_censoring')
    candidate_counts=cand.groupby(['series_id','method','parameter']).size().reset_index(name='candidates');save(candidate_counts,'candidate_parameter_counts')
    agreements=[]
    for (s,method),g in cand.groupby(['series_id','method']):
        pp=list(g.parameter.unique())
        if len(pp)==2:
            a=set(map(tuple,g.loc[g.parameter.eq(pp[0]),KEY].to_numpy()));b=set(map(tuple,g.loc[g.parameter.eq(pp[1]),KEY].to_numpy()))
            agreements.append(dict(series_id=s,method=method,parameter_a=pp[0],parameter_b=pp[1],n_a=len(a),n_b=len(b),intersection=len(a&b),jaccard=len(a&b)/len(a|b) if a|b else np.nan))
    save(pd.DataFrame(agreements),'candidate_parameter_agreement')
    j=k.parent/'phase_j_temporal_intervention_behavior_20261216';events=load('origin_events_validation',j/'J3');ecols=[c for c in events if c not in ['game_pk','at_bat_number','source_csv_line']]
    e=events.drop(columns='source_csv_line');ce=cand.merge(e,on=['game_pk','at_bat_number'],how='left',validate='many_to_one');ce['any_documented_event']=ce[ecols].eq(1).any(axis=1)
    correspondence=[]
    for (s,m,p),g in ce.groupby(['series_id','method','parameter']):
        correspondence.append(dict(series_id=s,method=m,parameter=p,n_candidates=len(g),any_documented_event=g.any_documented_event.sum(),fraction_with_any_event=g.any_documented_event.mean(),PA_history_shared_across_pitch_candidates=True,interpretation='descriptive anchor coincidence; not correctness or false-positive estimate'))
    save(pd.DataFrame(correspondence),'candidate_existing_event_correspondence')
    save(metrics,'legacy_indicator_correlations');save(load('K_decision_opportunity_audit'),'decision_denominator_audit');save(load('K_decision_input_fields'),'decision_existing_fields');save(load('K_other_decision_availability'),'other_decisions_record_availability')
    save(load('behavior_observation_rates'),'future_behavior_observation_rates');save(load('K_data_scope_counts'),'data_scope');save(load('K_36_hypotheses_correspondence'),'F_J_K_36_correspondence')
    save(load('behavior_comparisons',j/'J3'),'J_existing_behavior_comparisons')
    save(load('training_cv_metrics'),'existing_training_CV_metrics')
    save(load('i_history_feature_sets',k.parent/'phase_i_existing_model_comparison_20261211'),'I_existing_history_feature_sets')
    # Existing audit results are references, not rerun training-bearing tests.
    for n in ['K_final_checks','K_saved_model_replay','K_bootstrap_seed_sensitivity','K_player_cluster_loss_sensitivity']:save(load(n),n+'_reference')
    save(pd.DataFrame(ledger),'evidence_ledger')
    js('read_sources.json',dict(inputs=used,tables=tables,mandatory_full_documents={str(REPO/'docs'/p):digest(REPO/'docs'/p) for p in ['phase_k_results.md','phase_k_handoff.md','phase_k_analysis_plan.md']}))
    summary=dict(specifications=len(frame),held_decision=len(hold),verdicts=frame.verdict.value_counts().to_dict(),primary=len(frame[frame.primary]),auxiliary=len(frame[~frame.primary]),performance=frame.conclusion.value_counts().to_dict(),training_status=cv.training_status.value_counts().to_dict(),model_lookup_missing_with_symmetric_result=int((~cv.model_lookup_direction_available&cv.model_comparison.eq('実施済み')).sum()),unique_validation_PA=len(unique_pa),unique_validation_physical_pitches=len(unique_pitch),domain_verdict=pd.crosstab(frame.domain,frame.verdict).to_dict(),FF=ffsummary,initial_refs=initial_refs,head=head,protected_files=len(before))
    js('diagnostic_summary.json',summary)
    print(json.dumps(summary,ensure_ascii=False,default=str),flush=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4))
    for y in ['swing','whiff']:
        q=frame[frame.scope.eq('PA')&frame.y.eq(y)&frame.s.eq('S0')&frame.history.eq('H7')&frame.model_family.eq('linear')].copy();q['h_num']=pd.to_numeric(q.h);q=q.sort_values('h_num')
        ax.errorbar(q.h_num,q.difference,yerr=[q.difference-q.ci_low,q.ci_high-q.difference],marker='o',capsize=2,label=y)
    ax.axhline(0,color='gray');ax.set(xlabel='Individual future PA h (h=1 current)',ylabel='Log Loss(S+H) - Log Loss(S)',title='Existing validation predictions: reused 364 games');ax.legend();fig.tight_layout();fig.savefig(out/'batter_gain_horizons.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4));groups=pd.DataFrame(strata);q=groups[groups.group.eq('prior_pitch_count_band')];ax.bar(q.level,q.sign_agreement);ax.axhline(.8,color='red',linestyle='--',label='K operational screen (not flow threshold)');ax.set(ylim=(0,1),xlabel='Prior pitch count',ylabel='Ridge/HGB M sign agreement',title='Same FF pitches: descriptive, unequal subgroup sizes');ax.legend();fig.tight_layout();fig.savefig(out/'FF_sign_by_prior_pitches.png',dpi=160);plt.close(fig)
    # Pure diagnostic tests only.
    suite=unittest.defaultTestLoader.discover(str(REPO/'tests'),pattern='test_phase_k_r1.py')
    with (out/'diagnostic_tests.log').open('w') as f:result=unittest.TextTestRunner(stream=f,verbosity=2).run(suite)
    if not result.wasSuccessful():raise AssertionError('diagnostic tests failed')
    js('test_summary.json',dict(run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),old_K_test_results='reference only: K_test_summary.json; not rerun'))
    changed=[p for p,h in before.items() if not Path(p).is_file() or digest(p)!=h]
    assert not changed and refs()==initial_refs and (REPO/'README.md').read_bytes().startswith(old_readme)
    js('preservation_audit.json',dict(protected_files=len(before),changed=changed,branch=git('branch','--show-current'),head=head,refs_unchanged=refs()==initial_refs,source_models_loaded=0,new_training_calls=0,new_predictions=0,new_features=0,final_test_Y_parsed=0,old_K_test_summary=json.loads((k/'K_test_summary.json').read_text()),K_R2_K_R3_L_executed=False))
    print('K-R1 diagnostics completed:',out,flush=True)

if __name__=='__main__':main()
