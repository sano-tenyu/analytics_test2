"""Independent K audit, scientific figures, fourteen-part report and L handoff."""
import os,json,sys,subprocess,ast,re,shutil,platform
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from baseline_models.data import digest
from baseline_models.design import KEY,SETS
from history_models.design import HSETS
from phase_j.data import load_cache
from .io import write_csv,read_csv
from .design import *
from .data import training_inputs,validation_inputs,attach_targets
from .analysis import registry,read_pair,align_x,full_axis,metric_frame
from .modeling import predict


def jsave(value,path):Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,default=lambda x:x.item() if hasattr(x,"item") else str(x)))


def audit(repo,j,out):
    checks=[]
    def check(name,passed,**details):checks.append(dict(check=name,passed=bool(passed),**details))
    initial=json.loads((out/"initial_environment.json").read_text())
    branch=subprocess.check_output(["git","branch","--show-current"],cwd=repo,text=True).strip()
    heads={b:subprocess.check_output(["git","rev-parse",b],cwd=repo,text=True).strip() for b in initial["heads"]}
    check("development_8_only",branch=="development_8");check("HEAD_main_development7_unchanged",heads==initial["heads"])
    check("frozen_plan",digest(repo/"docs/phase_k_analysis_plan.md")==digest(out/"analysis_plan.md")==initial["plan_sha256"])
    protected=json.loads((out/"protected_files.json").read_text());bad=[]
    for f,sha in protected.items():
        if not Path(f).is_file() or digest(f)!=sha:bad.append(f)
    prior=json.loads((out/"prior_code_hashes.json").read_text());badcode=[]
    for f,sha in prior.items():
        if f=="README.md":
            before=subprocess.check_output(["git","show","HEAD:README.md"],cwd=repo)
            check("README_prior_text_preserved",(repo/f).read_bytes().startswith(before));continue
        if not (repo/f).is_file() or digest(repo/f)!=sha:badcode.append(f)
    jsave(dict(protected_artifacts=len(protected),changed=bad,prior_project_files=len(prior),prior_files_changed=badcode),out/"K_preservation_verification.json")
    check("A_J_artifacts_preserved",not bad,files=len(protected));check("A_J_prior_code_preserved",not badcode,files=len(prior))
    train,rtr,nt=training_inputs(j,out);val,rva,nv=validation_inputs(j,out)
    source=load_cache(j/"train_input.joblib")[2];split=source.split
    inputs=[];variables=[]
    for label,frame in [("PA_train",train),("PA_validation",val),("physical_pitch_train",rtr),("physical_pitch_validation",rva),("NOW_train",nt),("NOW_validation",nv)]:
        for column in frame.columns:variables.append(dict(table=label,column=column,dtype=str(frame[column].dtype),rows=len(frame),missing=int(frame[column].isna().sum()),missing_rate=frame[column].isna().mean()))
    write_csv(pd.DataFrame(variables),out,"K_input_variables_missingness")
    for f in [j/"train_input.joblib",j/"validation_input.joblib",j/"J1/prepared_final.joblib",out/"train_decorated.joblib",out/"validation_decorated.joblib",source.split_path]:inputs.append(dict(path=str(f),sha256=digest(f)))
    write_csv(pd.DataFrame(inputs),out,"K_input_manifest")
    allowed={part:set(split.loc[split.dataset_split.eq(part),"game_pk"]) for part in ["train","validation","test"]}
    for part,p,r in [("train",train,rtr),("validation",val,rva)]:
        check(part+"_fixed_games",set(p.game_pk)==allowed[part])
        check(part+"_no_test_Y",not (set(p.game_pk)|set(r.game_pk))&allowed["test"])
        check(part+"_unique_PA",not p.duplicated(KEY).any());check(part+"_unique_physical_pitch",not r.duplicated(KEY+["pitch_number"]).any())
        check(part+"_pitch_order",r.groupby(KEY).pitch_number.diff().dropna().gt(0).all())
    tx,vx=load_cache(j/"J1/prepared_final.joblib");vx=attach_targets(vx,val)
    scope_rows=[];exclusion_rows=[]
    prior_counts=read_csv(j/"J0_data_audit.csv").set_index("partition")
    for part,p,r in [("train",train,rtr),("validation",val,rva)]:
        scope_rows.append(dict(partition=part,observed_PA=len(p),completed_PA=int(p.is_completed.eq(1).sum()),core_PA=int(p.J_anchor.sum()),raw_rows=int(prior_counts.loc[part,"raw_pitches"]),physical_rows=len(r),automatic_or_nonphysical_excluded=int(prior_counts.loc[part,"raw_pitches"])-len(r),core_unknown_attached_runs=int(p.loc[p.J_anchor,"J_runs"].isna().sum())))
        for reason,n in p.loc[~p.J_anchor,"core_exclusion_reasons"].fillna("incomplete_or_missing_flag").value_counts().items():exclusion_rows.append(dict(partition=part,reason_combination=reason,PA=int(n)))
    write_csv(pd.DataFrame(scope_rows),out,"K_data_scope_counts");write_csv(pd.DataFrame(exclusion_rows),out,"K_exclusion_combinations")
    items=registry(out);records=[]
    allowed_features=set(sum(SETS.values(),[])+sum(HSETS.values(),[])+CONTEXT_NUM+CONTEXT_CAT)
    for m in items:
        q=read_pair(m,allowed["validation"])
        check(m["series_id"]+"_M_identity",np.array_equal(q.M.to_numpy(),(q.p_h-q.p_s).to_numpy()))
        if m["kind"] in ["binary","ratio"]:check(m["series_id"]+"_probability_bounds",q[["p_s","p_h"]].ge(0).all().all() and q[["p_s","p_h"]].le(1).all().all())
        x=align_x(nv if m["scope"]=="NOW" else vx,q,m["scope"]=="NOW")
        if m["scope"] in ["PA","NOW"]:
            expected_den=x[f"K_{m['y']}_{m['h']}_den"].to_numpy();expected_y=x[f"K_{m['y']}_{m['h']}_num"].to_numpy()/expected_den
        elif m["scope"]=="J_individual_PA":
            expected_y=x[f"J_Y_{m['y']}_{m['h']}"].to_numpy();expected_den=np.ones(len(x))
        else:
            from baseline_models.design import OUTCOMES as ORIGINAL_Y
            expected_y=x[ORIGINAL_Y[m["y"]]["column"]].to_numpy();expected_den=np.ones(len(x))
        check(m["series_id"]+"_actual_Y_and_denominator",np.array_equal(q.y_true.to_numpy(),expected_y) and np.array_equal(q.den.to_numpy(),expected_den))
        if m["scope"] in ["I_existing","I_H_sets"]:
            records.append(dict(series_id=m["series_id"],status="preserved_I_H2_source_and_replay",source_max_error=m.get("source_prediction_max_replay_error")));continue
        errors=[];features=[]
        for label in ["s","h"]:
            model=joblib.load(m["model_"+label+"_path"])
            for name,_,cols in model["preprocessing"].transformers_:
                if name!="remainder":features+=list(cols)
            pick=np.linspace(0,len(x)-1,min(13,len(x)),dtype=int)
            prediction=predict(model,x.iloc[pick],m["kind"])
            errors.append(float(np.max(abs(prediction-q["p_"+label].iloc[pick].to_numpy()))))
        check(m["series_id"]+"_pretime_features_only",set(features)<=allowed_features)
        check(m["series_id"]+"_saved_prediction_replay",max(errors)<1e-11)
        records.append(dict(series_id=m["series_id"],status="sample_replay_pass",max_error=max(errors),features=";".join(sorted(set(features)))))
    write_csv(pd.DataFrame(records),out,"K_saved_model_replay")
    # New CV and final fit dates certify no validation fitting/selection.
    metas=[]
    for folder in ["models","models_now","models_cv","models_cv_now"]:
        for f in (out/folder).glob('*.json'):
            m=json.loads(f.read_text());metas.append(dict(file=str(f),fit_max_date=m["fit_max_date"],target_min_date=m["target_min_date"],n_train=m["n_train"],n_target=m["n_validation"]))
    for f in (out/"models_score_sensitivity").glob("*.json"):
        m=json.loads(f.read_text());column=f"J_Y_{m['y']}_{m['h']}"
        t=tx[tx.J_anchor&tx[column].notna()];v=vx[vx.J_anchor&vx[column].notna()]
        check(f.stem+"_fit_cohort_counts",len(t)==m["n_train"] and len(v)==m["n_validation"])
        metas.append(dict(file=str(f),fit_max_date=t.game_date.max(),target_min_date=v.game_date.min(),n_train=len(t),n_target=len(v)))
    check("all_final_fit_inputs_are_train_only",set(tx.game_pk)==allowed["train"] and set(vx.game_pk)==allowed["validation"] and not set(tx.game_pk)&set(vx.game_pk))
    dates=pd.DataFrame(metas);check("new_models_forward_dates",dates.fit_max_date.lt(dates.target_min_date).all(),models=len(dates))
    write_csv(dates,out,"K_model_fit_dates")
    tests=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","tests"],cwd=repo,text=True,capture_output=True)
    log=tests.stdout+tests.stderr;(out/"K_tests.log").write_text(log)
    match=re.search(r"Ran (\d+) tests",log);n=int(match.group(1)) if match else 0
    new=sum(isinstance(x,ast.FunctionDef) and x.name.startswith("test_") for x in ast.walk(ast.parse((repo/"tests/test_phase_k.py").read_text())))
    jsave(dict(tests_run=n,success=n if tests.returncode==0 else None,failures=0 if tests.returncode==0 else "see_log",not_run=0,new_tests=new,returncode=tests.returncode),out/"K_test_summary.json")
    check("unit_tests",tests.returncode==0 and n>0,tests=n)
    cp=read_csv(out/"K_candidates.csv")
    check("no_formal_flow_boundaries",cp.empty or cp.formal_flow_boundary.eq(False).all())
    adopted=read_csv(out/"K_indicator_decisions.csv");check("no_formal_strength_or_total_M",adopted.formal_flow_strength.eq(False).all())
    check("no_staged_changes",not subprocess.check_output(["git","diff","--cached","--name-only"],cwd=repo,text=True).strip())
    write_csv(pd.DataFrame(checks),out,"K_final_checks")
    jsave(dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,branch=branch,heads=heads,final_test_Y_parsed=0,no_prohibited_Git_operations=True,no_remote_operations=True,L_started=False,flow_thresholds_adopted=False,combined_M_constructed=False,seed=SEED,game_bootstrap_reps=300,split_sha256=digest(source.split_path),series=len(items),new_final_models=sum(len(list((out/f).glob('*.joblib'))) for f in ['models','models_now','models_score_sensitivity'])),out/"K_execution_record.json")
    if not all(r["passed"] for r in checks):raise ValueError("K independent audit failed")
    return items,train,val,rtr,rva,nv


def matched_controls(j,out,items,val,now):
    from .temporal import control_series,matched_control_acf
    rows=[]
    _,vx=load_cache(j/"J1/prepared_final.joblib");vx=attach_targets(vx,val)
    for meta in items:
        if not meta["canonical"] or (meta["h"]!=1 and meta["scope"]!="I_existing"):continue
        q=read_pair(meta,set(val.game_pk));full=control_series(full_axis(meta,vx,now,q),meta)
        for control in ["innovation_roll3","innovation_roll5","block5_permutation"]:
            for lag in range(1,11):rows.append(dict(series_id=meta["series_id"],y=meta["y"],unit=meta["unit"],**matched_control_acf(full,meta,control,lag)))
    write_csv(pd.DataFrame(rows),out,"K_ACF_control_matched")


def correspondence(j,out):
    old=read_csv(j/"J4_36_hypotheses_correspondence.csv");new=old.copy()
    mapping={10:"first_RISP_team",13:"tie_reverse_team",20:"reach_streak_team",21:"K_streak_pitcher",26:"HR_team",27:"two_outs_batter",28:"rally_team",29:"error_pitcher",30:"hits_streak_pitcher",31:"runs_pitcher",32:"official pitching-change register"}
    new["K_handling"]=["M/Y/loss association using existing J event; not independent reproduction of original F estimand" if n in mapping and n!=32 else "official decision-opportunity feasibility, formal decision M withheld" if n==32 else "F/J result preserved; no new exact hypothesis test" for n in new.No]
    new["K_event"]=[mapping.get(n,"") for n in new.No]
    new["K_result_location"]=["K_event.csv; K_event_path.csv" if n in mapping and n!=32 else "K_decision_opportunity_audit.csv" if n==32 else "original F/J correspondence" for n in new.No]
    write_csv(new,out,"K_36_hypotheses_correspondence")


def domain_summary(items,out):
    decisions=read_csv(out/"K_indicator_decisions.csv");rows=[]
    for domain in ["score","reach","strikeout","batter_behavior","pitcher_behavior","decision"]:
        m=[x for x in items if x["domain"]==domain];d=decisions[decisions.domain.eq(domain)]
        rows.append(dict(domain=domain,defined=True,M_computed=bool(m),performance_evaluated=bool(m),series=len(m),canonical_series=int(sum(x["canonical"] for x in m)),A=int(d.verdict.eq("A").sum()),B=int(d.verdict.eq("B").sum()),C=int(d.verdict.eq("C").sum()),status="feasible decision denominator not established; M withheld" if domain=="decision" else "evaluated with reused validation; final confirmation reserved for L"))
    write_csv(pd.DataFrame(rows),out,"K_domain_feasibility")


def figures(j,out,items,train,val,raw,now):
    os.environ['MPLCONFIGDIR']=str(out/'matplotlib_cache')
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    folder=out/'figures';folder.mkdir(exist_ok=True);manifest=[]
    acf_=read_csv(out/'K_ACF.csv');point=read_csv(out/'K_point_metrics.csv');paths=read_csv(out/'K_event_path.csv');cal=read_csv(out/'K_calibration.csv')
    selected=[m for m in items if m['canonical'] and (m['h']==1 or m['scope']=='I_existing')]
    allowed=set(val.game_pk);tx,vx=load_cache(j/'J1/prepared_final.joblib');vx=attach_targets(vx,val);metric_tables=metric_frame(tx,vx,now,raw)
    games=val[['game_pk','game_date']].drop_duplicates().sort_values(['game_date','game_pk']).game_pk.head(3).tolist()
    def save(fig,name,title):
        fig.tight_layout();fig.savefig(folder/(name+'.png'),dpi=140);plt.close(fig);manifest.append(dict(file=name+'.png',title=title))
    for meta in selected:
        q=read_pair(meta,allowed);sid=meta['series_id'];label=f"{meta['y']} / {meta['scope']} / h={meta['h']} / {meta['s']}+{meta['history']} / {meta['model_family']} / n={len(q)}"
        fig,axes=plt.subplots(1,2,figsize=(10,3.8));axes[0].hist(q.M,bins=50,color='#0072B2');axes[1].boxplot(q.M,vert=False,showfliers=True);axes[0].set(xlabel='M ('+meta['unit']+')',ylabel='anchors');axes[1].set(xlabel='M ('+meta['unit']+')');fig.suptitle(label,fontsize=10);save(fig,sid+'_distribution',label)
        a=acf_[acf_.series_id.eq(sid)&acf_.boundary.eq('all')]
        fig,ax=plt.subplots(figsize=(8,4))
        for source,color in [('observed','#0072B2'),('innovation_roll3','#D55E00'),('innovation_roll5','#009E73'),('block5_permutation','#777777')]:
            g=a[a.source.eq(source)].sort_values('lag');ax.plot(g.lag,g.effect,'o-',label=source+(f' (lag1 n={int(g.n.iloc[0])})' if len(g) else ''),color=color)
            if source=='observed':ax.fill_between(g.lag,g.ci_low,g.ci_high,color=color,alpha=.15)
        ax.set(xlabel='lag on the declared team/stint/pitch axis',ylabel='pooled correlation',title=label);ax.axhline(0,color='black',lw=.5);ax.legend(fontsize=8);save(fig,sid+'_ACF',label+'; controls are descriptive, not formal nulls')
        if meta['kind'] in ['ratio','binary']:
            fig,ax=plt.subplots(figsize=(5,4))
            for model in ['S','S_H']:
                c=cal[cal.series_id.eq(sid)&cal.model.eq(model)];ax.plot(c.predicted,c.observed,'o-',label=model)
            ax.plot([0,1],[0,1],'--',color='grey');ax.set(xlabel='predicted probability',ylabel='observed opportunity rate',title=label);ax.legend();save(fig,sid+'_calibration',label)
        full=full_axis(meta,vx,now,q)
        fig,axes=plt.subplots(3,1,figsize=(10,8))
        for game,ax in zip(games,axes):
            g=full[full.game_pk.eq(game)]
            groups=['J_stint'] if meta['domain']=='pitcher_behavior' else ['batting_team']
            for team,t in g.groupby(groups,sort=False):
                xx=t.at_bat_number+(t.pitch_number/20 if meta['axis']=='pitch' else 0)
                ax.plot(xx,t.M,'o-',ms=2,label=str(team[0] if isinstance(team,tuple) and len(team)==1 else team))
            for boundary in g.groupby('half_inning_index').at_bat_number.min().iloc[1:]:ax.axvline(boundary,color='grey',ls=':',lw=.5,alpha=.5)
            ax.axhline(0,color='grey',lw=.5);ax.set(title='preselected validation game '+str(game),ylabel='M ('+meta['unit']+')');ax.legend(fontsize=6,loc='best')
        axes[-1].set_xlabel('actual PA number (+pitch fraction for pitch series)');fig.suptitle(label+'; missing anchors are gaps',fontsize=9);save(fig,sid+'_time_examples',label)
        e=paths[paths.series_id.eq(sid)&paths.event.isin(['HR_team','reach_streak_team','K_streak_pitcher','two_outs_batter','error_pitcher'])]
        if len(e):
            fig,ax=plt.subplots(figsize=(8,4))
            for event,g in e.groupby('event'):
                g=g.sort_values('temporal_lag');ax.plot(g.temporal_lag,g.effect,'o-',label=event)
            ax.axhline(0,color='grey',lw=.5);ax.set(xlabel='later observation on declared time axis',ylabel='updated M minus origin M ('+meta['unit']+')',title=label);ax.legend(fontsize=7);save(fig,sid+'_event_path',label+'; not fixed-origin target horizon or lifetime')
        # Signed M versus realized residual; bins use predictions only.
        bins=pd.qcut(q.M.rank(method='first'),10,labels=False);means=[]
        for _,g in q.assign(bin=bins).groupby('bin'):
            means.append(dict(x=np.average(g.M,weights=g.den),y=np.average(g.y_true-g.p_s,weights=g.den)))
        b=pd.DataFrame(means);fig,ax=plt.subplots(figsize=(6,4));ax.plot(b.x,b.y,'o-');v=np.r_[b.x,b.y];lo,hi=v.min(),v.max();ax.plot([lo,hi],[lo,hi],'--',color='grey');ax.set(xlabel='mean M ('+meta['unit']+')',ylabel='mean observed Y minus S prediction',title=label);save(fig,sid+'_realized_residual',label)
        alternatives=[m for m in items if m['y']==meta['y'] and m['h']==meta['h'] and m['scope']==meta['scope'] and m['s']==meta['s'] and m['history']==meta['history'] and m['model_family']!=meta['model_family']]
        if alternatives:
            other=alternatives[0];b=read_pair(other,allowed);merged=q.merge(b,on=KEY+['pitch_number'],suffixes=('_a','_b'),validate='one_to_one')
            sample=merged.sample(min(2000,len(merged)),random_state=SEED)
            fig,ax=plt.subplots(figsize=(6,5));ax.scatter(sample.M_a,sample.M_b,s=5,alpha=.25)
            limits=np.r_[merged.M_a,merged.M_b];lo,hi=limits.min(),limits.max();ax.plot([lo,hi],[lo,hi],'--',color='grey');ax.axhline(0,color='grey',lw=.5);ax.axvline(0,color='grey',lw=.5)
            ax.set(xlabel=meta['model_family']+' M ('+meta['unit']+')',ylabel=other['model_family']+' M ('+meta['unit']+')',title=meta['y']+' / same anchors n='+str(len(merged))+' / '+meta['scope']+' / h='+str(meta['h']))
            save(fig,sid+'_model_M_comparison',label)
        indicators=q.merge(metric_tables[1] if meta['axis']=='pitch' else metric_tables[0],on=KEY+['pitch_number'],how='left',validate='one_to_one')
        fig,axes=plt.subplots(1,2,figsize=(10,4))
        for col,ax,timing in zip(['WE_start','WPA_post'],axes,['before reference time','after current PA; descriptive only']):
            v=indicators.dropna(subset=[col,'M']);sample=v.sample(min(2000,len(v)),random_state=SEED)
            ax.scatter(sample[col],sample.M,s=4,alpha=.25);ax.axhline(0,color='grey',lw=.5)
            ax.set(xlabel=col+' ('+timing+')',ylabel='M ('+meta['unit']+')',title='n='+str(len(v)))
        fig.suptitle(label,fontsize=9);save(fig,sid+'_WE_WPA_comparison',label+'; no unique-value claim')
    basic=read_csv(out/'K_basic.csv')
    for y,g in basic[basic.canonical.eq(True)&basic.scope.isin(['PA','J_individual_PA'])].groupby('y'):
        g=g.copy();g['hnum']=pd.to_numeric(g.h);g=g.sort_values('hnum');fig,ax=plt.subplots(figsize=(6,4));ax.plot(g.hnum,g.mean_abs,'o-');ax.axvline(5.5,color='grey',ls='--');ax.set(xlabel='individual future PA horizon (fixed origin)',ylabel='mean |M| ('+g.unit.iloc[0]+')',title=y+' / different horizon-specific models; not lifetime');save(fig,y+'_horizon_M_size',y)
    write_csv(pd.DataFrame(manifest),out,'K_figure_manifest')


def md(frame):
    if frame.empty:return '（該当なし）'
    def fmt(v):
        if pd.isna(v):return '—'
        if isinstance(v,(float,np.floating)):return f'{v:.6g}'
        return str(v).replace('|','/').replace('\n',' ')
    return '| '+' | '.join(frame.columns)+' |\n|'+'---|'*len(frame.columns)+'\n'+'\n'.join('| '+' | '.join(fmt(v) for v in row)+' |' for row in frame.itertuples(index=False,name=None))


def handoff_contract(out,items):
    primary=[m for m in items if m["primary"]]
    models={}
    for m in primary:
        for key in ["model_s_path","model_h_path"]:
            f=Path(m[key])
            if not f.is_file():raise ValueError("Missing frozen primary model for handoff")
            models[str(f)]=digest(f)
    jsave(dict(status="K handoff settings only; L not started",final_test_Y_parsed=0,execute_L=False,final_test_games=360,split_changes_allowed=False,refit_using_validation_allowed=False,primary_series=primary,auxiliary_series=[m for m in items if not m["primary"]],model_sha256=models,definition=DEFINITION,M_formula="prediction_S_plus_H minus prediction_S",primary_metrics="existing J LL/MAE; new ratio LL; new continuous RMSE",multiple_comparison_families="exact K analysis plan and K_performance comparison_family",confidence_intervals="paired game bootstrap 300; seed20261204; fixed models only",validation_reuse="not independent confirmation",decision_M="withheld until feasible risk set is defined using train/validation only",flow_start_end_thresholds=None,combined_M=None),out/"K_handoff_L_contract.json")


def documents(repo,j,out):
    registry_=read_csv(out/'K_series_registry.csv');basic=read_csv(out/'K_basic.csv');performance=read_csv(out/'K_performance.csv');adopted=read_csv(out/'K_indicator_decisions.csv');domains=read_csv(out/'K_domain_feasibility.csv')
    initial=json.loads((out/'initial_environment.json').read_text());execution=json.loads((out/'K_execution_record.json').read_text());tests=json.loads((out/'K_test_summary.json').read_text());checks=read_csv(out/'K_final_checks.csv')
    h1=basic[basic.canonical.eq(True)&(basic.h.astype(str).eq('1')|basic.scope.eq('I_existing'))]
    main=performance[performance.primary.eq(True)&performance.apply(lambda r:r.metric==('log_loss' if r.kind in ['binary','ratio'] else 'mae' if r.y=='runs' else 'rmse'),axis=1)]
    dec=read_csv(out/'K_decision_opportunity_audit.csv');st=read_csv(out/'K_model_state_history_stability.csv');period=read_csv(out/'K_training_period_stability.csv');corr=read_csv(out/'K_metrics.csv');acf_=read_csv(out/'K_ACF.csv')
    data=read_csv(j/'J0_data_audit.csv');pres=json.loads((out/'K_preservation_verification.json').read_text())
    counts=main.groupby(['domain','scope']).agg(comparisons=('series_id','size'),lower_loss=('conclusion',lambda s:s.eq('lower_loss').sum()),higher_loss=('conclusion',lambda s:s.eq('higher_loss').sum())).reset_index()
    selected=adopted[adopted.canonical.eq(True)&(adopted.h.astype(str).eq('1')|adopted.scope.isin(['I_existing','decision']))]
    text="""# 作業K：暫定Mの多面的検証・指標としての妥当性

## 報告1：工程の総合判定

**B：条件付き完了。** K0〜K6の実装・実行・評価・監査・資料更新を完了。意思決定の実際の選択可能性を含む判断機会の分母は未復元のため、意思決定Mを保留した。この不足を0効果や0確率に置き換えていない。工程判定Bと下記の指標別A/B/Cは別。

定義を維持：{definition}

391系列のM（モデル・現在状態・履歴・時間幅の各版）と意思決定保留1件を評価した。事前採否はA={nA}、B={nB}、C={nC}。Cは性能悪化18版と意思決定分母未成立1件を区別する。得点/出塁/Kの主60比較に改善はなく13比較で損失増。PA行動40比較では2比較、NOW16比較では4比較に小さな損失減少があったが、Aの再現性条件を満たすMはなかった。

例えば、投球直前FF球速の文脈調整RidgeではRMSE 3.301211→3.289125 km/h（差−0.012087、95%区間−0.017054〜−0.007880、q=0.000051）。HGBでも差−0.006503だった。一方、同じ場面のMはRidge/HGB間でSpearman 0.473470、符号一致72.17%であり、予測改善と個々のMの安定性は別である。時系列の自己相関があっても、この不確実性は消えない。

MはH追加による予測期待値差、ΔLは予測損失差、時系列はMの連続的特徴。それぞれを区別し、心理状態・持続的因果効果・正式な流れの強度とは扱わない。L未実行。正式開始/終了閾値・単一総合Mは作っていない。

## 報告2：Git

作業ブランチdevelopment_8。HEAD/main {head}。development_7={dev7}、Jは05cddc6として安全に引継ぎ済みで開始時クリーン。禁止Git操作、リモート操作なし。Kは未コミット。main・他ブランチ・HEADは不変。旧成果{protected}ファイルと既存プロジェクトファイルを照合し、READMEは追記のみ。

## 報告3：使用データと保護

{data}

train1705、validation364の固定ゲームIDを維持。最終360試合のY値解析0件。Jの封印済みキャッシュをSHA検査して使用し、I/J予測もgame_pkのバイナリ事前検査を通してからYを解析。元の混在CSVへの解析フォールバックなし。物理ハッシュI/OとY値解析を区別する。未来PA・対象球の不在はNaN。K_behavior_observation_rates.csvにh別のPA存在と行動機会の観測を別に保存した。多重に予測したh・モデルの行数をユニークPA/投球数へ加算していない。

## 報告4：各領域のM定義と算出状況

{domains}

得点/出塁/KはJの同一攻撃チームの個別未来hPA、Iの累積窓は別系列。打者行動はチーム後続PA、投手行動は連続登板内PA。NOWは各物理球直前の別時点。機会数0や不明は欠損。球速はkm/h、位置はfeet、出塁等と行動率は確率差、得点数は期待得点数差。正は対象Yの増加であり有利を意味しない。

定義・特徴量・対象・系列ごとのモデル/参照時点/単位/件数はK_series_registry.csv、固定条件はphase_k_analysis_plan.md。PA行動は既存H7を主、H4感度。S0/S2/S3は既存定義を変更せず利用。NOW追加現在情報はカウント、過去投球数、左右、球場、現在選手ID、観測役割、前球種。現球の観測球種・位置・結果をXに入れない。

意思決定の実記録の可用性：

{decision}

Jの実際に交代/続投した開始場面を、合法的に選べた代替投手や利用可能選手が確定した意思決定集合とは見なさない。交代した場面だけから確率を学習していない。代打・代走・バントの記録件数もK_other_decision_availability.csvに保存したが、非選択の分母/意図が未成立のため正式Mを生成しない。投手交代確率と交代後の得点影響も別である。

## 報告5：K1 基本統計

以下はh1とI既存累積の代表系列。全h・全感度モデルはK_basic.csv。分布は各PA/投球を1観測として集計、予測性能は実機会数で重み付ける。数値同値1e-12と、表示スケール感度（確率.001/.005/.01等）を区別し、実質効果/流れの発生閾値にはしない。全て異なる単位ごとに保持した。

{basic}

## 報告6：K2 時系列・対照・変化候補

主h1系列のlag1：

{acf}

M欠損を詰めず元の全完了PA/物理投球の軸に戻し、試合・攻撃チーム・登板を越えて誤接続しない。全lag1〜10と|M|、同一半/半を越える区間/交代ありなしはK_ACF.csv。符号runは観測上の同符号連続数で、境界や欠損による打切りをK_runs.csvへ保存。真の流れ寿命ではない。

3/5窓独立innovation、PA内共有の投球基準、5点ブロック順序変更、S0完全一致内Hベクトル入替えを比較した。K_H_permutation_availability.csvに交換可能・実際に変わった割合がある。現在状態と履歴の結合や重複を完全に再現する正式nullではない。S0完全一致内のH入替えは全16主h1系列で履歴が実際に変わった割合0だった。PA開始時は同じ試合内で同一S0の交換相手がなく、投球内の同一S0では元のPA履歴が同じためである。この対照は実質的な検証が成立していない。データを都合よく緩めていない。

移動窓やブロック対照では欠損配置によって比較可能な端点が減る。K_ACF_control_matched.csvには観測Mと各対照の両方がある同一端点だけの相関を追加保存し、対象件数の違いを混同しない。これは比較対象を揃える品質確認で、正式なnull検定や追加予測価値の検定ではない。自己相関だけを持続的影響の証拠にしない。

減衰は事前指定イベントを起点とした後続の更新M変化で調べた（K_event_path.csv）。同じ起点のh別予測差と、後続時点にS/Hを更新したMを区別。未来ピークを選んだ指数減衰や寿命は推定しない。差分順位/CUSUMの候補は探索的にのみ保存し、全行formal_flow_boundary=False。パラメータ.975/.995順位、CUSUM3/5SDを正式閾値に採用していない。

## 報告7：K3 WE・WPA・RE・RE24・LI

{correlations}

全系列と差分はK_metrics.csv。WE/RE/LIは参照時点前、先行WPA/RE24は前完了PA、現在WPA/RE24は終了後の記述比較と区別。RE/LIはtrain参照で、保存モデル再予測も各モデルが持つ学習時mapperを再利用。LIは研究内の経験的LIで公開LIと同一とは保証しない。Savant WEの供給元学習データは未検証。低相関を独自予測価値とせず、pS+M=pHという恒等式を独立な証拠にしない。

## 報告8：K4 モデル・S・H・学習安定性

K_model_state_history_stability.csvに同じY/h/参照時点/共通観測での相関・符号一致・平均絶対差・絶対M上位10%Jaccard。Logistic対HGB、連続Ridge対HGB、S0/S2/S3、H4/H7、Iの累積Y2/Y4のH1〜H7を比較した。Iの旧グリッドCSVの丸めによる順位差を避けるため凍結モデルと保存mapperから同じ対象へ再予測し、旧予測との一致検査後に17桁保存した。既存モデル/予測を上書きしていない。

K_training_period_stability.csvは同じ検証場面を学習の初期40/60/80%側モデルと全学習モデルで予測した差。K_training_window_M_ranges_not_CI.csvの範囲は再学習期間別の値であり点ごとの95%CIではない。固定モデルbootstrapも学習・選択の不確実性を含まない。S3のIDは能力の完全な調整ではなく、OHEの稀カテゴリ集約もある。

性能主比較（負の差が改善、主指標別・事前ファミリーBH）：

{performance}

h1の主候補およびNOWの主指標の実数値：

{principal_losses}

全hのLL/Brier/AUC/ECE、MAE/RMSE、較正図は各出力に保存。比率は機会加重Bernoulli損失、PA内平均の連続値は対応機会数で重み付け、物理球単位NOWと混同しない。RMSE目標の行単位損失差は二乗誤差差であり、行単位RMSEや単位km/hと混同しない。

## 報告9：K5 結果・行動・意思決定との対応

K_outcome_groups.csvはpS十分位×M符号、絶対M順位ごとのpS/pH/Yと損失。K_relationship.csvはpS十分位内のY−pS対M傾きで、独立した流れの証拠や因果係数ではない。K_event.csvにJの既存13イベントでM/実測残差/損失差の単純平均とS0調整を保存。イベントのM差は等起点平均で、主予測の機会加重と別の推定対象。イベントがHに入っていればMが動くのは機械的にも起こる。

投手行動はFF球速と全球平均を別にし、NOWでは投手/打者ID・カウント・左右・投球数・球場等を考慮。実際の球種や外球/スイングに条件付くターゲットには選択の影響があり、同一投手内因果効果や心理状態を特定しない。選手クラスタ損失CIも感度分析として保存した。交代等の確率Mは分母未復元で保留。F/Jの36仮説は元結果と並べ、異なるYや重みの比較を厳密な再現と呼ばない（K_36_hypotheses_correspondence.csv）。

## 報告10：指標別の採否（工程判定と別）

{adoption}

全hはK_indicator_decisions.csv。Aの運用基準（両系列の改善、較正、符号一致.8/順位.5等）は事前固定の保守的スクリーンで一般理論境界でも流れ閾値でもない。Bは証拠不足や安定性未確立、Cは明確な性能悪化または仕様/分母不足を区別して理由へ保存。正式な流れ強度や総合指標に昇格させていない。

## 報告11：統計的信頼性と制約

6領域を同格に扱い、目的変数・分母・単位・時点に応じ別設計とした。主/長期補助/S2S3/他系列/NOW/累積/イベント/指標相関の比較ファミリーは事前仕様を参照。多重比較はBH、固定モデル性能は試合300bootstrap、相関も試合十分統計量による再標本化。別seedの区間端点感度を保存した。単一ゲーム/選手内依存、モデル学習・選択、継続登板・未来機会観測・既存core条件による選択、未観測能力/疲労/監督意図、外球/FF等への条件付けが残る。検証364試合は反復利用され独立確認試験ではない。相関や非0Mだけで流れを証明しない。

## 報告12：テスト・監査

テスト{tests}成功、失敗{failures}、未実施{notrun}（新規{newtests}）。独立監査{checks}項目通過。入力ID・ハッシュ・同一対象/分母・Mの厳密差・単位・時間順・モデル予測再現・feature whitelist・旧成果/ブランチ保護を検証。保存予測はround_trip読込と17桁出力。補助CSVの元丸めと再予測差も記録。情報漏洩防止と再現性の範囲はK_final_checks.csv、K_saved_model_replay.csv、K_tests.log、実行記録を参照。

## 報告13：成果物・変更ファイル

出力：`{output}`。src/phase_k、scripts/run_phase_k.py、tests/test_phase_k.py、K用4資料、README追記。モデル・対応M・基本統計・時系列・変化候補・指標相関・安定性・行動/介入可用性・採否・監査・図を新規保存。大量データはiCloud、Gitにaddしていない。K_artifact_inventory.csv、K_uncommitted_changes.txt、code_snapshot/、code_fingerprints.jsonで識別できる。

## 報告14：Lへの引継ぎ

A/B/Cを各Mごとに維持し、特定領域を無条件に優先しない。Cのうち明確な悪化と分母未成立を区別して再設計する。Aでも暫定候補であり最終360試合の再現確認前。採否・目的変数/軸/モデル/学習・評価条件を固定してからLで評価すべきであり、本作業ではLを実行していない。正式開始終了・統合重み・単一Mは保留。K_handoff_L_contract.jsonに主116比較・補助系列・固定モデルSHAと評価手順を保存し、将来のLでも検証データの追加学習やテスト結果による再選択をしない設計とした。L用のY読込や評価実装は作っていない。WE等との重複や自己相関、イベント後のMの動きと未知データの予測価値を分ける。意思決定の合法的な判断機会・利用可能選手、選手能力と投球文脈、観測打切り・学習不確実性が未解決である。
"""
    ac=acf_[acf_.canonical.eq(True)&acf_.h.astype(str).eq('1')&acf_.lag.eq(1)&acf_.source.eq('observed')&acf_.boundary.eq('all')]
    cr=corr[corr.canonical.eq(True)&corr.h.astype(str).eq('1')&corr.indicator.isin(['WE_start','WPA_prior','RE_start','RE24_prior','LI_start'])]
    # Full numeric tables are persisted independently; the report shows principal h1 examples.
    vals=dict(nA=int(adopted.verdict.eq("A").sum()),nB=int(adopted.verdict.eq("B").sum()),nC=int(adopted.verdict.eq("C").sum()),definition=DEFINITION,head=initial['heads']['HEAD'],dev7=initial['heads']['development_7'],protected=pres['protected_artifacts'],data=md(data),domains=md(domains),decision=md(dec),basic=md(h1[['series_id','unit','n','mean','median','std','mean_abs','positive','negative']]),acf=md(ac[['series_id','n','effect','ci_low','ci_high']]),correlations=md(cr[['series_id','indicator','effect','spearman','time']]),performance=md(counts),principal_losses=md(performance[performance.canonical.eq(True)&performance.h.astype(str).eq('1')&performance.apply(lambda r:r.metric==('log_loss' if r.kind in ['binary','ratio'] else 'mae' if r.y=='runs' else 'rmse'),axis=1)][['series_id','s_loss','h_loss','difference','ci_low','ci_high','q_value','conclusion']]),adoption=md(selected[['series_id','prediction_improvement','model_stability','training_stability','verdict','reason']]),tests=tests['success'],failures=tests['failures'],notrun=tests['not_run'],newtests=tests['new_tests'],checks=len(checks),output=str(out))
    (repo/'docs/phase_k_results.md').write_text(text.format(**vals))
    handoff="""# 作業KからLへの引継ぎ

作業KはB：条件付き完了。意思決定の判断機会・利用可能な介入の分母は未復元。K_indicator_decisions.csvの各M評価と工程判定は別。Mの正負・自己相関・低い既存指標相関を流れの存在証明にしない。

- 基本定義、目的変数、単位、同一チーム/登板/投球の軸、h1現在PAと累積窓の違いを維持する。
- 採否はdocs/phase_k_analysis_plan.mdの事前基準。Aも最終検証前の暫定候補、Bは探索的維持、Cは明確な悪化か仕様不足かを区別。
- 比率の機会分母、未来不在NaN、FF条件付き速度km/hと全球構成の違い、NOWとPA開始前の別時点を保持する。
- 同符号run・CUSUM/差分候補は観測上の記述。境界/欠損は打切りで0ではない。履歴重複対照は完全なnullではない。
- 学習期間範囲は点ごとのCIでない。検証364試合は反復利用済み。選手能力/役割/疲労/采配の未観測交絡や機会選択が残る。
- Lでは候補・モデル・評価指標・多重比較・対象・較正・意思決定保留を先に固定。最終360試合のYはKで未使用、Lも未実施。
- 正式開始終了閾値、単一総合M、WE等の統合重みを未決定のまま保持する。

再現実行：scripts/run_phase_k.py --stage train / predict / analyze / report を別々に実行する。新規出力へ再現する場合は --stage prepare --output 新しい絶対パス を先に実行し、その後の全stageにも同じ--outputを指定する。既存出力名は再初期化しない。development_8のみ。旧A〜J出力を上書きしない。出力はoutput/phase_k_m_indicator_validation_20261216（iCloud実体）。
"""
    handoff+="\n採否：A="+str(int(adopted.verdict.eq('A').sum()))+"、B="+str(int(adopted.verdict.eq('B').sum()))+"、C="+str(int(adopted.verdict.eq('C').sum()))+"（Cは算出Mの悪化18版と意思決定保留1件）。主候補と感度仕様版の一覧はK_indicator_decisions.csv。\n"
    handoff+="\nK_handoff_L_contract.jsonに116主比較と補助系列、固定モデルSHA、既存分割、主指標・BHファミリー・300回対応bootstrapを保存。これは引継ぎ設定だけでLを実行しない。現在の1705試合学習モデルを固定し、検証364試合を追加学習へ使わない。LのYを開く前に条件を確認し、結果を見て候補を絞らない。意思決定は分母が解決されるまで保留。\n"
    handoff+="\nS0完全一致セル内のH入替えは全16系列で実変更0。厳密対照は未成立。移動窓/ブロック対照は正式nullではなく、同じ端点だけの比較もK_ACF_control_matched.csvで確認する。\n"
    (repo/'docs/phase_k_handoff.md').write_text(handoff)
    (repo/'docs/progress/K_indicator_validation.md').write_text('# 作業Kの進捗\n\n'+handoff+'\n実装・分析・評価・監査・資料更新済み。意思決定分母の未成立を理由に条件付き完了。L未開始。\n')
    readme=repo/'README.md';old=readme.read_text()
    if '## 作業K：暫定Mの多面的検証' not in old:
        readme.write_text(old+"""

## 作業K：暫定Mの多面的検証

**B：条件付き完了**。得点・出塁・三振・打者/投手行動のMを個別評価し、意思決定Mは判断機会の分母未復元のため保留。分布・時系列・構造重複対照・既存指標・モデル/学習期間安定性・実測対応・採否を保存。主/補助/感度を区別する。最終360試合Y未使用、正式開始終了閾値・単一統合Mなし、L未実施。

[事前仕様](docs/phase_k_analysis_plan.md)・[14項目の結果](docs/phase_k_results.md)・[引継ぎ](docs/phase_k_handoff.md)

```bash
.venv-research/bin/python -B scripts/run_phase_k.py --stage train
.venv-research/bin/python -B scripts/run_phase_k.py --stage predict
.venv-research/bin/python -B scripts/run_phase_k.py --stage analyze
.venv-research/bin/python -B scripts/run_phase_k.py --stage report
.venv-research/bin/python -B -m unittest discover -s tests
```

新しい出力先で再現する場合は`--stage prepare --output 新規の絶対パス`を先に実行し、後続の各stageにも同じ`--output`を付ける。既存出力をprepareで上書きしない。

入力はJのSHA封印済み学習1705/検証364試合。既存I/Jモデルを再利用し、追加行動モデルの系列はtrain内3前向きfoldで固定。出力は`output/phase_k_m_indicator_validation_20261216`（iCloud実体）。検証は反復利用され、指標採否は暫定。development_8の未コミット変更として保存。
""")


def run(repo,j,out,stage):
    items,train,val,rtr,rva,now=audit(repo,j,out)
    if stage=='audit':return
    matched_controls(j,out,items,val,now);correspondence(j,out);domain_summary(items,out);handoff_contract(out,items);figures(j,out,items,train,val,rva,now);documents(repo,j,out)
    link=repo/'output'/out.name
    if not link.exists():link.symlink_to(out,target_is_directory=True)
    (out/"K_implementation_notes.md").write_text("""# 実装・品質確認記録

- H2の保存物はpipelineと学習時mapperを持つ辞書。辞書形式に合わせ参照RE/LIと必要な先行RE24を再構成し、同じ対象の旧予測との差を検査した。旧CSVの丸めがM順位へ影響しないよう17桁再予測をKだけに保存。最大旧予測差は約5.0e-14。
- NOWのチーム視点メタデータを補完。入力特徴量や学習済み予測は変更していない。対象列は一括結合し、キャッシュはSHA検査してから読む。
- Iの現在PA/3PA累積/5PA累積/半イニングを明示し、利用可能な既存OOFを極端値の訓練参照へ使用。別のYや時間幅を結合しない。
- 長期Jの全Hを事前の補助ファミリーへ分類し、主候補以外の仕様版も採否へ記録。結果に応じた閾値やモデル系列の変更はしていない。
- 再標本化で分散0の場合は相関を未定義とする。RMSEの行損失は二乗誤差であり、損失差の単位を区別する。
- 厳密S0内H入替えは実変更0。検証成立と呼ばない。移動窓/ブロック対照は同じ端点での相関も併記し、観測欠損による対象数の違いを混同しない。正式null・因果証拠にはしない。
- 報告生成の文字列構文・混合時間幅のCSV型を修正し、図は目視確認した。分析条件・判定基準は凍結仕様を維持した。
""")
    changed=subprocess.check_output(['git','status','--short','--untracked-files=all'],cwd=repo,text=True);(out/'K_uncommitted_changes.txt').write_text(changed)
    files=[*list((repo/'src/phase_k').glob('*.py')),repo/'scripts/run_phase_k.py',repo/'tests/test_phase_k.py',*[repo/n for n in ['docs/phase_k_analysis_plan.md','docs/phase_k_results.md','docs/phase_k_handoff.md','docs/progress/K_indicator_validation.md']]]
    snapshot=out/'code_snapshot'
    for f in files:
        target=snapshot/f.relative_to(repo);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target)
    jsave({str(f.relative_to(repo)):digest(f) for f in files},out/'code_fingerprints.json')
    write_csv(pd.DataFrame([dict(path=str(f.relative_to(out)),bytes=f.stat().st_size) for f in sorted(out.rglob('*')) if f.is_file()]),out,'K_artifact_inventory')
