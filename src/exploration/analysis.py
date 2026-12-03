"""Phase F execution, audits, estimates and handoff artifacts."""
from pathlib import Path
from statistics import NormalDist
import hashlib,json,sys,platform,time
import numpy as np
import pandas as pd
from dataset import Dataset,K
from hypotheses import build_cases,MIN_STATE,EXTRA_STATE,AUX
from comparison import compare,balance,bh_adjust,cluster_interval


def write(frame,output,name):
    path=output/(name+'.csv');tmp=path.with_suffix('.tmp');frame.to_csv(tmp,index=False,float_format='%.12g');tmp.replace(path)


def describe(data,columns,role,population):
    rows=[]
    for column in columns:
        if column not in data:continue
        series=pd.to_numeric(data[column],errors='coerce');values=series.dropna()
        rows.append(dict(population=population,role=role,column=column,n=len(series),available=len(values),missing=series.isna().sum(),missing_rate=series.isna().mean(),mean=values.mean(),median=values.median(),std=values.std(),variance=values.var(),minimum=values.min(),q05=values.quantile(.05),q25=values.quantile(.25),q75=values.quantile(.75),q95=values.quantile(.95),maximum=values.max(),unique=values.nunique()))
    return rows


def paired_compare(case):
    data=case.data.dropna(subset=['exposure','outcome',case.pair_key]).copy()
    count=pd.crosstab(data[case.pair_key],data.exposure).reindex(columns=[0,1],fill_value=0)
    valid=count.index[count.eq(1).all(axis=1)]
    data=data[data[case.pair_key].isin(valid)]
    if not len(data):return dict(method='paired',status='insufficient_data',effect=np.nan,n_A=0,n_B=0,n_A_before=0,n_B_before=0,n_games=0,ci_low=np.nan,ci_high=np.nan,se=np.nan,p_value=np.nan),data
    pairs=data.pivot(index=case.pair_key,columns='exposure',values='outcome');diff=pairs[1]-pairs[0]
    game=data.drop_duplicates(case.pair_key).set_index(case.pair_key).game_pk.reindex(diff.index)
    result=cluster_interval((diff-diff.mean()).to_numpy()/len(diff),game.to_numpy(),diff.mean())
    result.update(method='paired_event_fixed',status='estimated' if len(diff)>=30 and result['n_games']>=20 else 'insufficient_data',n_A=len(diff),n_B=len(diff),n_A_before=int(case.data.exposure.eq(1).sum()),n_B_before=int(case.data.exposure.eq(0).sum()),mean_A=pairs[1].mean(),mean_B=pairs[0].mean(),excluded_support=int(case.data.exposure.notna().sum()-len(data)),n_strata=len(diff),max_weight=1/len(diff))
    data['_weight']=1/len(diff)
    return result,data


def audit_global(ds):
    base=ds.base;e2=ds.e2
    records=[]
    def record(label,actual,expected):records.append(dict(check=label,actual=actual,expected=expected,passed=bool(actual==expected)))
    p=pd.read_csv(base/'sequence_build_20261127/research_pa_2026_sequence.csv',usecols=K+['is_completed'])
    record('all_observed_PA',len(p),184288);record('all_games',p.game_pk.nunique(),2429);record('completed_PA',p.is_completed.sum(),183849);record('PA_duplicate_keys',p.duplicated(K).sum(),0)
    record('PA_chronology',p.sort_values(K).groupby('game_pk').at_bat_number.diff().le(0).sum(),0)
    for split,n in [('train',1705),('validation',364),('test',360)]:record('split_'+split,ds.split.dataset_split.eq(split).sum(),n)
    record('split_unique',ds.split.game_pk.is_unique,True);record('dates_not_split',ds.split.groupby('game_date').dataset_split.nunique().max(),1)
    for name,col,expected in [('analysis_eligibility_2026','core_analysis_eligible',148738),('we_wpa_supplemented_2026','wpa_batting',183675),('re24_pa_rebuilt_2026','re24',183832)]:
        # Nonmissing availability is a quality audit only. No held-out outcome distribution is computed.
        q=pd.read_csv(e2/(name+'.csv'),usecols=K+[col]);actual=q[col].eq(True).sum() if col=='core_analysis_eligible' else q[col].notna().sum();record(name+'_availability',actual,expected)
    rows=0
    for chunk in pd.read_csv(ds.root/'statcast_2026_regular_season_raw.csv',usecols=['game_pk'],chunksize=100000):rows+=len(chunk)
    record('raw_rows',rows,716792)
    q=pd.read_csv(e2/'analysis_eligibility_2026.csv',usecols=['position_player_pitching_any_in_pa']);record('role_unknown',q.iloc[:,0].isna().sum(),0)
    q=pd.read_csv(e2/'hypothesis_readiness_2026.csv');record('ready',q.readiness_status.eq('ready').sum(),12);record('partial',q.readiness_status.eq('partial').sum(),24)
    return records


def run(data_root,output,seed=20261204,resume=False):
    started=time.time();ds=Dataset(data_root,output);output=ds.output
    protected=[ds.base/'metric_build_20261127/game_split_2026.csv',ds.e2/'analysis_eligibility_2026.csv',ds.e2/'re24_pa_rebuilt_2026.csv',ds.e2/'we_wpa_supplemented_2026.csv']
    def digest(path):
        with path.open('rb') as reader:return hashlib.file_digest(reader,'sha256').hexdigest()
    protected.extend([ds.rebuilt/'state_build_20261127/current_state_S_2026.csv',ds.rebuilt/'history_build_20261127/past_history_H_2026.csv',ds.rebuilt/'future_outcome_build_20261127/future_outcome_Y_2026.csv',ds.e2/'history_metrics_rebuilt_2026.csv'])
    before={str(path):digest(path) for path in protected}
    checks=audit_global(ds)
    cache=output/'cache';cache.mkdir(exist_ok=True)
    fingerprint=hashlib.sha256((json.dumps(before,sort_keys=True)+digest(Path(__file__).with_name('dataset.py'))).encode()).hexdigest()
    marker=cache/'pa_fingerprint.txt';pa_cache=cache/'train_pa.pkl'
    if resume and marker.exists() and marker.read_text()==fingerprint and pa_cache.exists():
        p=pd.read_pickle(pa_cache)
        assert set(p.game_pk)<=ds.train
        ds.loaded_outcome_games.update(p.game_pk.unique())
        ds.manifest.append(dict(source='cache/train_pa.pkl',rows_all_quality_only=np.nan,rows_analysis=len(p),partition='train',analysis_games=p.game_pk.nunique(),keys='game_pk+at_bat_number',outcomes=True))
    else:
        p=ds.assemble_pa();temporary=pa_cache.with_suffix('.tmp');p.to_pickle(temporary);temporary.replace(pa_cache);marker.write_text(fingerprint)
    print('Loaded training PA',len(p),'games',p.game_pk.nunique(),flush=True)
    cases,thresholds,half,events=build_cases(ds,p)
    oldhyp=pd.read_csv(ds.e2/'hypothesis_readiness_2026.csv').set_index('hypothesis_id')
    labels={1:('前回攻撃三者凡退','それ以外'),2:('前回守備三者凡退','無失点・三者凡退以外'),3:('前回守備K≧2','K=0'),4:('前回守備球数下位33%','上位33%'),5:('直前攻撃得点あり','無得点'),6:('初得点','通常追加点'),7:('直前攻撃RISP残塁あり','なし'),8:('RISPから無失点','RISPなし無失点'),9:('暴投による進塁','安打による進塁'),10:('チャンス形成球数下位33%','上位33%'),11:('直前安打出塁','失策出塁'),12:('最終勝者','最終敗者'),13:('追いついた側','追いつかれた側'),14:('先制','逆転'),15:('最大3点差から1点差','直近3PAも1点差'),16:('1点ずつ複数半回','複数得点の半回あり'),17:('本塁打で同点','連打で同点'),18:('先制直後の反撃あり','反撃なし'),19:('過去3PA開始間WE上昇','下降'),20:('連続出塁≧2','0'),21:('同一投手連続K≧2','0'),22:('連続四球≧2','連続被安打≧2'),23:('直前本塁打','その他'),24:('同投手の直前失策出塁','その他'),25:('直近盗塁死あり','なし'),26:('直前本塁打','その他'),27:('同一打者2先行PA凡退','直前出塁'),28:('過去3PA追い上げ','追い上げなし'),29:('同投手の直前失策出塁','その他'),30:('連続被安打後交代','続投'),31:('失点後交代','失点前交代'),32:('途中交代','開始時交代'),33:('連続凡退時の代打','代打なし'),34:('観測初球バント','観測初球通常プレー'),35:('RISP時投手交代','続投'),36:('進塁打','犠牲バント')}
    plans=[]
    for n,c in sorted(cases.items()):
        c.group_A,c.group_B=labels[n]
        plans.append(dict(hypothesis_id=n,description=oldhyp.at[n,'hypothesis_description'],analysis_unit=c.unit,reference_time='6回終了の事後記述' if n==12 else '公式イベント直後' if c.unit in ['official_event','scoring_event','paired_event_team','pitcher_change'] else '攻撃終了後' if n==16 else '最初の観測直前',S='paired physical state' if c.paired else ','.join(MIN_STATE+(['total_score'] if n==16 else [])),H=c.history,Y=c.outcome,group_A=c.group_A,group_B=c.group_B,outcome_unit=c.outcome_unit,thresholds=json.dumps(thresholds.get(str(n))),primary_method='paired event/game difference' if c.paired else 'pooled common-support standardization; minimum 2/group/stratum',notes=c.note,partition='train',n_source=len(c.data),n_no_exposure=c.data.exposure.isna().sum(),n_missing_Y=c.data.outcome.isna().sum()))
    write(pd.DataFrame(plans),output,'f_hypothesis_analysis_plan')
    settings=dict(seed=seed,partition='train',validation_outcomes_used=False,test_outcomes_used=False,minimum_cell=2,minimum_group=30,minimum_games=20,ci='game-cluster sandwich linearization, normal 95%, fixed pooled-support target',primary_adjustment=MIN_STATE,additional_adjustment=EXTRA_STATE,thresholds=thresholds,software=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__))
    (output/'f_analysis_settings.json').write_text(json.dumps(settings,ensure_ascii=False,indent=2))
    unadjusted=[];adjusted=[];diagnostics=[];support=[]
    for n,c in sorted(cases.items()):
        frame=c.data.dropna(subset=['exposure','outcome']).copy()
        if frame.origin_id.duplicated().any():raise ValueError(f'Duplicate analysis unit for {n}')
        covariates=[v for v in EXTRA_STATE+['home','pitcher_pitch_count_before','n_thruorder_pitcher_before'] if v in frame]
        if c.paired:
            result,retained=paired_compare(c)
            raw=result.copy();raw['method']='paired_unadjusted';unadjusted.append(dict(hypothesis_id=n,**raw));adjusted.append(dict(hypothesis_id=n,**result))
            for row in balance(frame,retained,covariates):diagnostics.append(dict(hypothesis_id=n,method='paired_event_fixed',**row))
        else:
            raw,_,_=compare(frame,[],minimum_cell=2);unadjusted.append(dict(hypothesis_id=n,**raw))
            for label,columns in [('standardized',MIN_STATE+(['total_score'] if n==16 else [])),('extended_standardized',EXTRA_STATE+(['total_score'] if n==16 else []))]:
                columns=[v for v in columns if v in frame]
                result,retained,counts=compare(frame,columns,label)
                adjusted.append(dict(hypothesis_id=n,**result))
                for row in balance(frame,retained,covariates):diagnostics.append(dict(hypothesis_id=n,method=label,**row))
                if len(counts):counts['hypothesis_id']=n;counts['method']=label;support.append(counts)
            if n in [21,24,27,29]:
                player='batter_start' if n==27 else 'pitcher_start'
                result,retained,counts=compare(frame,MIN_STATE+[player],'within_player')
                adjusted.append(dict(hypothesis_id=n,**result))
        print('Hypothesis',n,'A/B',int(frame.exposure.eq(1).sum()),int(frame.exposure.eq(0).sum()),flush=True)
    u=pd.DataFrame(unadjusted);ad=pd.DataFrame(adjusted)
    primary=ad[ad.method.isin(['standardized','paired_event_fixed'])].copy()
    assert primary.hypothesis_id.nunique()==36
    primary['q_value']=bh_adjust(primary.p_value.where(primary.status.eq('estimated')))
    primary['classification']=np.select([primary.status.eq('insufficient_overlap'),primary.status.eq('insufficient_data'),primary.q_value.lt(.05)&primary.ci_low.gt(0),primary.q_value.lt(.05)&primary.ci_high.lt(0)],['insufficient_overlap','insufficient_data','positive_association','negative_association'],'inconclusive')
    write(u,output,'f_hypothesis_unadjusted_results');write(ad,output,'f_hypothesis_adjusted_results');write(primary,output,'f_hypothesis_uncertainty')
    write(pd.DataFrame(diagnostics),output,'f_hypothesis_balance_diagnostics')
    write(pd.concat(support,ignore_index=True) if support else pd.DataFrame(),output,'f_common_support_strata')
    readiness=primary[['hypothesis_id','status','classification','n_A','n_B','n_games','excluded_support']].merge(pd.DataFrame(plans)[['hypothesis_id','description','notes']],on='hypothesis_id',validate='one_to_one')
    write(readiness,output,'f_hypothesis_readiness_updated')
    supplementary_results(cases,output)
    additional_requested_comparisons(cases,events,output)
    descriptive(ds,p,half,events,output)
    candidates,horizon=features_and_horizons(p,output)
    checks+=audit_analysis(ds,p,cases,u,ad,primary,protected,before)
    checks.append(dict(check='matching_balance_recorded',actual=len(diagnostics)>0,expected=True,passed=len(diagnostics)>0))
    write(pd.DataFrame(checks),output,'f_validation_summary')
    remaining=ds.read(ds.e2/'remaining_supplement_required.csv')
    write(remaining,output,'f_supplement_remaining')
    write(pd.DataFrame(ds.manifest),output,'f_dataset_manifest')
    write(ds.split[ds.split.dataset_split.eq('train')][['game_pk','game_date','dataset_split']],output,'f_analysis_games')
    handoff=[]
    for y in ['Y_h1_reached','Y_next_3pa_score_flag','Y_next_5pa_runs_interval','Y_current_half_inning_remaining_runs','Y_next_offensive_inning_score_flag']:
        q=p[p.core];handoff.append(dict(outcome=y,unit='PA first-observation start',train_available=q[y].notna().sum(),missing=q[y].isna().sum(),S=';'.join(MIN_STATE+['batting_we_before','re_before','li_before','pitcher_pitch_count_before','stand','p_throws']),H='candidate list plus preregistered H1-H7; preserve sparse and correlated variables for interaction checks',evaluation='game-level chronological validation; appropriate binary/count proper scoring and calibration',restriction='current outcome and outcome-availability flags excluded from predictors; do not use test outcomes; PA h1 includes the upcoming current PA'))
    write(pd.DataFrame(handoff),output,'f_model_handoff')
    from plots import generate_figures
    generate_figures(output,p,cases,u,ad,primary,horizon)
    from reports import generate_reports
    generate_reports(output,p,cases,pd.DataFrame(plans),u,ad,primary,candidates,horizon,checks,settings,started)
    from validation import validate_saved
    validate_saved(output)
    if not all(x['passed'] for x in checks):raise ValueError('Phase F audit failed')
    print('PHASE F COMPLETE',primary.classification.value_counts().to_dict(),flush=True)


def descriptive(ds,p,half,events,output):
    baseline=[]
    def metric(pop,name,value,denominator=None,definition=''):
        baseline.append(dict(population=pop,indicator=name,value=value,denominator=denominator,definition=definition))
    for name,q in [('train_all',p),('train_core',p[p.core])]:
        metric(name,'PA',len(q));metric(name,'games',q.game_pk.nunique());metric(name,'completed',q.is_completed.sum())
        for col in ['inning','side','margin','base','outs','batting_team']:
            for val,count in q[col].value_counts(dropna=False).items():metric(name,col+'='+str(val),count,len(q))
        complete=q[q.is_completed.eq(1)]
        hits=complete.Y_current_pa_hit.sum();ab=complete.Y_current_pa_at_bat.sum();walks=complete.Y_current_pa_obp_walk.sum();hbp=complete.Y_current_pa_hbp.sum();sf=complete.Y_current_pa_sacrifice_fly.sum()
        for label,num,den,definition in [('AVG',hits,ab,'H/AB'),('official_OBP',(hits+walks+hbp),(ab+walks+hbp+sf),'(H+BB including IBB+HBP)/(AB+BB+HBP+SF)'),('SLG',(complete.Y_current_pa_single+2*complete.Y_current_pa_double+3*complete.Y_current_pa_triple+4*complete.Y_current_pa_home_run).sum(),ab,'total bases/AB'),('research_reach_rate',complete.Y_current_pa_reached.sum(),len(complete),'H+nonintentional BB+HBP / completed PA')]:metric(name,label,num/den if den else np.nan,den,definition)
        for c in ['home_run','walk','strikeout','error_reach','double_play']:
            metric(name,c+'_rate',complete['Y_current_pa_'+c].mean(),complete['Y_current_pa_'+c].count(),'completed PA mean')
        metric(name,'scoring_PA_rate',complete.Y_current_pa_runs_attached.gt(0).mean(),len(complete),'PA attached runs > 0; excludes between-PA scoring')
        for col in ['Y_swings','Y_chases','Y_whiffs','Y_in_zone']:
            denom={'Y_swings':'Y_actual_pitches','Y_chases':'Y_out_zone','Y_whiffs':'Y_swings','Y_in_zone':'Y_actual_pitches'}[col]
            metric(name,col+'_pitch_rate',q[col].sum()/q[denom].sum(),q[denom].sum(),'sum numerator / sum physical pitch denominator')
    for team,q in p[['game_pk','home_team','away_team']].drop_duplicates('game_pk').melt(id_vars='game_pk',value_name='team').groupby('team'):metric('train_games','team_games_'+team,q.game_pk.nunique())
    for val,count in half.Y_half_inning_runs.value_counts().items():metric('train_halves','runs='+str(val),count,len(half))
    for reason,count in p.core_exclusion_reasons.dropna().str.split('|').explode().value_counts().items():metric('train_all','exclude_'+reason,count,len(p))
    write(pd.DataFrame(baseline),output,'f_baseline_summary')
    H=[c for c in p if any(key in c for key in ['last_1pa','last_3pa','last_5pa','consecutive','prev_offensive','prev_defensive','pa_since','we_change','pinch_hitter','pitcher_change']) and not c.startswith('Y_') and not c.startswith('target_') and not c.startswith('prior_pa')]
    ycols=['Y_h1_reached','Y_next_3pa_score_flag','Y_next_5pa_runs_interval','Y_current_half_inning_remaining_runs','Y_next_offensive_inning_runs','Y_win','Y_swing_pct','Y_chase_pct','Y_zone_pct']
    hrows=describe(p[p.core],H,'H','train_core');yrows=describe(p[p.core],ycols,'Y','train_core')
    write(pd.DataFrame(hrows),output,'f_history_distribution');write(pd.DataFrame(yrows),output,'f_outcome_distribution')
    metrics=['batting_we_before','wpa_batting','re_before','re24','li_before']
    mrows=describe(p[p.core],metrics,'metric','train_core')
    for col in ['inning','margin','base','outs']:
        for val,q in p[p.core].groupby(col):mrows+=describe(q,metrics,'metric',col+'='+str(val))
    write(pd.DataFrame(mrows),output,'f_metric_distributions')
    write(pd.DataFrame([*hrows,*yrows,*mrows]),output,'f_missingness_summary')


def features_and_horizons(p,output):
    available_H=p.attrs.get('history_columns',[])
    excluded=lambda c:c.startswith(('prior_pa_','history_window_complete')) or c.endswith(('_id','_ids')) or c in ['response_half','last_pa_half_inning_index','last_pa_pitcher_end','previous_pitcher_id','new_pitcher_id']
    source_features=[c for c in available_H if c in p and not excluded(c)]
    q=p[p.core].copy()
    categorical=[];indicators={}
    for c in list(source_features):
        if not pd.api.types.is_numeric_dtype(q[c]) and q[c].nunique()<=30:
            for value,count in q[c].value_counts(dropna=False).items():categorical.append(dict(feature=c,value=value,n=count,missing=pd.isna(value)))
            for value,count in q[c].value_counts().items():
                if count>=50:
                    indicator=c+'=='+str(value);indicators[indicator]=q[c].eq(value).astype(float).where(q[c].notna());source_features.append(indicator)
    q=pd.concat([q,pd.DataFrame(indicators,index=q.index)],axis=1)
    write(pd.DataFrame(categorical),output,'f_history_categorical_distribution')
    features=[c for c in source_features if pd.api.types.is_numeric_dtype(q[c]) and q[c].notna().sum()>=100 and q[c].nunique()>1]
    features=list(dict.fromkeys(features))
    feature_cache=output/'cache';key=hashlib.sha256((Path(__file__).read_text()+','.join(features)+(feature_cache/'pa_fingerprint.txt').read_text()).encode()).hexdigest()
    keyfile=feature_cache/'history_corr.key'
    if keyfile.exists() and keyfile.read_text()==key and (feature_cache/'history_corr.pkl').exists() and (feature_cache/'history_pair_counts.npy').exists():
        corr=pd.read_pickle(feature_cache/'history_corr.pkl');pair_counts=np.load(feature_cache/'history_pair_counts.npy')
    else:
        corr=q[features].corr(min_periods=100)
        valid_matrix=q[features].notna().to_numpy(dtype=np.float32)
        pair_counts=np.rint(valid_matrix.T@valid_matrix).astype(int)
        corr.to_pickle(feature_cache/'history_corr.pkl');np.save(feature_cache/'history_pair_counts.npy',pair_counts);keyfile.write_text(key)
    pair_rows=[]
    for i,a in enumerate(features):
        for j,b in enumerate(features[i+1:],i+1):
            r=corr.at[a,b]
            if np.isfinite(r):pair_rows.append(dict(feature_A=a,feature_B=b,correlation=r,absolute_correlation=abs(r),n_pair=int(pair_counts[i,j])))
    write(pd.DataFrame(pair_rows),output,'f_history_feature_correlations')
    state_codes=pd.Series(pd.factorize(pd.MultiIndex.from_frame(q[MIN_STATE]))[0],index=q.index)
    candidates=[]
    for c in features:
        x=q[c]
        known=x.notna()&q.Y_h1_reached.notna()
        groups=state_codes[known];observed_y=q.loc[known,'Y_h1_reached']
        centered=x[known]-x[known].groupby(groups).transform('mean')
        residual_y=observed_y-observed_y.groupby(groups).transform('mean')
        r=x[known].corr(q.loc[known,'Y_h1_reached']) if x[known].nunique()>1 and q.loc[known,'Y_h1_reached'].nunique()>1 else np.nan
        adjusted=centered.corr(residual_y) if centered.dropna().std()>0 else np.nan
        redundant=corr[c].drop(c).abs();maxr=redundant.max();partner=redundant.idxmax() if len(redundant) else ''
        candidates.append(dict(feature=c,n=known.sum(),missing_rate=x.isna().mean(),simple_correlation=r,within_S_correlation=adjusted,max_abs_other_H_correlation=maxr,closest_feature=partner,source='E2 rebuilt H and fixed E metrics',family=history_family(c),candidate_origin='preregistered family plus exploratory screening',assessment='overlapping_information' if maxr>.95 else 'sparse' if known.sum()<1000 else 'carry_to_G_H',notes='Descriptive association only; no removal based solely on correlation; no out-of-sample value tested'))
    candidates=pd.DataFrame(candidates);write(candidates,output,'f_candidate_history_features')
    horizon=[]
    masks={'home_run':p.last_pa_event.eq('home_run')&p.same_half_previous,'consecutive_reach':p.team_consecutive_reached.ge(2),'consecutive_K':p.pitcher_consecutive_strikeouts.ge(2),'error':p.same_pitcher_previous_error,'caught_stealing':p.caught_stealing_recently.eq(1),'scoring':p.runs_last_1pa.gt(0),'pitcher_change':p.pitcher_change_flag.eq(1)}
    for name,mask in masks.items():
        applicable={'home_run':p.prior_pa_1.notna(),'error':p.same_pitcher_previous_available,'scoring':p.history_window_complete_1pa.eq(1)}.get(name,pd.Series(True,index=p.index))
        for cohort in ['available_at_h','common_five_PA']:
            needed=MIN_STATE+['game_pk','future_window_complete_5pa']+[f'Y_h{h}_{c}' for h in range(1,6) for c in ['reached','hit','strikeout','runs_attached']]
            f=p.loc[p.core&applicable,needed].copy();f['exposure']=mask.reindex(f.index).astype(int)
            if cohort=='common_five_PA':f=f[f.future_window_complete_5pa.eq(1)]
            for h in range(1,6):
                for suffix,unit in [('reached','probability'),('hit','probability'),('strikeout','probability'),('runs_attached','runs')]:
                    f['outcome']=f[f'Y_h{h}_{suffix}']
                    result,_,_=compare(f,MIN_STATE,'standardized')
                    horizon.append(dict(history=name,horizon=h,outcome=suffix,unit=unit,cohort=cohort,n_anchor=len(f),missing_Y=f.outcome.isna().sum(),**result))
    horizon=pd.DataFrame(horizon);write(horizon,output,'f_horizon_exploration')
    trends=[]
    for name in ['team_consecutive_reached','pitcher_consecutive_strikeouts','prev_defensive_inning_strikeouts','prev_defensive_inning_pitches','actual_pitches_in_half_inning_before']:
        f=p[p.core].copy();f['level']=f[name].clip(upper=4) if 'consecutive' in name else f[name]
        for level,group in f.groupby('level'):
            values=group.Y_h1_reached.dropna();games=group.loc[values.index,'game_pk'];mean=values.mean()
            stats=cluster_interval((values-mean).to_numpy()/len(values),games,mean) if len(values) else {}
            trends.append(dict(history=name,level=level,n=len(values),outcome='Y_h1_reached',**stats))
    write(pd.DataFrame(trends),output,'f_continuous_and_binned_history')
    return candidates,horizon


def audit_analysis(ds,p,cases,u,ad,primary,protected,before):
    rows=[]
    def check(name,value):rows.append(dict(check=name,actual=bool(value),expected=True,passed=bool(value)))
    check('train_outcomes_only',ds.loaded_outcome_games<=ds.train)
    check('test_outcomes_not_in_analysis',not ds.loaded_outcome_games&set(ds.split.loc[ds.split.dataset_split.eq('test'),'game_pk']))
    check('all_36_results',set(primary.hypothesis_id)==set(range(1,37)))
    check('PA_keys_unique',not p.duplicated(K).any())
    check('role_applied',p.loc[p.core,'position_player_pitching_any_in_pa'].eq(0).all())
    check('E2_RE24_identity',np.allclose((p.re24-p.re_after+p.re_before).dropna(),(p.bat_score_after-p.bat_score_before).reindex((p.re24-p.re_after+p.re_before).dropna().index),equal_nan=True,atol=1e-8))
    # PA-attached score intervals can include baserunning during the PA; verify exact formula separately.
    for h in [3,5]:check('unfinished_future_'+str(h)+'_not_zero',p.loc[p[f'future_window_complete_{h}pa'].eq(0),f'Y_next_{h}pa_runs_interval'].isna().all())
    for n,case in cases.items():
        check('unit_unique_'+str(n),not case.data.origin_id.duplicated().any())
        check('training_games_'+str(n),set(case.data.game_pk)<=ds.train)
    check('counts_consistent',(ad.n_A.le(ad.n_A_before)&ad.n_B.le(ad.n_B_before)).all())
    check('effect_CI_order',((primary.ci_low<=primary.effect)&(primary.effect<=primary.ci_high)|primary.effect.isna()).all())
    check('comparison_basis_no_Y',all(not c.startswith(('Y_','target_')) for c in MIN_STATE+EXTRA_STATE))
    check('history_prior_PA_strict',all((p[c].isna()|p[c].lt(p.at_bat_number)).all() for c in ['prior_pa_1','prior_pa_2','prior_pa_3','prior_pa_4','prior_pa_5']))
    for path in protected:
        with path.open('rb') as reader:after=hashlib.file_digest(reader,'sha256').hexdigest()
        check('source_preserved_'+path.name,after==before[str(path)])
    return rows


def supplementary_results(cases,output):
    records=[]
    for n,case in sorted(cases.items()):
        for outcome in AUX.get(n,[]):
            if outcome not in case.data:continue
            frame=case.data.copy();frame['outcome']=pd.to_numeric(frame[outcome],errors='coerce')
            if case.paired:
                from dataclasses import replace
                temporary=replace(case,data=frame,outcome=outcome)
                result,_=paired_compare(temporary)
            else:result,_,_=compare(frame,MIN_STATE+(['total_score'] if n==16 else []),'standardized')
            records.append(dict(hypothesis_id=n,outcome=outcome,analysis_role='prespecified requested secondary outcome; exploratory CI, no primary FDR classification',**result))
    write(pd.DataFrame(records),output,'f_hypothesis_secondary_results')


def history_family(column):
    if column.startswith(('pa_since','pitches_since','half_innings_since')):return 'H7'
    if column.startswith(('prev_offensive','prev_defensive','escaped_')):return 'H1'
    if any(s in column for s in ['runner_','reach_method','last_reach','advance_']):return 'H2'
    if any(s in column for s in ['wpa','re24','we_','li_','score','lead','deficit','comeback','times_']):return 'H3'
    if any(s in column for s in ['swing','chase','zone','whiff','plate_','speed','physical']):return 'H5'
    if any(s in column for s in ['pitcher_change','pinch','bunt']):return 'H6'
    return 'H4'


def additional_requested_comparisons(cases,events,output):
    rows=[];continuous=[]
    for n,levels in [(3,[1,2,3]),(20,[1,2,3,4])]:
        case=cases[n]
        for level in levels:
            f=case.data.copy();value=f.history_value.clip(upper=max(levels))
            f['exposure']=np.select([value.eq(level),value.eq(0)],[1.,0.],default=np.nan)
            for method,cols in [('unadjusted',[]),('standardized',MIN_STATE)]:
                result,_,_=compare(f,cols,method)
                rows.append(dict(hypothesis_id=n,contrast=f'{level}'+('+' if level==max(levels) else '')+' vs 0',**result))
    for level in ['go_ahead','reverse']:
        f=cases[6].data.copy()
        f['exposure']=np.select([f.comparison_level.eq(level),f.comparison_level.eq('ordinary_extra')],[1.,0.],default=np.nan)
        for method,cols in [('unadjusted',[]),('standardized',MIN_STATE)]:
            result,_,_=compare(f,cols,method);rows.append(dict(hypothesis_id=6,contrast=level+' vs ordinary_extra',**result))
    for n in [3,4,10,20]:
        f=cases[n].data.dropna(subset=['history_value','outcome']).copy()
        x=f.history_value;y=f.outcome
        centered_x=x-f.groupby(MIN_STATE,dropna=False).history_value.transform('mean')
        centered_y=y-f.groupby(MIN_STATE,dropna=False).outcome.transform('mean')
        continuous.append(dict(hypothesis_id=n,unit=cases[n].unit,n=len(f),raw_correlation=x.corr(y),within_S_correlation=centered_x.corr(centered_y),within_S_linear_slope=float((centered_x*centered_y).sum()/(centered_x**2).sum()) if (centered_x**2).sum()>0 else np.nan,interpretation='descriptive slope per one history unit, not a fitted prediction model'))
    write(pd.DataFrame(rows),output,'f_requested_multilevel_results');write(pd.DataFrame(continuous),output,'f_continuous_history_associations')
    cs=events[events.official_type.str.contains('caught_stealing',na=False)&events.confirmed_flag.eq(True)].drop_duplicates('canonical_id').copy()
    cs['attack_continued']=cs.outs_after.lt(3)
    groups=[]
    for key,f in cs.groupby('attack_continued'):
        groups.append(dict(attack_continued=key,n_events=len(f),games=f.game_pk.nunique(),Y_first_new_pa_reached=f.Y_first_new_pa_reached.mean(),available_Y=f.Y_first_new_pa_reached.count(),mean_remaining_half_runs=f.Y_remaining_half_runs.mean(),population='verified training events, includes non-core inning-ending events; descriptive timing audit'))
    write(pd.DataFrame(groups),output,'f_caught_stealing_timing')
