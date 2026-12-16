"""G/H estimators, fixed-origin targets, training-only model-family choice."""
import json,time,warnings
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from baseline_models.models import make_model,predict
from baseline_models.design import SETS,KEY,SEED
from baseline_models.data import forward_folds,digest
from baseline_models.evaluation import scores
from history_models.data import prepare_fold
from history_models.modeling import paired_summary,row_losses
from model_comparison.io import write_csv,read_csv
from exploration.comparison import cluster_interval
from .data import save_cache,load_cache
from .design import HISTORY,OUTCOMES
from .temporal import add_axes,future_pointers,labels,assert_d2
from .evaluation import correct


def estimator(s,h,family,kind):
    model=make_model(dict(feature_set=s,family=family,param=7 if family=="hist" else 1.),kind)
    if HISTORY[h]:
        pre=model["preprocessing"];numeric=next(t for n,t,c in pre.transformers if n=="numeric")
        pre.transformers.append(("history",clone(numeric),HISTORY[h]))
    return model


def fit_one(tx,vx,yname,horizon,s,h,family,folder,fold):
    name=f"{fold}_{yname}_h{horizon}_{s}_{h}_{family}"
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    file=folder/(name+".csv");meta=folder/(name+".json")
    if file.is_file() and meta.is_file():
        cached=read_csv(file)
        for c in list(cached):
            if c.endswith(".1") and c[:-2] in cached:
                if not cached[c].equals(cached[c[:-2]]):raise ValueError("Conflicting duplicate metadata column")
                cached=cached.drop(columns=c);write_csv(cached,folder,name)
        return cached,json.loads(meta.read_text())
    col=f"J_Y_{yname}_{horizon}";kind=OUTCOMES[yname]["kind"]
    tr=tx[tx.J_anchor & tx[col].notna()];va=vx[vx.J_anchor & vx[col].notna()]
    cols=SETS[s]+HISTORY[h]
    if tr.empty or va.empty:raise ValueError("Empty J1 cohort")
    model=estimator(s,h,family,kind);start=time.monotonic()
    with warnings.catch_warnings(record=True) as caught,threadpool_limits(limits=4):
        warnings.simplefilter("always",ConvergenceWarning)
        model.fit(tr[cols],tr[col]);pred=predict(model,va[cols],kind)
    frame=va[list(dict.fromkeys(KEY+["game_date", "J_partition",f"J_target_{horizon}",f"J_samehalf_{horizon}",f"J_samepitcher_{horizon}","J_target_10"]))].copy()
    frame["y_true"]=va[col].to_numpy();frame["prediction_s_plus_h"]=pred
    frame["dummy_prediction"]=tr[col].mean();frame["prediction_reference_time"]="origin_PA_before_first_observation"
    metric=scores(frame.y_true,pred,kind)
    record=dict(y=yname,h=horizon,s=s,history=h,family=family,fold=str(fold),n_train=len(tr),n_validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique(),seconds=time.monotonic()-start,convergence_warnings=sum(isinstance(w.message,ConvergenceWarning) for w in caught),**metric)
    write_csv(frame,folder,name)
    joblib.dump(model,folder/(name+".joblib"),compress=1)
    meta.write_text(json.dumps(record,indent=2,default=float))
    print("FIT",name,len(tr),len(va),round(record[OUTCOMES[yname]["metric"]],6),flush=True)
    return frame,record


def augment(p):
    p=add_axes(p);ptr=future_pointers(p);assert_d2(p,ptr);ys=labels(p,ptr)
    for h,d in ys.items():
        for y in OUTCOMES:p[f"J_Y_{y}_{h}"]=d[y]
        p[f"J_target_{h}"]=d.target_at_bat_number
        p[f"J_samehalf_{h}"]=d.same_half
        p[f"J_samepitcher_{h}"]=d.same_pitcher_stint
    return p,ys


def comparison(a,b,y,h,s,hist,family,subset="all"):
    a=a.reset_index(drop=True);b=b.reset_index(drop=True)
    cols=KEY+["y_true"]
    if not np.array_equal(a[cols].to_numpy(),b[cols].to_numpy()):raise ValueError("Unpaired J predictions")
    d=a.assign(prediction_s_only=b.prediction_s_plus_h)
    if subset=="common_h10":d=d[d.J_common_label10.eq(True)] if "J_common_label10" in d else d[d.J_target_10.notna()]
    if subset=="same_half":d=d[d[f"J_samehalf_{h}"].eq(True)]
    if subset=="same_pitcher":d=d[d[f"J_samepitcher_{h}"].eq(True)]
    if d.empty:return []
    kind=OUTCOMES[y]["kind"];rows=[]
    for r in paired_summary(d,kind,seed=SEED,reps=300):
        loss=row_losses(d.y_true,d.prediction_s_plus_h,kind,r["metric"])-row_losses(d.y_true,d.prediction_s_only,kind,r["metric"])
        influence=(loss-loss.mean())/len(loss)
        ci=cluster_interval(influence,d.game_pk,float(loss.mean()))
        rows.append(dict(y=y,h=h,s=s,history=hist,model=family,subset=subset,n=len(d),games=d.game_pk.nunique(),**r,p_value=ci["p_value"],status="estimated",family=("main" if h<=5 else "long") if s=="S0" and subset=="all" else s+"_"+subset))
    return rows


def run(source,train,raw,out):
    out=Path(out);d=out/"J1";d.mkdir(exist_ok=True)
    train,yt=augment(train)
    folds=forward_folds(source.split);prepared=[]
    for f in [1,2,3]:
        vg=set(folds.loc[folds.g_fold.eq(f),"game_pk"])
        min_date=folds.loc[folds.g_fold.eq(f),"game_date"].min()
        tr=train[train.game_date.lt(min_date)].copy();va=train[train.game_pk.isin(vg)].copy()
        cached=d/f"prepared_fold{f}.joblib"
        if cached.exists() and (d/f"metric_provenance_fold{f}.csv").exists():tx,vx=load_cache(cached)
        else:
            tx,vx,mapper,prov=prepare_fold(tr,va);save_cache((tx,vx),cached)
            write_csv(pd.DataFrame(prov),d,f"metric_provenance_fold{f}")
        if set(tx.game_pk)&set(vx.game_pk) or tx.game_date.max()>=vx.game_date.min():raise ValueError("CV leakage")
        prepared.append((f,tx,vx))
    cv=[];selection={}
    choice=d/"training_family_selection.json"
    if choice.exists():selection=json.loads(choice.read_text())
    else:
        for y,definition in OUTCOMES.items():
            means={}
            for fam in ["linear","hist"]:
                vals=[]
                for f,tx,vx in prepared:
                    _,r=fit_one(tx,vx,y,1,"S0","none",fam,d/"cv",f);cv.append(r);vals.append(r[definition["metric"]])
                means[fam]=float(np.mean(vals))
            tolerance=.005 if definition["kind"]=="count" else .001
            selection[y]="linear" if means["linear"]<=min(means.values())+tolerance else "hist"
            selection[y+"_scores"]=means
        choice.write_text(json.dumps(selection,indent=2))
    # Every h1-5 H model gets the same forward-fold audit; selection is already sealed.
    for y in OUTCOMES:
        for h in range(1,6):
            for hist in HISTORY:
                for f,tx,vx in prepared:
                    _,r=fit_one(tx,vx,y,h,"S0",hist,selection[y],d/"cv",f);cv.append(r)
    write_csv(pd.DataFrame(cv).drop_duplicates(["y","h","s","history","family","fold"]),d,"training_cv_metrics")
    # No validation payload was opened before the choice was persisted.
    source.validation_open=True
    cache=out/"validation_input.joblib"
    if cache.exists():validation,vraw,vs=load_cache(cache)
    else:
        validation,vraw=source.load_partition("validation");save_cache((validation,vraw,source),cache)
    validation,yv=augment(validation)
    fcache=d/"prepared_final.joblib"
    if fcache.exists():tx,vx=load_cache(fcache)
    else:
        tx,vx,mapper,prov=prepare_fold(train,validation);save_cache((tx,vx),fcache);write_csv(pd.DataFrame(prov),d,"metric_provenance_final")
    available=[]
    for partition,p,ys in [("train",train,yt),("validation",validation,yv)]:
        for h,lab in ys.items():
            a=lab[lab.J_anchor]
            for y in OUTCOMES:available.append(dict(partition=partition,h=h,y=y,anchors=len(a),observed=int(a.observed.sum()),usable=int(a[y].notna().sum()),observed_rate=a.observed.mean(),usable_rate=a[y].notna().mean(),same_half=int(a.same_half.eq(True).sum()),same_pitcher=int(a.same_pitcher_stint.eq(True).sum())))
        write_csv(pd.concat(ys.values(),ignore_index=True),d,f"individual_future_PA_{partition}")
        write_csv(p.loc[p.J_anchor,KEY+["game_date","J_team_seq","J_defense_seq","J_half_seq","J_batter_seq","J_stint_seq"]],d,f"anchors_{partition}")
    write_csv(pd.DataFrame(available),d,"horizon_observation_rates")
    metrics=[];comparisons=[]
    for y in OUTCOMES:
        for h in range(1,11):
            b,record=fit_one(tx,vx,y,h,"S0","none",selection[y],d/"final","validation");metrics.append(record)
            for hist in ["H4","attack","pitcher"]:
                a,r=fit_one(tx,vx,y,h,"S0",hist,selection[y],d/"final","validation");metrics.append(r)
                common=vx[[f"J_Y_{y}_{j}" for j in range(1,11)]].notna().all(axis=1)
                lookup=pd.Series(common.to_numpy(),index=pd.MultiIndex.from_frame(vx[KEY]))
                for frame in [a,b]:frame["J_common_label10"]=lookup.reindex(pd.MultiIndex.from_frame(frame[KEY])).to_numpy()
                for subset in ["all","common_h10","same_half"]+(["same_pitcher"] if y=="strikeout" else []):comparisons+=comparison(a,b,y,h,"S0",hist,selection[y],subset)
        # sensitivity is prespecified, not chosen by validation results.
    for y in ["reach","score"]:
        for h in [1,3,5]:
            for s in ["S2","S3"]:
                b,r=fit_one(tx,vx,y,h,s,"none",selection[y],d/"final","validation");metrics.append(r)
                a,r=fit_one(tx,vx,y,h,s,"H4",selection[y],d/"final","validation");metrics.append(r)
                comparisons+=comparison(a,b,y,h,s,"H4",selection[y])
    write_csv(pd.DataFrame(metrics),d,"performance_metrics")
    c=pd.DataFrame(comparisons);primary_metric=c.apply(lambda r:r.metric==OUTCOMES[r.y]["metric"],axis=1)
    c.loc[~primary_metric,"family"]=c.loc[~primary_metric,"family"]+"_secondary_metric"
    write_csv(correct(c),d,"paired_comparisons")
    return validation,vraw
