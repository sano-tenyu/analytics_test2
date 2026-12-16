"""Reuse G preprocessing and estimator grid, save all new work under K only."""
import json,time,warnings
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from baseline_models.models import make_model
from baseline_models.design import SETS,SEED,KEY
from .io import write_csv,read_csv
from .design import *
from .data import target
from .evaluation import scores


def pipeline(s,h,family,kind):
    base="S0" if s=="NOW" else s
    model=make_model(dict(feature_set=base,family=family,param=7 if family=="hist" else 1.),"binary" if kind in ["ratio","binary"] else "count")
    if kind=="continuous":
        model.steps[-1]=("estimator",Ridge(alpha=1.) if family=="linear" else HistGradientBoostingRegressor(loss="squared_error",max_iter=80,learning_rate=.08,max_leaf_nodes=7,min_samples_leaf=50,l2_regularization=10,max_bins=64,early_stopping=False,random_state=SEED))
    pre=model["preprocessing"];numeric=next(t for n,t,c in pre.transformers if n=="numeric")
    if s=="NOW":
        category=next(t for n,t,c in pre.transformers if n=="category")
        pre.transformers.append(("current_numeric",clone(numeric),CONTEXT_NUM))
        pre.transformers.append(("current_category",clone(category),CONTEXT_CAT))
    if HISTORY[h]:pre.transformers.append(("history",clone(numeric),HISTORY[h]))
    return model


def columns(s,h):return list(dict.fromkeys((SETS["S0"]+CONTEXT_NUM+CONTEXT_CAT if s=="NOW" else SETS[s])+HISTORY[h]))


def predict(model,x,kind):
    with threadpool_limits(limits=4):a=model.predict_proba(x)[:,1] if kind in ["ratio","binary"] else model.predict(x)
    if not np.isfinite(a).all():raise ValueError("Nonfinite K prediction")
    if kind in ["ratio","binary"] and ((a<0).any() or (a>1).any()):raise ValueError("Invalid probability")
    return a


def fit_one(tx,vx,metric,h,s,hist,family,folder,tag,now=False):
    definition_=definition(metric,"NOW" if now else "PA");kind=definition_["kind"]
    name=f"{tag}_{metric}_h{h}_{s}_{hist}_{family}";folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    predfile=folder/(name+".csv");metafile=folder/(name+".json")
    if predfile.exists() and metafile.exists():return read_csv(predfile),json.loads(metafile.read_text())
    tr,y,w=target(tx,metric,h);va,yv,wv=target(vx,metric,h)
    if len(tr)<100 or len(va)<20:raise ValueError(f"Insufficient cohort: {name}")
    model=pipeline(s,hist,family,kind);cols=columns(s,hist);start=time.monotonic()
    with warnings.catch_warnings(record=True) as caught,threadpool_limits(limits=4):
        warnings.simplefilter("always",ConvergenceWarning)
        if kind=="ratio":
            x=pd.concat([tr[cols],tr[cols]],ignore_index=True);weights=np.r_[y.to_numpy()*w.to_numpy(),(1-y.to_numpy())*w.to_numpy()]
            model.fit(x,np.repeat([1,0],len(tr)),estimator__sample_weight=weights)
        else:model.fit(tr[cols],y,estimator__sample_weight=w)
        pred=predict(model,va[cols],kind)
    keys=KEY+(["pitch_number"] if now else [])
    frame=va[keys+["game_date","J_partition"]].copy().reset_index(drop=True)
    if not now:frame["pitch_number"]=0
    frame["target_at_bat_number"]=va[f"K_{metric}_{h}_target"].to_numpy()
    frame["y_true"]=yv.to_numpy();frame["den"]=wv.to_numpy();frame["prediction"]=pred
    record=dict(name=name,h=h,s=s,history=hist,model_family=family,fold=tag,n_train=len(tr),n_validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique(),fit_max_date=tr.game_date.max(),target_min_date=va.game_date.min(),features=cols,seconds=time.monotonic()-start,convergence_warnings=sum(isinstance(z.message,ConvergenceWarning) for z in caught),**definition_,**scores(yv,pred,wv,kind))
    write_csv(frame,folder,name);joblib.dump(model,folder/(name+".joblib"),compress=1);metafile.write_text(json.dumps(record,indent=2,default=lambda v:v.item() if hasattr(v,"item") else str(v)))
    print('FIT',name,len(tr),len(va),round(record[definition_["primary_metric"]],6),flush=True)
    return frame,record
