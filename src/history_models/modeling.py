"""Use G estimator parameters and add H transformers to the same pipeline."""
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.exceptions import ConvergenceWarning

from baseline_models.models import make_model, predict
from baseline_models.evaluation import scores
from baseline_models.design import KEY, SEED
from .design import VERSION, HSETS, Y_SPECS, features


def pipeline(spec, kind):
    model = make_model(dict(feature_set=spec["s"], family=spec["family"], param=spec["param"]), "binary" if kind=="ratio" else kind)
    columns = HSETS[spec["h"]]
    if columns:
        pre = model["preprocessing"]
        numeric = next(t for name,t,_ in pre.transformers if name == "numeric")
        pre.transformers.append(("history",clone(numeric),columns))
    return model


def target_values(p, definition):
    if definition["kind"] == "ratio":
        return p.Y_chases / p.Y_out_zone
    return p[definition["column"]]


def evaluate(y, p, kind, trials=None):
    if kind != "ratio":
        return scores(y, p, kind)
    y,p,n = np.asarray(y),np.clip(np.asarray(p),1e-12,1-1e-12),np.asarray(trials)
    return dict(log_loss=np.average(-y*np.log(p)-(1-y)*np.log1p(-p),weights=n),
                brier=np.average(y*(1-p)**2+(1-y)*p**2,weights=n),
                mean_prediction=np.average(p,weights=n),mean_observed=np.average(y,weights=n))


def row_losses(y, p, kind, metric):
    y,p = np.asarray(y),np.asarray(p)
    if metric == "mae":
        return abs(y-p)
    if metric == "brier":
        return y*(1-p)**2+(1-y)*p**2 if kind=="ratio" else (y-p)**2
    p = np.clip(p,1e-12,1-1e-12)
    return -y*np.log(p)-(1-y)*np.log1p(-p)


def paired_summary(frame, kind, seed=SEED, reps=300):
    names = ["mae"] if kind=="count" else ["log_loss","brier"]
    rows = []
    _, group = np.unique(frame.game_pk,return_inverse=True)
    games = group.max()+1
    weights = frame.trials.to_numpy() if kind=="ratio" else np.ones(len(frame))
    base = np.bincount(group,weights=weights)
    rng = np.random.default_rng(seed)
    draw = rng.integers(games,size=(reps,games)) if reps else None
    for m in names:
        a = row_losses(frame.y_true,frame.prediction_s_only,kind,m)
        b = row_losses(frame.y_true,frame.prediction_s_plus_h,kind,m)
        difference = b-a
        d = np.bincount(group,weights=weights*difference)
        samples = d[draw].sum(axis=1) / base[draw].sum(axis=1) if reps else [np.nan]
        lo,hi = np.quantile(samples,[.025,.975])
        rows.append(dict(metric=m,s_loss=np.average(a,weights=weights),
                         h_loss=np.average(b,weights=weights),difference=np.average(difference,weights=weights),ci_low=lo,ci_high=hi))
    return rows


def train_and_predict(train, target, name, spec, fold, split):
    definition = Y_SPECS[name]
    kind = definition["kind"]
    cols = features(spec)
    model = pipeline(spec,kind)
    y = target_values(train,definition)
    w = train.Y_out_zone.to_numpy() if kind == "ratio" else None
    start = time.monotonic()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always",ConvergenceWarning)
        if kind == "ratio":
            # Two weighted binomial outcomes per PA; weight is actual out-of-zone opportunities.
            x = pd.concat([train[cols],train[cols]],ignore_index=True)
            a = train.Y_chases.to_numpy()
            model.fit(x,np.repeat([1,0],len(train)),estimator__sample_weight=np.r_[a,w-a])
        else:
            model.fit(train[cols],y)
        pred = predict(model,target[cols],"binary" if kind=="ratio" else kind)
    obs = target_values(target,definition)
    trials = target.Y_out_zone.to_numpy() if kind=="ratio" else np.ones(len(target),dtype=int)
    frame = target[KEY + ["game_date"]].copy()
    frame["analysis_anchor_id"] = frame.game_pk.astype(str)+"/"+frame.at_bat_number.astype(str)
    frame["prediction_id"] = name + "/" + spec["model_id"] + "/" + frame.analysis_anchor_id
    frame["dataset_split"],frame["cv_fold"],frame["y_name"] = split,fold,name
    frame["y_definition_version"] = "D2_E2_interval_v1" if not name.startswith("F") else "D2_E2_behavior_v1"
    frame["y_true"],frame["prediction_s_plus_h"],frame["trials"] = obs.to_numpy(),pred,trials
    frame["prediction_baseline"] = float(np.average(y,weights=w))
    frame["model_name"],frame["feature_set_s"],frame["feature_set_h"] = spec["model_id"],spec["s"],spec["h"]
    frame["model_version"],frame["comparison_sample_flag"] = VERSION,spec["cohort"]
    frame["eligible_flag"], frame["prediction_reference_time"] = True,"before_first_observation_current_PA"
    missing = target[HSETS[spec["h"]]].isna().sum(axis=1)
    frame["history_quality_flag"] = np.where(missing.eq(0),"complete","missing_indicators")
    result = dict(y_name=name,**spec,fold=fold,dataset_split=split,n_train=len(train),n=len(target),games=target.game_pk.nunique(),
                  seconds=time.monotonic()-start,convergence_warnings=sum(isinstance(w.message,ConvergenceWarning) for w in caught),
                  **evaluate(obs,pred,kind,trials))
    return model, frame, result


def attach_pair(candidate, baseline):
    keys = KEY + ["y_name","y_definition_version","cv_fold","dataset_split","comparison_sample_flag"]
    left = candidate.reset_index(drop=True)
    right = baseline.reset_index(drop=True)
    if not left[keys].equals(right[keys]) or not np.array_equal(left.y_true,right.y_true) or not np.array_equal(left.trials,right.trials):
        raise ValueError("Unequal keys, targets, cohorts or folds in paired comparison")
    return left.assign(prediction_s_only=right.prediction_s_plus_h, s_only_model=right.model_name)
