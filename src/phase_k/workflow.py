"""Training choice is fixed before new validation predictions; resumable K-only output."""
import json,shutil
from pathlib import Path
import numpy as np
import pandas as pd
from phase_j.data import load_cache
from baseline_models.design import KEY
from baseline_models.data import digest
from .io import write_csv,read_csv
from model_comparison.analysis import preflight_predictions
from .data import training_inputs,validation_inputs,attach_targets
from .design import *
from .modeling import fit_one,predict,columns


def training(j,out):
    train,raw,now=training_inputs(j,out);rows=[];selection={}
    for f in [1,2,3]:
        tx,vx=load_cache(j/f"J1/prepared_fold{f}.joblib")
        if set(tx.game_pk)&set(vx.game_pk) or tx.game_date.max()>=vx.game_date.min():raise ValueError("Forward split violation")
        tx,vx=attach_targets(tx,train),attach_targets(vx,train)
        for m in PRIMARY:
            for family in ["linear","hist"]:
                for hist in ["none","H7"]:
                    _,record=fit_one(tx,vx,m,1,"S0",hist,family,out/"models_cv",str(f));record["scope"]="PA";rows.append(record)
        ntx=now[now.game_pk.isin(tx.game_pk)];nvx=now[now.game_pk.isin(vx.game_pk)]
        for m in NOW:
            for state in ["S0","NOW"]:
                for family in ["linear","hist"]:
                    for hist in ["none","H7"]:
                        _,record=fit_one(ntx,nvx,m,1,state,hist,family,out/"models_cv_now",str(f),now=True);record["scope"]="NOW_"+state;rows.append(record)
    table=pd.DataFrame(rows);write_csv(table,out,"training_cv_metrics")
    for (scope,m),q in table.groupby(["scope","y"]):
        metric="log_loss" if m in BINARY else "rmse"
        v=q[q.history.eq("none")].groupby("model_family")[metric].mean()
        tol=.001 if m in BINARY else .01
        selected="linear" if v["linear"]<=v.min()+tol else "hist"
        selection[scope+":"+m]=dict(family=selected,metric=metric,fold_mean=v.to_dict(),tolerance=tol)
    (out/"training_selection.json").write_text(json.dumps(selection,indent=2))
    return selection


def store_pair(a,b,meta,out):
    meta=dict(meta);meta.setdefault("view","pitching player" if meta["domain"]=="pitcher_behavior" else "batting team")
    meta.setdefault("positive_meaning","increased expectation of Y, not necessarily favorable")
    if meta.get("n_train") is None and meta["scope"].startswith("I"):
        base=out.parent
        if meta["scope"]=="I_existing" and meta["s"] in ["S2","S3"]:
            old=read_csv(base/"phase_i_existing_model_comparison_20261211/i_auxiliary_model_registry.csv")
            old=old[old.y_name.eq(meta["y"])&old.s.eq(meta["s"])]
        else:
            old=read_csv(base/"history_model_repair_20261211_r2/h_model_registry.csv")
            old=old[old.y_name.eq(meta["y"])&old.s.eq(meta["s"])&old.h.eq(meta["history"])&old.family.eq(meta["model_family"])&old.cohort.eq("common")&old.model_id.str.endswith("_base")]
        if old.empty:raise ValueError("Missing inherited training cohort metadata")
        meta["n_train"]=int(old.n_train.iloc[0])
    a=a.reset_index(drop=True);b=b.reset_index(drop=True)
    keys=KEY+(["pitch_number"] if "pitch_number" in a and "pitch_number" in b else [])
    if not np.array_equal(a[keys].to_numpy(),b[keys].to_numpy()) or not np.array_equal(a.y_true.to_numpy(),b.y_true.to_numpy()) or not np.array_equal(a.den.to_numpy(),b.den.to_numpy()):raise ValueError("K pair keys, Y or denominators differ")
    q=a[keys+["game_date","y_true","den"]].copy()
    if "pitch_number" not in q:q["pitch_number"]=0
    if "target_at_bat_number" in a:q["target_at_bat_number"]=a.target_at_bat_number
    q["p_s"]=b.prediction.to_numpy();q["p_h"]=a.prediction.to_numpy();q["M"]=q.p_h-q.p_s
    folder=out/"pairs";folder.mkdir(exist_ok=True)
    write_csv(q,folder,meta["series_id"])
    meta=dict(meta,path=str(folder/(meta["series_id"]+".csv")),n=len(q),games=q.game_pk.nunique(),M_definition="prediction_S_plus_H minus prediction_S",pair_sha256=digest(folder/(meta["series_id"]+".csv")),final_test_Y_parsed=0)
    (folder/(meta["series_id"]+".json")).write_text(json.dumps(meta,indent=2,default=str))
    return q


def fit_pair(tx,vx,m,h,s,hist,family,out,scope="PA",primary=False,canonical=False):
    now=scope=="NOW";folder=out/("models_now" if now else "models")
    b,rb=fit_one(tx,vx,m,h,s,"none",family,folder,"validation",now)
    a,ra=fit_one(tx,vx,m,h,s,hist,family,folder,"validation",now)
    meta=dict(**definition(m,"NOW" if now else "PA"),h=h,s=s,history=hist,model_family=family,scope=scope,primary=primary,canonical=canonical,origin="K_new",model_h_path=str(folder/(ra["name"]+".joblib")),model_s_path=str(folder/(rb["name"]+".joblib")),n_train=ra["n_train"],series_id=f"K_{scope}_{m}_h{h}_{s}_{hist}_{family}")
    return store_pair(a,b,meta,out)


def new_predictions(j,out):
    if not (out/"training_selection.json").exists():raise ValueError("Training selection required")
    choice=json.loads((out/"training_selection.json").read_text())
    train,_,nowtr=training_inputs(j,out);validation,_,nowva=validation_inputs(j,out)
    tx,vx=load_cache(j/"J1/prepared_final.joblib");tx,vx=attach_targets(tx,train),attach_targets(vx,validation)
    for m in PRIMARY:
        family=choice["PA:"+m]["family"]
        for h in range(1,11):
            fit_pair(tx,vx,m,h,"S0","H7",family,out,primary=h<=5,canonical=True)
            if h in [1,3,5]:
                fit_pair(tx,vx,m,h,"S0","H7","hist" if family=="linear" else "linear",out)
                for s in ["S2","S3"]:fit_pair(tx,vx,m,h,s,"H7",family,out)
                fit_pair(tx,vx,m,h,"S0","H4",family,out)
    for m in AUXILIARY:
        for family in ["linear","hist"]:fit_pair(tx,vx,m,1,"S0","H7",family,out)
    for m in NOW:
        for s in ["S0","NOW"]:
            selected=choice["NOW_"+s+":"+m]["family"]
            for family in ["linear","hist"]:fit_pair(nowtr,nowva,m,1,s,"H7",family,out,"NOW",primary=True,canonical=(s=="NOW" and family==selected))
    # Observation probability and conditional opportunity availability are explicit.
    rows=[]
    for partition,frame in [("train",train),("validation",validation)]:
        for m in PRIMARY+AUXILIARY:
            for h in range(1,11) if m in PRIMARY else [1]:
                selected=frame.J_anchor
                rows.append(dict(partition=partition,y=m,h=h,anchors=int(selected.sum()),future_PA_observed=int(frame.loc[selected,f"K_{m}_{h}_target"].notna().sum()),outcome_opportunity_observed=int(frame.loc[selected,f"K_{m}_{h}_den"].gt(0).sum())))
    write_csv(pd.DataFrame(rows),out,"behavior_observation_rates")


def import_j(j,out,split):
    allowed=set(split.loc[split.dataset_split.eq("validation"),"game_pk"])
    chosen=json.loads((j/"J1/training_family_selection.json").read_text())
    for file in sorted((j/"J1/final").glob("*.json")):
        meta=json.loads(file.read_text());predfile=file.with_suffix(".csv")
        preflight_predictions(predfile,allowed);a=read_csv(predfile)
        y,h,s,hist,fam=meta["y"],meta["h"],meta["s"],meta["history"],meta["family"]
        if hist=="none":continue
        base=predfile.with_name(f"validation_{y}_h{h}_{s}_none_{fam}.csv");preflight_predictions(base,allowed);b=read_csv(base)
        a=a.rename(columns={"prediction_s_plus_h":"prediction",f"J_target_{h}":"target_at_bat_number"}).assign(den=1.);b=b.rename(columns={"prediction_s_plus_h":"prediction"}).assign(den=1.)
        d=dict(y=y,h=h,s=s,history=hist,model_family=fam,scope="J_individual_PA",domain=DOMAIN[y],kind=J_OUTCOMES[y]["kind"],unit="expected_runs" if y=="runs" else "probability",axis="team",reference_time="before_origin_PA",target="individual completed future PA; h1=current",primary_metric=J_OUTCOMES[y]["metric"],primary=s=="S0" and h<=5,canonical=s=="S0" and hist=="H4" and fam==chosen[y],origin="J_reused",model_h_path=str(file.with_suffix(".joblib")),model_s_path=str(base.with_suffix(".joblib")),n_train=meta["n_train"],series_id=f"J_{y}_h{h}_{s}_{hist}_{fam}")
        store_pair(a,b,d,out)


def supplement_scores(j,out):
    # Existing J fitting function writes solely to the provided new K folder.
    from phase_j.modeling import fit_one as jfit
    from phase_j.design import OUTCOMES
    tx,vx=load_cache(j/"J1/prepared_final.joblib")
    choice=json.loads((j/"J1/training_family_selection.json").read_text())
    folder=out/"models_score_sensitivity";folder.mkdir(exist_ok=True)
    for y in OUTCOMES:
        for h in [1,3,5]:
            specs=[("S0","hist" if choice[y]=="linear" else "linear")]
            if y in ["strikeout","runs"]:specs += [(s,choice[y]) for s in ["S2","S3"]]
            for s,fam in specs:
                b,rb=jfit(tx,vx,y,h,s,"none",fam,folder,"validation");a,ra=jfit(tx,vx,y,h,s,"H4",fam,folder,"validation")
                a=a.rename(columns={"prediction_s_plus_h":"prediction",f"J_target_{h}":"target_at_bat_number"}).assign(den=1.);b=b.rename(columns={"prediction_s_plus_h":"prediction"}).assign(den=1.)
                meta=dict(y=y,h=h,s=s,history="H4",model_family=fam,scope="J_individual_PA",domain=DOMAIN[y],kind=OUTCOMES[y]["kind"],unit="expected_runs" if y=="runs" else "probability",axis="team",reference_time="before_origin_PA",target="individual completed future PA; h1=current",primary_metric=OUTCOMES[y]["metric"],primary=False,canonical=False,origin="K_new_J_function",model_h_path=str(folder/f"validation_{y}_h{h}_{s}_H4_{fam}.joblib"),model_s_path=str(folder/f"validation_{y}_h{h}_{s}_none_{fam}.joblib"),n_train=ra["n_train"],series_id=f"J_{y}_h{h}_{s}_H4_{fam}")
                store_pair(a,b,meta,out)


def import_i(i,h2,out,split):
    allowed=set(split.loc[split.dataset_split.eq("validation"),"game_pk"])
    file=i/"i_provisional_M_validation.csv";preflight_predictions(file,allowed);a=read_csv(file)
    for y,g in a.groupby("y_name"):
        from baseline_models.design import OUTCOMES
        d=OUTCOMES[y];g=g.rename(columns={"prediction_s_plus_h":"prediction"}).assign(den=g.trials)
        b=g.copy();b.prediction=g.prediction_s_only
        meta=dict(y=y,h=I_HORIZONS[y],s=g.feature_set_s.iloc[0],history=g.feature_set_h.iloc[0],model_family="linear" if y=="Y1" else "hist",scope="I_existing",domain="reach" if y=="Y1" else "score",kind=d["kind"],unit="expected_runs" if y=="Y3" else "probability",axis="team",reference_time="before_origin_PA",target=d["definition"],primary_metric="mae" if d["kind"]=="count" else "log_loss",primary=False,canonical=True,origin="I_reused",model_h_path="see I/H2 model registry",model_s_path="see I/H2 model registry",n_train=None,series_id="I_"+y)
        store_pair(g,b,meta,out)
    for y in ["Y2","Y4"]:
        for state in ["S2","S3"]:
            source=i/f"i_aux_predictions_{y}_{state}_H4.csv";preflight_predictions(source,allowed);g=read_csv(source)
            aa=g.rename(columns={"prediction_s_plus_h":"prediction"}).assign(den=g.trials);bb=aa.copy();bb.prediction=g.prediction_s_only
            meta=dict(y=y,h=I_HORIZONS[y],s=state,history="H4",model_family="hist",scope="I_existing",domain="score",kind="binary",unit="probability",axis="team",reference_time="before_origin_PA",target="I cumulative Y2 or remaining-half Y4",primary_metric="log_loss",primary=False,canonical=False,origin="I_aux_reused",model_h_path="see I auxiliary registry",model_s_path="see I auxiliary registry",n_train=None,series_id=f"I_aux_{y}_{state}")
            store_pair(aa,bb,meta,out)
    # H1-H7 comparisons retain the original cumulative outcome and common cohort.
    file=h2/"h_predictions_validation.csv";preflight_predictions(file,allowed)
    parts=[]
    for chunk in pd.read_csv(file,chunksize=100000,float_precision="round_trip"):
        choose=chunk.y_name.isin(["Y2","Y4"])&chunk.feature_set_s.eq("S0")&chunk.comparison_sample_flag.eq("common")
        choose &= chunk.model_name.str.endswith(("_linear_base","_hist_base"))
        choose &= chunk.feature_set_h.isin(["H"+str(n) for n in range(1,8)])
        parts.append(chunk[choose])
    a=pd.concat(parts,ignore_index=True)
    from .analysis import align_x
    from .modeling import predict
    import joblib
    j=out.parent/"phase_j_temporal_intervention_behavior_20261216"
    _,vx=load_cache(j/"J1/prepared_final.joblib")
    for (y,model),g in a.groupby(["y_name","model_name"]):
        meta=dict(y=y,h=I_HORIZONS[y],s="S0",history=g.feature_set_h.iloc[0],model_family="linear" if "_linear_" in model else "hist",scope="I_H_sets",domain="score",kind="binary",unit="probability",axis="team",reference_time="before_origin_PA",target="I cumulative Y2 or remaining-half Y4",primary_metric="log_loss",primary=False,canonical=False,origin="H2_reused",model_h_path=str(h2/"models"/(y+"_"+model+".joblib")),model_s_path="H2 paired original baseline",n_train=None,series_id="Igrid_"+y+"_"+model)
        aa=g.rename(columns={"prediction_s_plus_h":"prediction"}).assign(den=g.trials);bb=aa.copy();bb.prediction=g.prediction_s_only
        model_h=Path(meta["model_h_path"]);model_s=model_h.with_name(model_h.name.replace("_"+meta["history"]+"_","_H0_"))
        x=align_x(vx,aa.reset_index(drop=True));mh=joblib.load(model_h);ms=joblib.load(model_s)
        def replay(bundle):
            if not isinstance(bundle,dict):return predict(bundle,x,"binary")
            from history_models.data import apply_re_history
            ref=bundle["mapper"].transform(vx)
            if bundle.get("need_fold_RE24"):ref=apply_re_history(ref,{None:bundle["mapper"]})
            replay_x=align_x(ref,aa.reset_index(drop=True))
            return predict(bundle["pipeline"],replay_x[bundle["features"]],"binary")
        ph=replay(mh);ps=replay(ms)
        replay_error=max(float(np.max(abs(ph-aa.prediction.to_numpy()))),float(np.max(abs(ps-bb.prediction.to_numpy()))))
        if replay_error>1e-9:raise ValueError("H2 grid replay differs from preserved prediction/cohort")
        aa=aa.reset_index(drop=True);bb=bb.reset_index(drop=True);aa.prediction=ph;bb.prediction=ps
        meta.update(origin="H2_frozen_models_replayed_at_17_digits",model_s_path=str(model_s),source_prediction_max_replay_error=replay_error)
        store_pair(aa,bb,meta,out)
