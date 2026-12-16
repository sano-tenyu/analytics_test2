"""K1-K6 analyses of separate candidate expectations, never a combined flow score."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
from threadpoolctl import threadpool_limits
from baseline_models.design import KEY,SETS
from baseline_models.data import digest
from baseline_models.metrics import StateMetrics
from model_comparison.io import read_csv,write_csv
from model_comparison.analysis import preflight_predictions
from phase_j.data import load_cache,save_cache
from phase_j.behavior import exposures
from phase_j.evaluation import standardized
from exploration.comparison import bh_adjust,cluster_interval
from .design import *
from .data import training_inputs,validation_inputs,attach_targets
from .evaluation import scores,paired,calibration,losses,multiplicity
from .modeling import columns,predict
from .temporal import correlation,acf,sign_runs,control_series,candidates,group_columns


def registry(out):return [json.loads(f.read_text()) for f in sorted((out/"pairs").glob("*.json"))]


def read_pair(meta,allowed):
    path=Path(meta["path"])
    if digest(path)!=meta["pair_sha256"]:raise ValueError("M pair fingerprint changed")
    preflight_predictions(path,allowed)
    d=read_csv(path)
    if d.duplicated(KEY+["pitch_number"]).any():raise ValueError("Duplicate M anchor")
    if not np.array_equal(d.M.to_numpy(),(d.p_h-d.p_s).to_numpy()):raise ValueError("M subtraction precision mismatch")
    if not np.isfinite(d[["p_h","p_s","M","y_true","den"]]).all().all() or not d.den.gt(0).all():raise ValueError("Invalid pair")
    return d


def full_axis(meta,p,now,pair):
    keys=KEY+["pitch_number"]
    if meta["axis"]=="pitch":base=now.copy()
    else:
        base=p.loc[p.is_completed.eq(1)].copy();base["pitch_number"]=0
    cols=list(dict.fromkeys(keys+SETS["S0"]+["batting_team","fielding_team","half_inning_index","J_stint","pitcher_start","batter_start","game_date"]))
    base=base[cols].merge(pair.drop(columns="game_date"),on=keys,how="left",validate="one_to_one")
    return base.sort_values(keys).reset_index(drop=True)


def oof(meta,j,out,train_games):
    if meta["scope"]=="I_existing" and meta["canonical"]:
        source=j.parent/"phase_i_existing_model_comparison_20261211/i_provisional_M_train_oof.csv"
        preflight_predictions(source,train_games)
        old=read_csv(source,usecols=["game_pk","y_name","M_hat"])
        return old.loc[old.y_name.eq(meta["y"]),"M_hat"].to_numpy()
    if meta["h"]!=1:return None
    arrays=[]
    for f in [1,2,3]:
        y,hist,fam=meta["y"],meta["history"],meta["model_family"]
        if meta["scope"]=="J_individual_PA" and meta["s"]=="S0":
            folder=j/"J1/cv";a=folder/f"{f}_{y}_h1_S0_{hist}_{fam}.csv";b=folder/f"{f}_{y}_h1_S0_none_{fam}.csv";col="prediction_s_plus_h"
        elif meta["scope"] in ["PA","NOW"]:
            folder=out/("models_cv_now" if meta["scope"]=="NOW" else "models_cv");s=meta["s"]
            a=folder/f"{f}_{y}_h1_{s}_{hist}_{fam}.csv";b=folder/f"{f}_{y}_h1_{s}_none_{fam}.csv";col="prediction"
        else:return None
        if not a.exists() or not b.exists():return None
        preflight_predictions(a,train_games);preflight_predictions(b,train_games);aa=read_csv(a);bb=read_csv(b)
        keys=KEY+(["pitch_number"] if "pitch_number" in aa else [])
        if not np.array_equal(aa[keys].to_numpy(),bb[keys].to_numpy()):raise ValueError("OOF unpaired")
        arrays.append(aa[col].to_numpy()-bb[col].to_numpy())
    return np.concatenate(arrays)


def family(meta,metric):
    h=meta["h"]
    if meta["scope"]=="NOW":s="NOW/main" if meta["primary"] else "NOW/sensitivity"
    elif meta["primary"]:s="primary/"+meta["domain"]
    elif isinstance(h,int) and h>5 and (meta["canonical"] or meta["scope"]=="J_individual_PA" and meta["s"]=="S0"):s="long/"+meta["domain"]
    elif meta["scope"].startswith("I"):s=meta["scope"]+"/"+meta["domain"]
    else:s="sensitivity/"+meta["domain"]
    return s+("/secondary" if metric!=meta["primary_metric"] else "")


def basic_stats(pair,full,meta,train_m):
    m=pair.M;unit=meta["unit"]
    row=dict(n=len(pair),games=pair.game_pk.nunique(),n_axis=len(full),missing=int(full.M.isna().sum()),missing_rate=full.M.isna().mean(),mean=m.mean(),median=m.median(),std=m.std(),minimum=m.min(),maximum=m.max(),mean_abs=m.abs().mean(),positive=(m>ZERO).mean(),negative=(m< -ZERO).mean(),numerical_zero=m.abs().le(ZERO).mean(),zero_atol=ZERO,pred_s_min=pair.p_s.min(),pred_s_max=pair.p_s.max(),pred_h_min=pair.p_h.min(),pred_h_max=pair.p_h.max())
    for v in [.05,.25,.5,.75,.95]:row['q'+str(int(v*100))]=m.quantile(v)
    scales=[.001,.005,.01] if unit=="probability" else [.1,.5,1.] if unit=="km/h" else [.001,.01,.05] if unit=="expected_runs" else [.01,.05,.1]
    for scale in scales:row['descriptive_abs_le_'+str(scale)]=m.abs().le(scale).mean()
    threshold=np.quantile(abs(train_m),.99) if train_m is not None else m.abs().quantile(.99)
    row.update(extreme_threshold=float(threshold),extreme_n=int(m.abs().gt(threshold).sum()),extreme_reference="train OOF absolute 99%" if train_m is not None else "validation descriptive rank only")
    return row


def relationship(pair):
    q=pair.copy();q["bin"]=pd.qcut(q.p_s.rank(method="first"),10,labels=False)
    w=q.den.to_numpy();res=q.y_true-q.p_s
    group=q.groupby("bin")
    meanx=group.apply(lambda d:np.average(d.M,weights=d.den),include_groups=False)
    meanr=q.assign(res=res).groupby("bin").apply(lambda d:np.average(d.res,weights=d.den),include_groups=False)
    x=q.M-q.bin.map(meanx);r=res-q.bin.map(meanr);den=float(np.sum(w*x*x))
    if den<1e-24:return dict(effect=np.nan,status="M_variance_insufficient")
    beta=float(np.sum(w*x*r)/den);influence=w*x*(r-beta*x)/den
    return dict(**cluster_interval(influence,q.game_pk,beta),status="estimated",test="slope of Y-pS on M within pS rank deciles; association not independent proof")


def metric_frame(train,p,now,raw):
    mapper=StateMetrics().fit(train)
    q=p.copy();q["WE_start"]=q.batting_we_before;q["RE_start"]=q.re_before;q["LI_start"]=q.li_before
    after=q.re_end_key.map(mapper.re_).where(~q.re_terminal,0.)
    delta=(q.runs_in_pa+after-q.re_before).where(q.re_allowed)
    q["RE24_post"]=delta;q["WPA_post"]=q.wpa_batting.where(q.we_after_confirmed_flag.eq(True))
    q["WPA_prior"]=q.ptr_team_1.map(q.WPA_post);q["RE24_prior"]=q.ptr_team_1.map(delta)
    cols=["WE_start","RE_start","LI_start","WPA_prior","RE24_prior","WPA_post","RE24_post"]
    nq=now.copy();nq["base_out_state"]=nq.outs_before.astype(int).astype(str)+"_"+nq.runner_state
    nq=mapper.transform(nq);top=nq.inning_topbot.eq("Top")
    nq["WE_start"]=raw.home_win_exp.where(~top,1-raw.home_win_exp).to_numpy();nq["RE_start"]=nq.re_before;nq["LI_start"]=nq.li_before
    ix=pd.MultiIndex.from_frame(nq[KEY]);original=q.set_index(KEY)
    for c in cols[3:]:nq[c]=original[c].reindex(ix).to_numpy()
    q["pitch_number"]=0
    return q[KEY+["pitch_number"]+cols],nq[KEY+["pitch_number"]+cols]


def analyze_one(meta,pair,p,now,metrics,events,train_m):
    full=full_axis(meta,p,now,pair);unit=meta["unit"]
    result={"basic":basic_stats(pair,full,meta,train_m),"performance":[],"calibration":[],"strata":[],"outcome_groups":[],"ACF":[],"runs":[],"candidates":[],"metrics":[],"examples":[],"event":[],"event_path":[],"boundary":[]}
    kind=meta["kind"];names=["log_loss","brier"] if kind in ["ratio","binary"] else ["mae","rmse"]
    sa=scores(pair.y_true,pair.p_s,pair.den,kind);sb=scores(pair.y_true,pair.p_h,pair.den,kind)
    result["points"]={"S":sa,"S_H":sb}
    for metric in names:
        r=paired(pair,metric);r.update(metric=metric,comparison_family=family(meta,metric));result["performance"].append(r)
    if kind in ["ratio","binary"]:
        for label,c in [("S","p_s"),("S_H","p_h")]:
            result["calibration"] += calibration(pair,c).assign(model=label).to_dict("records")
    result["relationship"]=relationship(pair)
    # Actual results and per-PA/pitch losses are descriptive, not added to X.
    loss=losses(pair.y_true,pair.p_h,meta["primary_metric"])-losses(pair.y_true,pair.p_s,meta["primary_metric"])
    q=pair.assign(loss_difference=loss,sign=np.where(pair.M.abs().le(ZERO),"numeric_zero",np.where(pair.M.gt(0),"positive","negative")),pS_decile=pd.qcut(pair.p_s.rank(method="first"),10,labels=False),M_abs_decile=pd.qcut(pair.M.abs().rank(method="first"),10,labels=False))
    for cols in [["sign"],["pS_decile","sign"],["M_abs_decile"]]:
        for key,g in q.groupby(cols,dropna=False):
            result["outcome_groups"].append(dict(loss_difference_unit="squared_"+unit if meta["primary_metric"]=="rmse" else "log_loss" if kind in ["ratio","binary"] else unit,group="/".join(cols),level=str(key),n=len(g),opportunities=g.den.sum(),mean_M=np.average(g.M,weights=g.den),observed=np.average(g.y_true,weights=g.den),pred_s=np.average(g.p_s,weights=g.den),pred_h=np.average(g.p_h,weights=g.den),loss_difference=np.average(g.loss_difference,weights=g.den)))
    observed=full[full.M.notna()]
    for col in SETS["S0"]:
        for level,g in observed.groupby(col,dropna=False):result["strata"].append(dict(variable=col,level=level,n=len(g),mean=g.M.mean(),median=g.M.median(),mean_abs=g.M.abs().mean()))
    if meta["canonical"]:
        result["ACF"]+=acf(full,meta)
        absolute=full.copy();absolute["absolute_M"]=absolute.M.abs()
        result["ACF"]+=acf(absolute,meta,"absolute_M","absolute_M")
        result["runs"]=sign_runs(full,meta)
        controlled=control_series(full,meta)
        for col in ["innovation_roll3","innovation_roll5","block5_permutation"]:
            # Controls are descriptive structural benchmarks, not formal null p-values.
            a=acf(controlled,meta,col,col)
            for r in a:r["p_value"]=np.nan;r["formal_null"]=False
            result["ACF"]+=a
        if meta["h"]==1:
            result["candidates"]=candidates(full,meta,train_m)
            groups=group_columns(meta)
            prior=full.groupby(groups).shift()
            valid=full.M.notna()&prior.M.notna()
            flip=np.sign(full.M).ne(np.sign(prior.M)) & full.M.abs().gt(ZERO)&prior.M.abs().gt(ZERO)
            for label,mask in [("same_half",valid&full.half_inning_index.eq(prior.half_inning_index)),("cross_half",valid&full.half_inning_index.ne(prior.half_inning_index)),("pitcher_change",valid&full.pitcher_start.ne(prior.pitcher_start))]:
                result["boundary"].append(dict(boundary=label,n=int(mask.sum()),mean_difference=(full.M-prior.M)[mask].mean(),mean_abs_difference=(full.M-prior.M)[mask].abs().mean(),sign_reversal_rate=flip[mask].mean()))
    # K3 stays time-aligned: current endpoint measures are descriptive only.
    if meta["canonical"]:
        met=metrics[1] if meta["axis"]=="pitch" else metrics[0]
        aligned=full.merge(met,on=KEY+["pitch_number"],how="left",validate="one_to_one")
        for column in ["WE_start","RE_start","LI_start","WPA_prior","RE24_prior","WPA_post","RE24_post"]:
            rr=correlation(aligned.M,aligned[column],aligned.game_pk);rr.update(indicator=column,time="post_current_PA_descriptive_only" if column.endswith("post") else "available_before_reference_time",comparison_family="indicators/"+meta["domain"])
            result["metrics"].append(rr)
            groups=group_columns(meta);dM=aligned.M-aligned.groupby(groups).M.shift();dI=aligned[column]-aligned.groupby(groups)[column].shift()
            rr=correlation(dM,dI,aligned.game_pk);rr.update(indicator="delta_"+column,time="difference_not_feature",comparison_family="indicator_differences/"+meta["domain"]);result["metrics"].append(rr)
        # Examples chosen by ranks only; neither direction is a flow criterion.
        if meta["h"]==1:
            q=aligned.assign(abs_M=aligned.M.abs(),abs_WPA=aligned.WPA_post.abs())
            for label,mask,rank in [("large_M_small_WPA",q.abs_WPA.le(q.abs_WPA.quantile(.5)),"abs_M"),("large_WPA_small_M",q.abs_M.le(q.abs_M.quantile(.5)),"abs_WPA")]:
                example=q[mask].nlargest(5,rank)
                for row in example.to_dict("records"):result["examples"].append({k:row[k] for k in KEY+["pitch_number","M","WE_start","WPA_post","RE_start","RE24_post"]}|dict(example_type=label))
    # Prespecified J events: association of M/Y/loss, with common S0 support.
    if meta["canonical"] and (meta["h"] in [1,3,5] or meta["scope"]=="I_existing"):
        ev=full[KEY].merge(events.reset_index(drop=True),on=KEY,how="left",validate="many_to_one")
        for event in [c for c in events if c not in KEY]:
            exposure=ev[event];available=full.M.notna()&exposure.notna()
            for outcome in ["M","Y_minus_pS","loss_difference"]:
                value=full.M if outcome=="M" else full.y_true-full.p_s if outcome=="Y_minus_pS" else pd.Series(losses(full.y_true,full.p_h,meta["primary_metric"])-losses(full.y_true,full.p_s,meta["primary_metric"]),index=full.index)
                d=full[SETS["S0"]].assign(exposure=exposure,num=value,den=1.,game_pk=full.game_pk,actor=full.pitcher_start if meta["domain"]=="pitcher_behavior" else full.batter_start)
                for adjustment,columns_ in [("unadjusted",[]),("S0",SETS["S0"])]:
                    r,_=standardized(d[available],columns_);r.update(event=event,outcome=outcome,adjustment=adjustment,comparison_family="event/"+meta["domain"]+"/"+outcome+"/"+adjustment);result["event"].append(r)
            if meta["h"]==1:
                for lag in range(0,11):
                    future=full.groupby(group_columns(meta)).M.shift(-lag)
                    change=future-full.M
                    mask=available&exposure.eq(1)&future.notna()
                    if mask.any():
                        value=change[mask];effect=value.mean();r=cluster_interval((value-effect)/len(value),full.loc[mask,"game_pk"],effect)
                        result["event_path"].append(dict(event=event,temporal_lag=lag,n=int(mask.sum()),origins=int((available&exposure.eq(1)).sum()),future_observation_rate=float(mask.sum()/max(1,(available&exposure.eq(1)).sum())),mean_M_origin=full.loc[mask,"M"].mean(),mean_M_at_later_time=future[mask].mean(),**r,interpretation="updated M at later time, not fixed-origin horizon prediction or flow lifetime"))
    return result


def compare_series(a,b):
    key=KEY+["pitch_number"]
    d=a.merge(b,on=key,suffixes=("_a","_b"),validate="one_to_one")
    if not len(d):return dict(n=0,status="no_common_anchors")
    if not np.array_equal(d.y_true_a,d.y_true_b) or not np.array_equal(d.den_a,d.den_b):raise ValueError("Stability compared unlike Y/denominators")
    x,y=d.M_a.to_numpy(),d.M_b.to_numpy();sign=lambda z:np.where(abs(z)<=ZERO,0,np.sign(z))
    n=max(1,int(np.ceil(.1*len(d))));topa=set(np.argsort(abs(x))[-n:]);topb=set(np.argsort(abs(y))[-n:])
    r=correlation(x,y,d.game_pk);r.update(sign_agreement=float(np.mean(sign(x)==sign(y))),mean_abs_a=np.mean(abs(x)),mean_abs_b=np.mean(abs(y)),mean_absolute_difference=np.mean(abs(x-y)),top10_abs_jaccard=len(topa&topb)/len(topa|topb),status="estimated" if np.std(x)>0 and np.std(y)>0 else "constant_M")
    return r


def run(repo,j,out):
    train,rtrain,nowtr=training_inputs(j,out);p,raw,now=validation_inputs(j,out)
    tx,vx=load_cache(j/"J1/prepared_final.joblib");tx=attach_targets(tx,train);vx=attach_targets(vx,p)
    _,ev=exposures(p);events=pd.concat([p[KEY],ev],axis=1)
    metrics=metric_frame(tx,vx,now,raw)
    allowed=set(p.game_pk);train_games=set(train.game_pk)
    registry_=registry(out);save_tables={k:[] for k in ["basic","performance","calibration","strata","outcome_groups","ACF","runs","candidates","metrics","examples","event","event_path","boundary","relationship","point_metrics"]}
    folder=out/"analysis_cache";folder.mkdir(exist_ok=True)
    for i,meta in enumerate(registry_):
        pair=read_pair(meta,allowed);file=folder/(meta["series_id"]+".joblib")
        if file.exists():
            cached=load_cache(file)
            if cached["pair_sha"]==meta["pair_sha256"]:
                result=cached["result"]
                if meta["scope"]=="I_existing" and meta["canonical"] and result["basic"]["extreme_reference"]!="train OOF absolute 99%":
                    result=analyze_one(meta,pair,vx,now,metrics,events,oof(meta,j,out,train_games))
                    save_cache(dict(pair_sha=meta["pair_sha256"],result=result),file)
            else:raise ValueError("Analysis cache refers to changed pair")
        else:
            train_m=oof(meta,j,out,train_games) if meta["canonical"] else None
            result=analyze_one(meta,pair,vx,now,metrics,events,train_m)
            save_cache(dict(pair_sha=meta["pair_sha256"],result=result),file)
        tags={k:meta[k] for k in ["series_id","y","h","s","history","model_family","scope","domain","kind","unit","canonical","primary"]}
        for key in save_tables:
            if key=="point_metrics":rows=[dict(model=k,**v) for k,v in result["points"].items()]
            elif key in ["basic","relationship"]:rows=[result[key]]
            else:rows=result[key]
            if key=="performance":rows=[dict(r,comparison_family=family(meta,r["metric"])) for r in rows]
            save_tables[key]+=[dict(**tags,**r) for r in rows]
        if i%10==0:print('ANALYZE',i+1,len(registry_),meta["series_id"],flush=True)
    for name,rows in save_tables.items():
        table=pd.DataFrame(rows)
        if "p_value" in table:
            if name=="performance":table=multiplicity(table)
            elif "comparison_family" in table:
                table["q_value"]=np.nan
                for _,idx in table.groupby("comparison_family").groups.items():
                    pv=table.loc[idx,"p_value"]
                    if "status" in table:pv=pv.where(table.loc[idx,"status"].eq("estimated"))
                    table.loc[idx,"q_value"]=np.where(pv.notna(),bh_adjust(pv.fillna(1)),np.nan)
        write_csv(table,out,"K_"+name)
    write_csv(pd.DataFrame(registry_),out,"K_series_registry")
    # Same Y, same horizon and cohort, varying model/state/history; pairwise common anchors.
    stability=[]
    for meta in registry_:
        if not meta["canonical"] or (meta["h"] not in [1,3,5] and meta["scope"]!="I_existing"):continue
        a=read_pair(meta,allowed)
        related=[m for m in registry_ if m["y"]==meta["y"] and m["h"]==meta["h"] and m["scope"]==meta["scope"] and m["series_id"]!=meta["series_id"]]
        for other in related:
            b=read_pair(other,allowed);r=compare_series(a,b)
            stability.append(dict(reference=meta["series_id"],comparison=other["series_id"],y=meta["y"],h=meta["h"],scope=meta["scope"],changed_s=other["s"],changed_h=other["history"],changed_family=other["model_family"],**r))
    for meta in registry_:
        if meta["scope"]!="I_H_sets" or meta["history"]!="H4" or meta["model_family"]!="hist":continue
        a=read_pair(meta,allowed)
        for other in registry_:
            if other["scope"]!=meta["scope"] or other["y"]!=meta["y"] or other["series_id"]==meta["series_id"]:continue
            r=compare_series(a,read_pair(other,allowed));stability.append(dict(reference=meta["series_id"],comparison=other["series_id"],y=meta["y"],h=meta["h"],scope=meta["scope"],changed_s=other["s"],changed_h=other["history"],changed_family=other["model_family"],**r))
    write_csv(pd.DataFrame(stability),out,"K_model_state_history_stability")
    training_stability(registry_,j,out,vx,now,allowed)
    conditional_controls(registry_,j,out,vx,now,allowed)
    decision_audit(j,out)
    adoption(out)


def align_x(source,pair,now=False):
    keys=KEY+(["pitch_number"] if now else [])
    ix=pd.MultiIndex.from_frame(pair[keys]);indexed=source.set_index(keys,drop=False)
    x=indexed.reindex(ix).reset_index(drop=True)
    if not np.array_equal(x[keys].to_numpy(),pair[keys].to_numpy()):raise ValueError("Prediction X identity mismatch")
    return x


def training_stability(items,j,out,vx,now,allowed):
    records=[];ranges=[];cluster_sensitivity=[];bootstrap_checks=[]
    for meta in items:
        if not meta["canonical"] or meta["h"]!=1:continue
        q=read_pair(meta,allowed);isnow=meta["scope"]=="NOW";x=align_x(now if isnow else vx,q,isnow)
        estimates=[q.M.to_numpy()]
        for f in [1,2,3]:
            if meta["scope"]=="J_individual_PA":folder=j/"J1/cv"
            elif meta["scope"] in ["PA","NOW"]:folder=out/("models_cv_now" if isnow else "models_cv")
            else:continue
            y,s,hist,fam=meta["y"],meta["s"],meta["history"],meta["model_family"]
            a=folder/f"{f}_{y}_h1_{s}_{hist}_{fam}.joblib";b=folder/f"{f}_{y}_h1_{s}_none_{fam}.joblib"
            if not a.exists() or not b.exists():continue
            ma=joblib.load(a);mb=joblib.load(b)
            pa=predict(ma,x,meta["kind"]);pb=predict(mb,x,meta["kind"])
            alternative=q.copy();alternative["p_s"]=pb;alternative["p_h"]=pa;alternative["M"]=pa-pb
            write_csv(alternative,out,"training_period_"+meta["series_id"]+f"_fold{f}")
            r=compare_series(q,alternative);r.update(series_id=meta["series_id"],fold=f,comparison="full train versus earlier-only train; same validation anchors",model_h_path=str(a),model_s_path=str(b));records.append(r);estimates.append(pa-pb)
        if len(estimates)>1:
            values=np.stack(estimates)
            qrange=q[KEY+["pitch_number"]].copy();qrange["series_id"]=meta["series_id"]
            qrange["min_across_training_windows"]=values.min(axis=0);qrange["max_across_training_windows"]=values.max(axis=0);qrange["sd_across_training_windows"]=values.std(axis=0)
            qrange["all_training_windows_same_sign"]=np.all(np.sign(values)==np.sign(values[0]),axis=0)
            qrange["is_confidence_interval"]=False;ranges.append(qrange)
        # Player-cluster sensitivity uses target player where identifiable.
        actorcol="pitcher_start" if meta["domain"]=="pitcher_behavior" else "batter_start"
        actor=x[actorcol].astype(str)
        if not isnow and "target_at_bat_number" in q:
            index=vx.set_index(KEY)[actorcol]
            target_index=pd.MultiIndex.from_arrays([q.game_pk,q.target_at_bat_number])
            actor=pd.Series(index.reindex(target_index).to_numpy(),index=q.index).astype(str)
        sens=q.assign(actor=actor.to_numpy());r=paired(sens,meta["primary_metric"],cluster="actor");r.update(series_id=meta["series_id"],cluster="target player; separate sensitivity not two-way estimate");cluster_sensitivity.append(r)
        one=paired(q,meta["primary_metric"],seed=SEED);two=paired(q,meta["primary_metric"],seed=SEED+1)
        bootstrap_checks.append(dict(series_id=meta["series_id"],seed1=SEED,seed2=SEED+1,lo_seed1=one["ci_low"],hi_seed1=one["ci_high"],lo_seed2=two["ci_low"],hi_seed2=two["ci_high"],low_endpoint_change=two["ci_low"]-one["ci_low"],high_endpoint_change=two["ci_high"]-one["ci_high"]))
    write_csv(pd.DataFrame(records),out,"K_training_period_stability")
    if ranges:write_csv(pd.concat(ranges,ignore_index=True),out,"K_training_window_M_ranges_not_CI")
    write_csv(pd.DataFrame(cluster_sensitivity),out,"K_player_cluster_loss_sensitivity")
    write_csv(pd.DataFrame(bootstrap_checks),out,"K_bootstrap_seed_sensitivity")


def conditional_controls(items,j,out,vx,now,allowed):
    rows=[];acfs=[];rng=np.random.default_rng(SEED)
    for meta in items:
        if not meta["canonical"] or meta["h"]!=1 or meta["scope"] not in ["PA","NOW","J_individual_PA"]:continue
        pair=read_pair(meta,allowed);isnow=meta["scope"]=="NOW";x=align_x(now if isnow else vx,pair,isnow)
        hist=HISTORY[meta["history"]];permuted=x.copy();exchangeable=0
        for _,idx in x.groupby(["game_pk","batting_team"]+SETS["S0"],dropna=False,sort=False).groups.items():
            idx=np.asarray(list(idx));exchangeable+=len(idx) if len(idx)>1 else 0
            donor=rng.permutation(idx);permuted.loc[idx,hist]=x.loc[donor,hist].to_numpy()
        changed=~((permuted[hist].eq(x[hist]))|(permuted[hist].isna()&x[hist].isna())).all(axis=1)
        model=joblib.load(meta["model_h_path"]);pred=predict(model,permuted,meta["kind"])
        counter=pair.copy();counter["M"]=pred-counter.p_s
        full=full_axis(meta,vx,now,counter)
        for r in acf(full,meta,source="H_bundle_permuted_within_game_team_exact_S0"):
            r.update(series_id=meta["series_id"],p_value=np.nan,formal_null=False);acfs.append(r)
        rows.append(dict(series_id=meta["series_id"],n=len(x),exchangeable_rows=exchangeable,changed_history_rows=int(changed.sum()),changed_fraction=changed.mean(),mean_abs_M_original=pair.M.abs().mean(),mean_abs_M_permuted=counter.M.abs().mean(),S_preserved=True,game_team_preserved=True,history_overlap_preserved=False,interpretation="conditional sparse descriptive benchmark; H-S dependence and temporal overlap not fully reproduced"))
    write_csv(pd.DataFrame(rows),out,"K_H_permutation_availability")
    write_csv(pd.DataFrame(acfs),out,"K_H_permutation_ACF")


def decision_audit(j,out):
    records=[];columns_=[]
    for partition in ["train","validation"]:
        file=j/f"J2/decision_opportunities_{partition}.csv"
        # Existing J files already contain only allowed partition; IDs preflight first.
        original=load_cache(j/(partition+"_input.joblib"))[0];allowed=set(original.game_pk);preflight_predictions(file,allowed)
        q=read_csv(file,usecols=KEY+["exposure","event_id","old_pitcher","old_pitch_count","old_p_throws","old_role"])
        records.append(dict(partition=partition,observed_PA_rows=len(q),recorded_change=int(q.exposure.eq(1).sum()),recorded_continuation=int(q.exposure.eq(0).sum()),unknown_record=int(q.exposure.isna().sum()),available_relievers_at_decision_known=0,legal_choices_at_decision_established=0,full_decision_risk_set_established=False,M_computed=False,reason="J risk set is observed starts, not verified feasible decisions; active/available bullpen players, substitution constraints/exceptions and injury eligibility not reconstructed"))
        columns_.append(dict(partition=partition,columns=";".join(q.columns),future_outcomes_used=False))
    write_csv(pd.DataFrame(records),out,"K_decision_opportunity_audit")
    write_csv(pd.DataFrame(columns_),out,"K_decision_input_fields")
    # Count supplemental intervention records without creating a false non-event denominator.
    index=json.loads((j/"input_partitions/index.json").read_text());counts=[]
    for src,table in index["tables"].items():
        if not any(n in src for n in ["pinch_hit_runner_supplemented","bunt_supplemented"]):continue
        for partition in ["train","validation"]:
            info=table["files"][partition];path=Path(info["path"])
            if digest(path)!=info["sha256"]:raise ValueError("Supplement seal changed")
            orig=load_cache(j/(partition+"_input.joblib"))[0];preflight_predictions(path,set(orig.game_pk))
            header=pd.read_csv(path,nrows=0).columns;flags=[c for c in ["pinch_hitter_flag","pinch_runner_flag","bunt_attempt_flag","sacrifice_bunt_flag"] if c in header]
            q=read_csv(path,usecols=["game_pk"]+flags)
            counts.append(dict(source=Path(src).name,partition=partition,rows=len(q),**{c:int(q[c].eq(True).sum()) for c in flags},decision_opportunities_established=False))
    write_csv(pd.DataFrame(counts),out,"K_other_decision_availability")


def adoption(out):
    items=registry(out);performance=read_csv(out/"K_performance.csv");points=read_csv(out/"K_point_metrics.csv")
    stability=read_csv(out/"K_model_state_history_stability.csv");periods=read_csv(out/"K_training_period_stability.csv");rows=[]
    for meta in items:
        sid=meta["series_id"];d=performance[performance.series_id.eq(sid)&performance.metric.eq(meta["primary_metric"])].iloc[0]
        worse=d.q_value<.05 and d.ci_low>0;improved=d.q_value<.05 and d.ci_high<0
        alternatives=[m for m in items if m["y"]==meta["y"] and m["h"]==meta["h"] and m["s"]==meta["s"] and m["history"]==meta["history"] and m["scope"]==meta["scope"] and m["model_family"]!=meta["model_family"]]
        both=False;stable=False
        if alternatives:
            other=alternatives[0];a=performance[performance.series_id.eq(other["series_id"])&performance.metric.eq(meta["primary_metric"])].iloc[0]
            both=improved and a.q_value<.05 and a.ci_high<0
            st=stability[stability.reference.eq(sid)&stability.comparison.eq(other["series_id"])]
            stable=len(st)>0 and st.sign_agreement.iloc[0]>=.8 and st.spearman.iloc[0]>=.5
        per=periods[periods.series_id.eq(sid)]
        training_ok=len(per)==3 and per.sign_agreement.ge(.8).all() and per.spearman.ge(.5).all()
        point=points[points.series_id.eq(sid)].set_index("model")
        if meta["kind"] in ["binary","ratio"]:calibration_ok=point.loc["S_H","ece"]<=point.loc["S","ece"] and point.loc["S_H","brier"]<=point.loc["S","brier"]
        else:calibration_ok=point.loc["S_H","rmse"]<=point.loc["S","rmse"] and point.loc["S_H","mae"]<=point.loc["S","mae"]
        sensitivities=performance[performance.y.eq(meta["y"])&performance.h.astype(str).eq(str(meta["h"]))&performance.scope.eq(meta["scope"])&performance.metric.eq(meta["primary_metric"])&performance.s.isin(["S2","S3","NOW"])]
        if meta["scope"]=="PA" and meta["h"]==1 and meta["y"] in NOW:
            sensitivities=pd.concat([sensitivities,performance[performance.y.eq(meta["y"])&performance.scope.eq("NOW")&performance.s.eq("NOW")&performance.metric.eq(meta["primary_metric"])]])
        no_clear_reversal=not ((sensitivities.q_value<.05)&(sensitivities.ci_low>0)).any()
        A=both and stable and training_ok and calibration_ok and no_clear_reversal and meta["h"] in [1,3,5]
        verdict="A" if A else "C" if worse else "B"
        reason="replicated improvement and stability; provisional before final test" if A else "clear loss increase under current specification" if worse else "additional predictive value and/or model-training stability not established; not proof of no relationship"
        rows.append(dict(series_id=sid,canonical=meta["canonical"],domain=meta["domain"],y=meta["y"],h=meta["h"],unit=meta["unit"],scope=meta["scope"],prediction_improvement=improved,both_families_improved=both,model_stability=stable,training_stability=training_ok,calibration_nonworse_point=calibration_ok,no_clear_sensitivity_reversal=no_clear_reversal,verdict=verdict,reason=reason,formal_flow_strength=False))
    rows.append(dict(series_id="decision_M_not_formed",canonical=True,domain="decision",y="pitcher_change_probability",h="decision_now",unit="probability",scope="decision",verdict="C",reason="feasible decision opportunities/available alternatives not established; M withheld, not a measured zero effect",formal_flow_strength=False))
    write_csv(pd.DataFrame(rows),out,"K_indicator_decisions")
