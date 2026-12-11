"""Read existing predictions, verify pairing, calculate losses and descriptive M."""
from pathlib import Path
import csv
import json
import numpy as np
import pandas as pd
from baseline_models.safe_input import game_id
from baseline_models.design import KEY,OUTCOMES,SEED
from baseline_models.evaluation import scores,calibration
from history_models.modeling import paired_summary,row_losses,attach_pair
from .design import ZERO_ATOL,BOOTSTRAP_REPS,sign_category,decision,METRICS


def preflight_predictions(path,allowed_games):
    """IDs are checked before the general parser is allowed to decode Y values."""
    count=0
    with Path(path).open("rb") as f:
        header=next(csv.reader([f.readline().decode("utf-8-sig")]))
        column=header.index("game_pk")
        for record in f:
            if game_id(record,column) not in allowed_games:
                raise ValueError("Unauthorized game in prediction file; Y parser blocked")
            count+=1
    return count


def read_selected(path,selected,partition,allowed_games):
    source_rows=preflight_predictions(path,allowed_games)
    chunks=[]
    expected={y:v["selected"]["model_id"] for y,v in selected.items()}
    for q in pd.read_csv(path,chunksize=100000):
        if not q.dataset_split.eq(partition).all():raise ValueError("Wrong prediction partition")
        chunks.append(q[q.y_name.map(expected).eq(q.model_name)].copy())
    p=pd.concat(chunks,ignore_index=True)
    validate_predictions(p,partition,allowed_games)
    return p,source_rows


def validate_predictions(p,partition,allowed_games):
    if partition not in ("train_oof","validation"):raise ValueError("Test predictions forbidden")
    if not set(p.game_pk)<=set(allowed_games):raise ValueError("Unknown or test prediction IDs")
    if p.duplicated(KEY+["y_name"]).any():raise ValueError("Duplicate prediction PA")
    if not p.dataset_split.eq(partition).all():raise ValueError("Partition mismatch")
    if (partition=="validation" and not p.cv_fold.eq(-2).all()) or (partition=="train_oof" and not p.cv_fold.isin([1,2,3]).all()):raise ValueError("Wrong forward fold")
    if not p.prediction_reference_time.eq("before_first_observation_current_PA").all():raise ValueError("Prediction time mismatch")
    if not np.isfinite(p[["prediction_s_only","prediction_s_plus_h","y_true"]].to_numpy()).all():raise ValueError("Missing/nonfinite paired predictions")
    binary=p.y_name.map(lambda y:OUTCOMES[y]["kind"]=="binary")
    if not p.loc[binary,["prediction_s_only","prediction_s_plus_h"]].ge(0).all().all() or not p.loc[binary,["prediction_s_only","prediction_s_plus_h"]].le(1).all().all():raise ValueError("Invalid probabilities")
    if not p[["prediction_s_only","prediction_s_plus_h"]].ge(0).all().all():raise ValueError("Negative count predictions")
    if not p.y_definition_version.eq("D2_E2_interval_v1").all():raise ValueError("Changed Y definition")
    return True


def check_paired_cache(p,baseline):
    checked=attach_pair(p,baseline)
    if not np.allclose(checked.prediction_s_only,p.prediction_s_only,rtol=0,atol=5e-13):raise ValueError("Stored paired baseline mismatch")
    return True


def formal_comparison(p,y,spec,n_train):
    d=OUTCOMES[y]
    a=scores(p.y_true,p.prediction_s_only,d["kind"])
    b=scores(p.y_true,p.prediction_s_plus_h,d["kind"])
    rows=[]
    for r in paired_summary(p,d["kind"],reps=BOOTSTRAP_REPS):
        rows.append(dict(y_name=y,priority=d["priority"],s=spec["s"],h=spec["h"],family=spec["family"],model_id=spec["model_id"],
            n_train=n_train,n_validation=len(p),games=p.game_pk.nunique(),**r,
            relative_loss_difference_pct=100*r["difference"]/r["s_loss"],decision=decision(r["ci_low"],r["ci_high"])))
    metric_rows=[dict(y_name=y,model=model,metric=k,value=v,better="higher" if k in ["roc_auc","pr_auc"] else "lower" if k not in ["mean_prediction","mean_observed","bias_prediction_minus_observed"] else "descriptive") for model,values in [("S",a),("S+H",b)] for k,v in values.items()]
    cal=[]
    if d["kind"]=="binary":
        for name,c in [("S","prediction_s_only"),("S+H","prediction_s_plus_h")]:
            q=calibration(p.y_true.to_numpy(),p[c].to_numpy());q["y_name"],q["model"]=y,name;cal.append(q)
    return rows,metric_rows,cal


def provisional_m(p):
    p=p.copy()
    p["M_hat"]=p.prediction_s_plus_h-p.prediction_s_only
    p["M_abs"]=p.M_hat.abs()
    p["M_sign"]=sign_category(p.M_hat)
    p["M_unit"]=p.y_name.map(lambda y:"expected_runs" if OUTCOMES[y]["kind"]=="count" else "probability")
    p["M_display"]=np.where(p.M_unit.eq("probability"),100*p.M_hat,p.M_hat)
    p["M_display_unit"]=np.where(p.M_unit.eq("probability"),"percentage_points","expected_runs")
    losses=np.empty(len(p))
    for y,ix in p.groupby("y_name").groups.items():
        metric="mae" if OUTCOMES[y]["kind"]=="count" else "log_loss"
        q=p.loc[ix];losses[p.index.get_indexer(ix)]=row_losses(q.y_true,q.prediction_s_plus_h,OUTCOMES[y]["kind"],metric)-row_losses(q.y_true,q.prediction_s_only,OUTCOMES[y]["kind"],metric)
    p["row_loss_difference"]=losses
    return p


def m_descriptions(p):
    rows=[];diagnostics=[]
    for (partition,y),q in p.groupby(["dataset_split","y_name"]):
        row=dict(partition=partition,y_name=y,n=len(q),games=q.game_pk.nunique(),unit=q.M_unit.iloc[0],mean=q.M_hat.mean(),median=q.M_hat.median(),std=q.M_hat.std(),mean_abs=q.M_abs.mean(),minimum=q.M_hat.min(),maximum=q.M_hat.max(),zero_atol=ZERO_ATOL)
        row.update({"q"+str(int(v*100)):q.M_hat.quantile(v) for v in [.01,.05,.25,.75,.95,.99]})
        for sign in ["negative","numerically_zero","positive"]:
            n=int(q.M_sign.eq(sign).sum());row[sign+"_n"],row[sign+"_pct"]=n,100*n/len(q)
        rows.append(row)
        for sign,t in q.groupby("M_sign"):
            diagnostics.append(dict(partition=partition,y_name=y,group="sign",level=sign,n=len(t),games=t.game_pk.nunique(),mean_M=t.M_hat.mean(),mean_loss_difference=t.row_loss_difference.mean(),note="descriptive; no model selection"))
        bins=pd.qcut(q.M_abs.rank(method="first"),min(10,len(q)),labels=False)
        for level,ix in bins.groupby(bins).groups.items():
            t=q.loc[ix];diagnostics.append(dict(partition=partition,y_name=y,group="absolute_M_rank_decile",level=int(level)+1,n=len(t),games=t.game_pk.nunique(),mean_M=t.M_hat.mean(),mean_loss_difference=t.row_loss_difference.mean(),note="rank bins, not flow thresholds"))
    return pd.DataFrame(rows),pd.DataFrame(diagnostics)


def benchmark_frame(p,mapper):
    """Validation reference only: all RE/LI fitted on train, never on validation Y."""
    if "dataset_split" not in p or not p.dataset_split.eq("validation").all():
        raise ValueError("Indicator comparison uses validation-only train-fitted references")
    q=p.copy()
    after=q.re_end_key.map(mapper.re_).mask(q.re_terminal,0.)
    q["RE24_post"]=(q.runs_in_pa+after-q.re_before).where(q.re_allowed)
    q["WPA_post"]=q.wpa_batting.where(q.we_after_confirmed_flag.eq(True))
    for name,info in METRICS.items():q[name]=q[info["column"]]
    q["prior_completed_at_bat_number"]=q.ptr_team_1.map(q.at_bat_number)
    q["prior_half"]=q.ptr_team_1.map(q.half_inning_index)
    q["prior_observed_at_bat_number"]=q.groupby(["game_pk","batting_team"],sort=False).at_bat_number.shift()
    q["delta_WE_known"]=q.batting_we_before-q.ptr_team_1.map(q.batting_we_before)
    q["delta_RE_same_half_known"]=(q.re_before-q.ptr_team_1.map(q.re_before)).where(q.half_inning_index.eq(q.prior_half))
    return q


def enrich_m(m,states):
    cols=KEY+["game_date","batting_team","fielding_team","inning","inning_topbot","score_diff","outs_before","runner_state","half_inning_index","events",*METRICS,"prior_completed_at_bat_number","prior_observed_at_bat_number","prior_half","delta_WE_known","delta_RE_same_half_known"]
    q=m.merge(states[cols].drop(columns="game_date"),on=KEY,how="left",validate="many_to_one")
    if len(q)!=len(m) or q.batting_team.isna().any():raise ValueError("M/state alignment failure")
    return q


def relation_tables(m):
    correlations=[];directions=[];matrix=[]
    for y,q in m.groupby("y_name"):
        for metric,info in METRICS.items():
            t=q[["game_pk","M_hat",metric]].replace([np.inf,-np.inf],np.nan).dropna()
            varying=len(t)>1 and t.M_hat.nunique()>1 and t[metric].nunique()>1
            correlations.append(dict(y_name=y,indicator=metric,n_total=len(q),n_pairs=len(t),missing_pairs=len(q)-len(t),games=t.game_pk.nunique(),pearson=t.M_hat.corr(t[metric]) if varying else np.nan,spearman=t.M_hat.corr(t[metric],method="spearman") if varying else np.nan,time=info["time"],indicator_unit=info["unit"],M_unit=q.M_unit.iloc[0],interpretation="descriptive association; no weights/selection/causality"))
        signed=["WPA_prior","RE24_prior","delta_WE_known","delta_RE_same_half_known","WPA_post","RE24_post"]
        for c in signed:
            t=q[["M_hat",c]].dropna();a,b=sign_category(t.M_hat),sign_category(t[c])
            nonzero=np.isin(a,["positive","negative"])&np.isin(b,["positive","negative"])
            directions.append(dict(y_name=y,indicator=c,n_pairs=len(t),both_nonzero=int(nonzero.sum()),same_direction=int(((a==b)&nonzero).sum()),opposite_direction=int(((a!=b)&nonzero).sum()),one_or_both_numerically_zero=int((~nonzero).sum()),note="numeric sign agreement only; PA horizons and units differ; LI has no favorable direction"))
        columns=list(METRICS)
        for i,a in enumerate(columns):
            for b in columns[i+1:]:
                t=q[[a,b]].dropna();varying=len(t)>1 and t[a].nunique()>1 and t[b].nunique()>1
                matrix.append(dict(y_name=y,indicator_a=a,indicator_b=b,n_pairs=len(t),pearson=t[a].corr(t[b]) if varying else np.nan,spearman=t[a].corr(t[b],method="spearman") if varying else np.nan,time_a=METRICS[a]["time"],time_b=METRICS[b]["time"]))
    return pd.DataFrame(correlations),pd.DataFrame(directions),pd.DataFrame(matrix)


def event_pairs(m):
    rows=[]
    for y,q in m.groupby("y_name"):
        before=q[KEY+["batting_team","half_inning_index","events","M_hat","WPA_post","RE24_post"]].rename(columns={"at_bat_number":"prior_completed_at_bat_number","events":"event_before","M_hat":"M_before","WPA_post":"event_WPA_post","RE24_post":"event_RE24_post"})
        z=q.merge(before,on=["game_pk","batting_team","half_inning_index","prior_completed_at_bat_number"],how="inner",validate="many_to_one")
        z=z[z.prior_observed_at_bat_number.eq(z.prior_completed_at_bat_number)]
        z["M_after"]=z.M_hat;z["M_after_minus_before"]=z.M_after-z.M_before;z["y_name"]=y
        z["event_group"]=np.where(z.event_before.eq("home_run"),"home_run","other_observed_PA")
        rows.append(z)
    return pd.concat(rows,ignore_index=True) if rows else pd.DataFrame()
