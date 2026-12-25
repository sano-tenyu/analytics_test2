"""Matched comparisons, fixed horizons, and training resampling for K-R3-5."""
from pathlib import Path
import argparse
import json

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import pitcher_r35_prepare as prep
import run_phase_k_r3_8 as metrics
import run_phase_k_r3_3 as old
from supplement_phase_k_r3_4 import dtw

WR = ["W5","R5"]
TEAM = ["team_W5","team_R5"]
PN = ["Wpos","Wneg","Rpos","Rneg"]
LAG = [f"{x}_L{k}" for k in range(5,0,-1) for x in ["W","R"]]
RESULT = ["hit5","walk5","strikeout5","reach5","outcome_out5"]
SHAPE = ["path_length","path_eff","reversals","W_sd","R_sd"]
BEHAVIOR = ["velocity_lag5","fastball_lag5","zone_lag5","plate_abs_lag5"]
ATTACK = ["attack_runs","attack_reached","attack_hits","attack_pa_count","attack_attack_duration_seconds","attack_W","attack_R"]
PREV = ["previous_W","previous_R","previous_zero","previous_prior_K","previous_prior_runs"]
AP_H = [f"app_{x}_L{k}" for x in ["zero","prior_runs","prior_K"] for k in [1,2]]
PLAN = {
    "pa": {"PM00":[],"PM01":RESULT,"PM02":["F"],"PM03":TEAM,"PM04":["R5"],"PM05":WR,
           "PM06":PN,"PM07":RESULT,"PM09":LAG,"PM10":WR+SHAPE,"PM14":WR+TEAM,
           "PM15":WR+["LI_R5"],"PM17":RESULT+WR,"PM18":["F"]+WR,"PM19":["margin2","WE_u"]},
    "pitch": {"PM00":[],"PM03":TEAM,"PM05":WR,"PM08":BEHAVIOR,"PM14":WR+BEHAVIOR},
    "appearance": {"PM00":[],"PM11":ATTACK,"PM12":PREV,"PM13":AP_H,"P07_streak":["streak2"],
                   "PM14":ATTACK+PREV+AP_H},
}
PREDICTORS = {
    "pa": prep.STATE,
    "pitch": prep.STATE+["balls_before","strikes_before","start_hand","batter_hand"],
    "appearance":prep.AP_STATE,
}


def load(output, unit):
    d = joblib.load(output/f"{unit}_features.joblib")
    allow = pd.read_csv(output/"allowed_games.csv")
    assert d.game_pk.isin(allow.game_pk).all()
    w = json.loads((output/"analysis_contract.json").read_text())["warmup"]
    d = d[d.game_date.gt(w)].copy()
    if unit == "pa":
        d = d[d.five_valid]
    if unit == "appearance":
        d = d[d.entry_event_order.notna()]
    return d.reset_index(drop=True)


def design(t,v,cols):
    # One-hot for bases, switches and hands, exact state or venue categories when available.
    cats = {"half","base","venue","start_hand","batter_hand","pitch_type_conditional","pitcher"}
    base = [x for x in cols if x not in cats]
    a,b = metrics.matrix(t,v,np.empty((len(t),0)),np.empty((len(v),0)),base)
    x,y = [a],[b]
    for c in [z for z in cols if z in cats]:
        z = t[c].astype("string").fillna("unknown")
        u = v[c].astype("string").fillna("unknown")
        values = z.value_counts()
        # Fixed-effect sensitivity groups pitchers with fewer than 35 training PA.
        values = values[values.ge(35) if c=="pitcher" else values.ge(1)].head(100).index
        levels = {s:i for i,s in enumerate(values)}
        def onehot(s):
            code = s.map(levels).fillna(len(values)).to_numpy(dtype=int)
            return np.eye(len(values)+1,dtype="float32")[code]
        x.append(onehot(z));y.append(onehot(u))
    return np.column_stack(x),np.column_stack(y)


def common(d,target,required):
    z = d.loc[d[[target,*required]].notna().all(axis=1)]
    return [z[z.dataset_split.eq(s)].copy() for s in ["train","validation"]]


def prediction(t,v,state,extras,target,kind,family="linear",base=None):
    a,b = base if base is not None else design(t,v,state)
    x,y = metrics.matrix(t,v,a,b,extras)
    return metrics.fit_arrays(x,y,t[target],kind,family)


def measure(t,v,p0,p1,target,kind):
    z = metrics.boot(v[target],p0,p1,v.game_pk,kind)
    pc = metrics.boot(v[target],p0,p1,v.pitcher_id,kind)
    return {**z,"pitcher_ci_low":pc["ci_low"],"pitcher_ci_high":pc["ci_high"],"pitcher_clusters":pc["clusters"]}


def run_grid(d, unit, specs, target, kind, required, pairs, rows, preds, label, families=("linear",), state=None):
    t,v = common(d,target,required)
    if len(t)<100 or len(v)<40 or (kind=="binary" and (t[target].nunique()<2 or v[target].nunique()<2)):
        rows.append(dict(analysis=label,unit=unit,target=target,train=len(t),validation=len(v),status="insufficient"))
        return
    state = state or PREDICTORS[unit]
    base = design(t,v,state)
    for family in families:
        predictions = {x: prediction(t,v,state,specs[x],target,kind,family,base)
                       for x in dict.fromkeys(z for pair in pairs for z in pair)}
        for left,right in pairs:
            p0,p1 = predictions[left],predictions[right]
            z = measure(t,v,p0,p1,target,kind)
            rows.append(dict(analysis=label,unit=unit,target=target,kind=kind,family=family,baseline=left,model=right,
                             train=len(t),validation=len(v),status="ok",delta_M_median=np.median(p1-p0),
                             **z,**{f"model_{k}":q for k,q in old.summary_pred(v[target].to_numpy(),p1,kind).items()}))
        if preds is not None:
            keys = {"pa":prep.KEY,"pitch":["game_pk","event_order"],"appearance":["game_pk","appearance_id"]}[unit]
            z = v[keys+["pitcher_id"]].copy()
            z["Y"],z["analysis"],z["target"],z["family"] = v[target],label,target,family
            for k,val in predictions.items():
                z[k] = val
            for k in ["PM05","PM13"]:
                if k in z and "PM00" in z:
                    z[f"M_{k}"] = z[k]-z.PM00
            preds.append(z)


def main_predictions(output):
    rows,preds = [],[]
    pa,p,ap = (load(output,k) for k in ["pa","pitch","appearance"])
    spec = PLAN["pa"]
    pairs = [("PM00",k) for k in spec if k!="PM00"]+[("PM02","PM05"),("PM03","PM05"),("PM01","PM17"),("PM09","PM10")]
    req = WR+TEAM+RESULT
    for target in ["reach","strikeout","runs"]:
        run_grid(pa,"pa",spec,target,"binary" if target!="runs" else "count",req,pairs,rows,preds,"PA_main",
                 families=("linear","hist") if target=="reach" else ("linear",))
    for role in [0,1]:
        run_grid(pa[pa.official_starter.eq(role)],"pa",spec,"reach","binary",req,[("PM00","PM05")],rows,
                 None,f"role_{role}")
    for tag,st in [("basic",prep.BASIC),("capability",prep.BASIC+["pitcher_prior_K","pitcher_prior_BB",
                     "pitcher_prior_ERA","batter_prior_reach","batter_prior_K"]),("fixed_effect",prep.STATE+["pitcher"])]:
        pa["pitcher"] = pa.pitcher_id
        run_grid(pa,"pa",spec,"reach","binary",req,[("PM00","PM05")],rows,None,tag,state=st)
    for target,kind in [("velocity","continuous"),("fastball","binary"),("zone","binary"),("plate_abs","continuous"),
                        ("swing","binary"),("whiff","binary"),("chase","binary")]:
        run_grid(p,"pitch",PLAN["pitch"],target,kind,BEHAVIOR,
                 [("PM00","PM08")],rows,preds,"pitch_main",families=("linear","hist") if target=="velocity" else ("linear",))
        run_grid(p,"pitch",PLAN["pitch"],target,kind,BEHAVIOR+WR+TEAM,
                 [("PM00","PM05"),("PM08","PM14")],rows,preds,"pitch_common")
    run_grid(p,"pitch",PLAN["pitch"],"velocity","continuous",BEHAVIOR+[ "pitch_type_conditional"],
             [("PM00","PM08")],rows,None,"pitch_type_conditional",state=PREDICTORS["pitch"]+["pitch_type_conditional"])
    for name,target,kind,extra in [
        ("PM11","reach_first","binary",ATTACK[:4]),("PM11","first_velocity","continuous",ATTACK[:4]),
        ("PM12","reach_first","binary",PREV[2:]),("PM12","first_velocity","continuous",PREV[2:]),
        ("PM13","zero","binary",AP_H),("P07_streak","zero","binary",AP_H),
        ("PM14","zero","binary",ATTACK[:4]+PREV[2:]+AP_H)]:
        pairs = [("PM00",name)]
        if name=="PM13":
            pairs.append(("P07_streak","PM13"))
        run_grid(ap,"appearance",PLAN["appearance"],target,kind,extra,pairs,rows,preds,"appearance_main")
    finalize(output,"prediction_comparisons.csv",rows)
    pd.concat(preds,ignore_index=True,sort=False).to_csv(output/"paired_predictions.csv.gz",index=False)


def finalize(output,name,rows):
    r = pd.DataFrame(rows)
    r["q_value"] = r.groupby("analysis").p_value.transform(old.bh)
    r["judgment"] = np.select([r.ci_high.lt(0)&r.q_value.lt(.05),r.ci_low.gt(0)&r.q_value.lt(.05)],
                              ["improved","worse"],default="unconfirmed")
    prep.save(output,name,r)


def horizons(output):
    rows,preds,audit = [],[],[]
    for unit,target,kind,time,exposure in [
        ("pa","reach","binary",list(range(1,11)),WR),
        ("pa","strikeout","binary",list(range(1,11)),WR),
        ("pitch","velocity","continuous",[1,2,3,4,5,6,8,10,12,16,20],BEHAVIOR),
        ("pitch","zone","binary",[1,2,3,4,5],BEHAVIOR),
        ("appearance","zero","binary",list(range(1,6)),AP_H)]:
        d = load(output,unit)
        eligible = d[d[exposure].notna().all(axis=1)]
        label = unit+"_h1_5"
        for h in time:
            col = f"{target}_h{h}"
            for split,g in eligible.groupby("dataset_split"):
                n = int(g[col].notna().sum())
                audit.append(dict(unit=unit,target=target,h=h,split=split,origins=len(g),observed=n,
                                  rate=n/len(g),starter_rate=g.loc[g.official_starter.eq(1),col].notna().mean(),
                                  reliever_rate=g.loc[g.official_starter.eq(0),col].notna().mean()))
            run_grid(eligible,unit,{"PM00":[],"history":exposure},col,kind,[],
                     [("PM00","history")],rows,preds,label if h<=5 else unit+"_h6plus")
        complete = eligible[eligible[[f"{target}_h{h}" for h in time[:5]]].notna().all(axis=1)]
        for h in [1,5]:
            run_grid(complete,unit,{"PM00":[],"history":exposure},f"{target}_h{h}",kind,[],
                     [("PM00","history")],rows,None,unit+"_common_h5")
        print(unit,target,flush=True)
    finalize(output,"fixed_horizon_results.csv",rows)
    prep.save(output,"censoring.csv",audit)
    pd.concat(preds,ignore_index=True,sort=False).to_csv(output/"fixed_horizon_predictions.csv.gz",index=False)



def adjustment_check(output):
    pitch = joblib.load(output/"pitch_features.joblib")
    warm = json.loads((output/"analysis_contract.json").read_text())["warmup"]
    measures = ["velocity","fastball","zone","plate_abs"]
    dated = pitch.groupby(["pitcher_id","game_date"])[measures].agg(["sum","count"]).reset_index()
    dated.columns = [a+"_"+b if b else a for a,b in dated.columns]
    dated = dated.sort_values(["pitcher_id","game_date"])
    cumcols = [f"{x}_{typ}" for x in measures for typ in ["sum","count"]]
    previous = dated.groupby("pitcher_id")[cumcols].cumsum() - dated[cumcols]
    prior = []
    for x in measures:
        key = f"ability_{x}"
        dated[key] = previous[f"{x}_sum"] / previous[f"{x}_count"].where(previous[f"{x}_count"].ge(10))
        prior.append(key)
    pitch = pitch.merge(dated[["pitcher_id","game_date",*prior]],on=["pitcher_id","game_date"],validate="many_to_one")
    pitch = pitch[pitch.game_date.gt(warm)].copy()
    pitch["pitcher"] = pitch.pitcher_id
    rows=[]
    for kind, target in [("continuous","velocity"),("binary","fastball"),("binary","zone")]:
        for label, cols in [
            ("standard_common_profile",PREDICTORS["pitch"]),
            ("prior_pitching_profile",PREDICTORS["pitch"]+prior),
            ("prior_profile_and_pitcher_ID",PREDICTORS["pitch"]+prior+["pitcher"])]:
            run_grid(pitch,"pitch",PLAN["pitch"],target,kind,BEHAVIOR+prior,[("PM00","PM08")],rows,None,label,state=cols)
    finalize(output,"pitcher_ability_sensitivity.csv",rows)
    fixed = []
    for h in [1,2,3,4,5,10,20]:
        run_grid(pitch,"pitch",PLAN["pitch"],f"velocity_h{h}","continuous",BEHAVIOR+prior,
                 [("PM00","PM08")],fixed,None,"profile_adjusted_fixed_h",
                 state=PREDICTORS["pitch"]+prior+["pitcher"])
    finalize(output,"profile_adjusted_velocity_horizons.csv",fixed)


def pitcher_strata_boot(d, exposure, target):
    """Bootstrap pitcher-level stratum contrasts with their original weights."""
    counts=d.groupby(["pitcher_id","stratum",exposure])[target].agg(["mean","size"]).reset_index()
    avg=counts.pivot(index=["pitcher_id","stratum"],columns=exposure,values="mean")
    weights=counts.groupby(["pitcher_id","stratum"])["size"].sum()
    diff=(avg[1]-avg[0])*weights
    numer=diff.groupby(level=0).sum().to_numpy()
    denom=weights.groupby(level=0).sum().to_numpy()
    if len(denom)<20:
        return None
    z=np.random.default_rng(prep.SEED).integers(len(denom),size=(1000,len(denom)))
    samples=numer[z].sum(1)/denom[z].sum(1)
    effect=numer.sum()/denom.sum()
    sd=samples.std(ddof=1)
    return dict(effect=effect,ci_low=np.quantile(samples,.025),ci_high=np.quantile(samples,.975),
                p_value=2*metrics.norm.sf(abs(effect)/sd) if sd>0 else np.nan,n=len(d),clusters=len(denom))

def matched(output):
    d = load(output,"pa")
    q = d[d.dataset_split.eq("validation")].copy()
    tr = d[d.dataset_split.eq("train")]
    q["stratum"] = q.pitcher_id.astype(str)+"|"+q.inning.sub(1).floordiv(3).astype(str)+"|"+q.margin.clip(-2,2).astype(str)+"|"+q.outs.astype(str)+"|"+q.base
    q["strong"] = q.norm.gt(tr.norm.quantile(.75)).astype(float)
    q["positive_W"] = q.W5.gt(0).astype(float)
    rows = []
    for f in ["strong","positive_W","strikeout_streak2","hit_streak2","walk_streak2","outcome_out_streak2","escape"]:
        for target in ["reach","strikeout"]:
            z = q[q[[f,target]].notna().all(axis=1)].copy()
            n = z.groupby("stratum")[f].transform("nunique")
            keep = z[n.eq(2)].copy()
            result = pitcher_strata_boot(keep,f,target) if len(keep)>=40 else None
            rows.append(dict(exposure=f,target=target,eligible=len(z),n_support=len(keep),
                             pitchers=keep.pitcher_id.nunique(),strata=keep.stratum.nunique(),**(result or {})))
    r=pd.DataFrame(rows);r["q_value"]=old.bh(r.p_value);prep.save(output,"matched_associations.csv",r)




def residual_check(output):
    """Strictly earlier model predictions and residuals of prior completed PA."""
    d=load(output,"pa")
    tr=d[d.dataset_split.eq("train")]
    va=d[d.dataset_split.eq("validation")]
    periods=np.array_split(np.sort(tr.game_date.unique()),5)
    recorded=[]
    fits=[]
    for dates in periods[1:]+[np.sort(va.game_date.unique())]:
        t=tr[tr.game_date.lt(dates[0])]
        v=d[d.game_date.isin(dates)]
        pred=prediction(t,v,PREDICTORS["pa"],[],"reach","binary")
        recorded.append(pd.DataFrame({"idx":v.index,"prediction":pred}))
        fits.append(dict(fit_until=t.game_date.max(),eval_from=v.game_date.min(),train=len(t),eval=len(v)))
    r=pd.concat(recorded).set_index("idx",verify_integrity=True)
    d["residual"]=d.reach-r.prediction
    grp=d.groupby("terminal_appearance",sort=False)
    resid=grp.residual.shift()
    valid_rank=d.pa_rank.sub(grp.pa_rank.shift()).eq(1)
    d["residual_prev"]=resid.where(valid_rank)
    rows=[]
    run_grid(d,"pa",{"PM00":[],"PM16":["residual_prev"]},"reach","binary",["residual_prev"],
             [("PM00","PM16")],rows,None,"forward_residual_PV12")
    finalize(output,"forward_residual_comparison.csv",rows)
    prep.save(output,"forward_residual_fit_dates.csv",fits)

def next_half(output):
    all_pa = joblib.load(output/"pa_features.joblib")
    x = all_pa[all_pa.half_index.notna()].copy()
    x = x.sort_values(["game_pk","end_order"])
    half = x.drop_duplicates(["terminal_appearance","half_id"])
    group = half.groupby("terminal_appearance")
    cols = ["at_bat_number","reach","strikeout","half_index"]
    early_next = half[["terminal_appearance","half_id"]].join(group[cols].shift(-1).add_prefix("next_"))
    d = load(output,"pa").merge(early_next,on=["terminal_appearance","half_id"],how="left",validate="many_to_one")
    eligible = d[d.next_half_index.notna()]
    assert eligible.next_half_index.gt(eligible.half_index).all()
    rows=[]
    for target in ["next_reach","next_strikeout"]:
        run_grid(d,"pa",PLAN["pa"],target,"binary",WR,[("PM00","PM05")],rows,None,"next_own_defensive_half")
    finalize(output,"next_own_defensive_half.csv",rows)
    prep.save(output,"next_half_targets.csv.gz",d[prep.KEY+["terminal_appearance","half_index","next_half_index","next_at_bat_number",
                                                       "next_reach","next_strikeout","dataset_split"]])

def geometry(output):
    d=load(output,"pa")
    tr=d[d.dataset_split.eq("train")]; va=d[d.dataset_split.eq("validation")].copy()
    scale=StandardScaler().fit(tr[LAG])
    a,b=scale.transform(tr[LAG]),scale.transform(va[LAG])
    pca=PCA().fit(a); aa,bb=pca.transform(a),pca.transform(b)
    xy=va[LAG].to_numpy().reshape(-1,5,2)
    assert va.norm.le(va.path_length+1e-10).all()
    km=MiniBatchKMeans(n_clusters=4,random_state=prep.SEED,n_init=4).fit(aa[:,:4])
    va["cluster"]=km.predict(bb[:,:4])
    va["PC1"],va["PC2"]=bb[:,0],bb[:,1]
    prep.save(output,"PCA_loadings.csv",pd.DataFrame(pca.components_,columns=LAG).assign(
              component=np.arange(1,11),explained=pca.explained_variance_ratio_))
    prep.save(output,"clusters.csv",va.groupby("cluster").agg(n=("game_pk","size"),pitchers=("pitcher_id","nunique"),
                                                            reach=("reach","mean"),path_length=("path_length","mean")).reset_index())
    sample_indices=va.sample(min(240,len(va)),random_state=prep.SEED).index
    idx=va.index.get_indexer(sample_indices)
    paths=np.cumsum(xy[idx],axis=1)
    records=[]
    for i,cur in enumerate(paths):
        close=np.linalg.norm(paths[:,-1]-cur[-1],axis=1)
        close[i]=np.inf
        j=int(np.argmin(close))
        records.append(dict(i=int(sample_indices[i]),j=int(sample_indices[j]),endpoint_distance=close[j],
                            dtw=dtw(cur,paths[j]),reach_i=va.loc[sample_indices[i],"reach"],
                            reach_j=va.loc[sample_indices[j],"reach"]))
    prep.save(output,"DTW_neighbors.csv",records)
    prep.save(output,"geometry_sample.csv",va.loc[sample_indices,prep.KEY+["pitcher_id","PC1","PC2","cluster","path_length","norm",*LAG]])
    joblib.dump(dict(scale=scale,pca=pca,clusters=km),output/"geometry_model.joblib")
    for unit, series in [
        ("boundary",d.assign(group=d.half_index.ne(d.groupby("terminal_appearance").half_index.shift()))),
        ("magnitude",d.assign(group=pd.cut(d.norm,[-np.inf,tr.norm.quantile(.5),tr.norm.quantile(.9),np.inf]))),
        ("reversals",d.assign(group=d.reversals)),
    ]:
        prep.save(output,f"dynamics_{unit}.csv",series.groupby(["dataset_split","group"],observed=True).agg(
            n=("game_pk","size"),reach=("reach","mean"),strikeout=("strikeout","mean")).reset_index())


def robustness(output):
    d=load(output,"pa")
    t,v=common(d,"reach",WR)
    t=t[t.game_pk.mod(4).eq(1)].reset_index(drop=True)
    v=v[v.game_pk.mod(3).eq(1)].reset_index(drop=True)
    rng=np.random.default_rng(prep.SEED)
    by=list(t.groupby("game_pk").indices.values())
    rows=[]
    for k in range(100):
        idx=np.concatenate([by[i] for i in rng.integers(len(by),size=len(by))])
        a=t.iloc[idx];base=design(a,v,PREDICTORS["pa"])
        x=prediction(a,v,PREDICTORS["pa"],[],"reach","binary",base=base)
        y=prediction(a,v,PREDICTORS["pa"],WR,"reach","binary",base=base)
        rows.append(dict(replicate=k,n=len(a),validation=len(v),delta=metrics.loss(v.reach,y,"binary")-
                         metrics.loss(v.reach,x,"binary"),mean_abs_M=np.mean(np.abs(y-x))))
    prep.save(output,"training_bootstrap.csv",rows)
    cases=[]
    for case in ["null","linear","direction","order","fatigue_adjusted","fatigue_omitted"]:
        for rep in range(25):
            n=1800
            s=rng.normal(size=n); f=rng.normal(size=n)
            w=rng.normal(size=(n,3))+.3*f[:,None];r=rng.normal(size=(n,3))-.2*f[:,None]
            effect={"null":np.zeros(n),"linear":.4*(w[:,-1]+r[:,-1]),"direction":.4*(w.sum(1)-r.sum(1)),
                    "order":.5*(w[:,-1]-w[:,0]),"fatigue_adjusted":.7*f,"fatigue_omitted":.7*f}[case]
            y=rng.binomial(1,expit(s+effect));base=np.c_[s,f] if case=="fatigue_adjusted" else s[:,None]
            x0=metrics.fit_arrays(base[:1200],base[1200:],y[:1200],"binary")
            for name, xx in [("scalar",np.c_[base,(w+r).sum(1)]),("vector",np.c_[base,w,r])]:
                x1=metrics.fit_arrays(xx[:1200],xx[1200:],y[:1200],"binary")
                b=metrics.boot(y[1200:],x0,x1,np.arange(600)//6,"binary",rep=300)
                cases.append(dict(case=case,repeat=rep,model=name,detected=b["ci_high"]<0,**b))
    prep.save(output,"synthetic_results.csv",cases)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--stage",choices=["main_predictions","horizons","matched","geometry","robustness","adjustment_check","next_half","residual_check"],required=True)
    cli.add_argument("--output",type=Path,required=True)
    args=cli.parse_args()
    assert prep.git("branch","--show-current")=="development_20"
    with threadpool_limits(limits=2):
        globals()[args.stage](args.output)
