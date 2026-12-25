"""Audit comparison support and sample-size scenarios without future outcomes."""
import argparse
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

import phase_k_n0_pre_feasibility as prior

NORMAL = NormalDist()
BASE = {"A01": .35, "A05": .32, "A06": .32}
TARGETS = (.5, 1, 2, 3, 5, 10, 15)
TRAIN = 1705
SEASON = 2430
CORE = ["inning", "inning_half", "gap", "outs", "base"]
PRE = ["pre_" + k for k in CORE]
SPECS = {
    "A01": [
        ("01", "空塁S＋厳密", CORE, "empty", 1),
        ("02", "空塁S＋の各セル両群2件以上", CORE, "empty", 2),
        ("03", "空塁S＋粗層（回1–3/4–6/7–9/延長、点差±3で打切り）", ["inning_band","inning_half","gap_band","outs","base"], "empty", 1),
        ("04", "空塁・厳密S＋・事前アウト＋事前走者", CORE+["pre_outs","pre_base"], "empty", 1),
        ("05", "空塁・厳密S＋と厳密S−", CORE+["pre_gap","pre_outs","pre_base"], "empty", 1),
        ("06", "空塁・厳密S＋で比較群を非HRの安打に限定", CORE, "empty_hit", 1),
        ("07", "空塁・厳密S＋で比較群を非HR長打に限定", CORE, "empty_extra", 1),
        ("08", "空塁・厳密S＋・同一後続打者", CORE+["actor"], "empty", 1),
        ("09", "S−厳密・事後空塁条件なし", PRE, "all", 1),
        ("10", "空塁・厳密S＋・守備チーム・起点投手の役割", CORE+["fielding_team_id","official_starter"], "empty", 1),
        ("11", "空塁・厳密S＋・次の実投球でも同じ相手投手", CORE, "empty_continue", 1),
    ],
    "A05": [
        ("01", "S＋厳密", CORE, "all", 1),
        ("02", "S＋厳密・先発救援区分", CORE+["official_starter"], "all", 1),
        ("03", "S＋厳密・役割・投球数帯・対戦打者数帯", CORE+["official_starter","pitch_band","bf_band"], "all", 1),
        ("04", "S＋厳密・同一投手", CORE+["actor"], "all", 1),
        ("05", "S＋厳密・同一投手・相手打線チーム", CORE+["actor","batting_team_id"], "all", 1),
        ("06", "S＋厳密・同一投手・直後の実対戦打者", CORE+["actor","opponent"], "all", 1),
        ("07", "S−厳密", PRE, "all", 1),
        ("08", "S＋S−ともにアウト一致＋S＋残り厳密", CORE+["pre_outs"], "all", 1),
    ],
    "A06": [
        ("01", "半回S＋厳密・次守備本人続投の純粋PA", CORE, "all", 1),
        ("02", "半回S＋厳密・本人が次守備最初の純粋PAまで残る機会", CORE, "all_origins", 1),
        ("03", "半回S＋厳密・先発救援区分", CORE+["official_starter"], "all", 1),
        ("04", "半回S＋厳密・役割・投球数帯・被対戦PA帯", CORE+["official_starter","pitch_band","bf_band"], "all", 1),
        ("05", "半回S＋厳密・同一投手", CORE+["actor"], "all", 1),
        ("06", "半回S＋厳密・同一投手・相手打線チーム", CORE+["actor","batting_team_id"], "all", 1),
        ("07", "半回S＋厳密・次の守備までの経過秒帯", CORE+["elapsed_band"], "all", 1),
        ("08", "半回開始のS−厳密", PRE, "all", 1),
        ("09", "半回S＋厳密・最初のRISP時点に終端投手本人", CORE, "risp_owner", 1),
    ]
}

def kish(m):
    total = np.dot(m.n, m.weight)
    squares = np.dot(m.n, m.weight.pow(2))
    return float(total**2/squares) if squares else None


def stratify(frame, keys, minimum):
    """Frequency-only extension of F pooled-support weights and overlap sensitivity."""
    complete = frame.dropna(subset=keys)
    cells = complete.groupby(keys+["group"], observed=True).size().unstack(fill_value=0).reindex(columns=["E","C"],fill_value=0)
    kept = cells.loc[cells.ge(minimum).all(axis=1)].reset_index()
    match = complete.merge(kept,on=keys,how="inner",validate="many_to_one")
    pool_n = kept.E.sum()+kept.C.sum()
    counts = kept.melt(id_vars=keys,value_vars=["E","C"],var_name="group",value_name="n")
    counts = counts.merge(kept,on=keys,validate="many_to_one")
    if not counts.empty:
        counts["pooled"] = (counts.E+counts.C)/pool_n/counts.n
        counts["overlap"] = np.where(counts.group.eq("E"),counts.C,counts.E)/(counts.E+counts.C)
        counts["unweighted"] = 1.0
        counts["matched_count"] = counts[["E","C"]].min(axis=1)
    return complete, match, kept, counts


def weights_and_clusters(match,counts,keys,method,g):
    part=counts.loc[counts.group.eq(g)].copy().rename(columns={method:"weight"})
    if part.empty:
        return None,{x:None for x in ("game","actor","pitcher","batter","team")}
    if method=="unweighted":
        part["weight"]=1.
    e=kish(part)
    person = match.loc[match.group.eq(g)].merge(part[keys+["weight"]],on=keys,validate="many_to_one")
    mapping={"game":"game_pk","actor":"actor","pitcher":"pitcher_id",
             "batter":"batter_for_cluster","team":"focal_team"}
    factors={}
    for tag,col in mapping.items():
        w=person.loc[person[col].notna(),[col,"weight"]]
        w2=w.weight.pow(2).sum()
        factors[tag]=float(w.groupby(col).weight.sum().pow(2).sum()/w2-1) if w2>0 else None
    return e,factors


def legacy_power(n1,n2,p,delta,alpha,deff):
    return prior.power_probability(n1,n2,p,delta,alpha,deff)


def planned_power(n1,n2,p,delta,alpha,deff_e=1.,deff_c=1.):
    """Two-sided normal planning, using null and alternative variances separately."""
    if min(n1,n2)<=0 or not 0<p+delta<1:
        return None
    noise=(deff_e/n1+deff_c/n2)
    threshold=NORMAL.inv_cdf(1-alpha/2)*math.sqrt(p*(1-p)*noise)
    se_alt=math.sqrt(deff_e*(p+delta)*(1-p-delta)/n1+deff_c*p*(1-p)/n2)
    return NORMAL.cdf((delta-threshold)/se_alt)+NORMAL.cdf((-delta-threshold)/se_alt)


def directional(n1,n2,p,delta,alpha,deff_e,deff_c):
    if not 0<p-delta or not p+delta<1:
        return None
    vals=[planned_power(n1,n2,p,sign*delta,alpha,deff_e,deff_c) for sign in (-1,1)]
    return min(vals) if all(x is not None for x in vals) else None


def bisect_target(fn, bound, target):
    maximum=fn(bound)
    if maximum is None or maximum<target:
        return None
    low,high=0,bound
    for _ in range(55):
        mid=(low+high)/2
        if fn(mid)<target:
            low=mid
        else:
            high=mid
    return high


def required_factor(n1,n2,p,delta,alpha,desired,deff_e,deff_c):
    """Analytic normal approximation; conservative tail separately for both signs."""
    if min(n1,n2)<=0 or not 0<p-delta or not p+delta<1:
        return None
    v0=p*(1-p)*(deff_e/n1+deff_c/n2)
    z0=NORMAL.inv_cdf(1-alpha/2)
    z1=NORMAL.inv_cdf(desired)
    v1=max(deff_e*(p+sgn*delta)*(1-p-sgn*delta)/n1+deff_c*p*(1-p)/n2 for sgn in (-1,1))
    return ((z0*math.sqrt(v0)+z1*math.sqrt(v1))/delta)**2


def observations(base,out):
    games=prior.fixed_games(base)
    frames=prior.load_inputs(base,games,out)
    events,pitches,terminal,_=prior.normalize(frames)
    cohorts,_=prior.cohorts(frames,events,pitches,terminal)
    results,ess=[],[]
    estimates={}
    for h,data in cohorts.items():
        data=data.assign(
            inning_band=pd.cut(data.inning,[0,3,6,9,np.inf],labels=False),
            gap_band=data.gap.clip(-3,3),
            pitch_band=pd.cut(data.pitch_load,[-1,15,30,60,90,np.inf],labels=False),
            bf_band=pd.cut(data.pi_bf,[-1,3,9,18,27,np.inf],labels=False),
            elapsed_band=pd.cut(data.elapsed,[0,180,300,480,np.inf],labels=False,include_lowest=True),
        )
        data["batter_for_cluster"]=data.actor if h=="A01" else (data.opponent if h=="A05" else np.nan)
        data["focal_team"]=data.batting_team_id if h=="A01" else data.fielding_team_id
        if h=="A01":
            data["initial_pa_type"]=terminal.pa_result.reindex(data.index)
        if h=="A06":
            risp=events[["runner_2_before","runner_3_before","runner_2_after","runner_3_after"]].notna().any(axis=1)
            first=events.loc[risp].drop_duplicates(prior.HALF).set_index(prior.HALF)
            data["risp_owner"]=first.appearance_id.reindex(pd.MultiIndex.from_frame(data[prior.HALF])).to_numpy()
        for sid,description,keys,filter_key,minimum in SPECS[h]:
            z=data if filter_key=="all_origins" else data.loc[data.endpoint_observable]
            if filter_key.startswith("empty"):
                z=z.loc[z.base.eq(0)]
            if filter_key=="empty_hit":
                z=z.loc[z.group.eq("E")|z.initial_pa_type.isin({"single","double","triple"})]
            if filter_key=="empty_extra":
                z=z.loc[z.group.eq("E")|z.initial_pa_type.isin({"double","triple"})]
            if filter_key=="empty_continue":
                z=z.loc[z.same_pitcher_next]
            if filter_key=="risp_owner":
                z=z.loc[z.group.eq("C")|z.risp_owner.eq(z.appearance_id)]
            complete,match,cells,counts=stratify(z,keys,minimum)
            design=h+"-"+sid
            kinfo={}
            for g in ("E","C"):
                x=match.loc[match.group.eq(g)]
                e_data=complete.loc[complete.group.eq(g)]
                n=len(x)
                row=dict(id=h,design=design,description=description,cond=" / ".join(keys),minimum_per_cell=minimum,group=g,
                         n_before_missing=sum(z.group.eq(g)),n_complete_keys=len(e_data),n_supported=n,
                         strata=len(cells),games=x.game_pk.nunique(),focal_players=x.actor.nunique(),
                         retained=n/len(e_data) if len(e_data) else None,
                         matched_1to1_max=int(cells[["E","C"]].min(axis=1).sum()),
                         focal_player_in_both=len(set(x.actor.dropna()) & set(match.loc[~match.group.eq(g),"actor"].dropna())),
                         primary_Y_available=int(x.endpoint_observable.sum()),
                         evidence="2026学習のみ、観測機会と基準変数。未来成果の比較なし")
                results.append(row)
                kinfo[g]={"n":n}
                for kind in ("unweighted","pooled","overlap"):
                    value,factors=weights_and_clusters(match,counts,keys,kind,g)
                    aggregate=counts.loc[counts.group.eq(g)]
                    kweights=aggregate[kind] if len(aggregate) and kind in aggregate else pd.Series(dtype=float)
                    ess.append(dict(id=h,design=design,group=g,weight=kind,n=n,kish_ess=value,
                        max_weight_normalized=float(kweights.max()/np.dot(aggregate.n,kweights)) if len(kweights) else None,
                        match_eq_n=row["matched_1to1_max"],known_cluster_game=factors["game"],known_cluster_actor=factors["actor"],
                        known_cluster_pitcher=factors["pitcher"],known_cluster_batter=factors["batter"],
                        known_cluster_team=factors["team"],status="計算済み・重み未採用" if value else "支持なし・算定不能"))
                    kinfo[g][kind]=value
                    kinfo[g][kind+"_clusters"]=factors
            estimates[design]=kinfo
    pd.DataFrame(results).to_csv(out/"redesigned_common_support_audit.csv",index=False)
    pd.DataFrame(ess).to_csv(out/"effective_sample_size_audit.csv",index=False)
    return estimates


def save_planning(base,out,estimates):
    previous=pd.read_csv(base/"phase_k_n0_pre_20261225/priority_hypothesis_assessment.csv").set_index("id")
    raw_mde = pd.read_csv(base/"phase_k_n0_pre_20261225/minimum_detectable_effect.csv")
    audits=[]; power=[]; req=[]; games=[]; mult=[]
    for h,p in BASE.items():
        row=previous.loc[h]
        n1,n2=int(row.support_E),int(row.support_C)
        original=bisect_target(lambda delta:legacy_power(n1,n2,p,delta,.05/3,2),.35,.8)*100
        expected=float(row.scenario_mde_pp)
        full = raw_mde.loc[raw_mde.id.eq(h) & raw_mde.alpha.sub(.05/3).abs().lt(1e-10) &
                           raw_mde.baseline_rate.eq(p) & raw_mde.design_effect.eq(2) &
                           raw_mde.target_power.eq(.8), "mde_pp"].item()
        assert abs(original-full)<1e-8 and round(original,2)==expected
        assert (n1,n2)==tuple(estimates[h+"-01"][g]["n"] for g in ("E","C"))
        audit=dict(id=h,n_E=n1,n_C=n2,ratio=n1/n2,baseline=p,alpha=.05/3,desired_power=.8,design_effect=2,
                   previous_mde_pp=expected,previous_full_pp=full,recomputed_pp=original,numeric_difference=original-full,
                   original_formula="二側の標準正規近似。代替率の分散を使用、正方向のみ、DE一定",
                   independent_verification="旧関数と二分探索を再実行。新式は帰無と対立分散を区別し両方向の厳しい方")
        audits.append(audit)
    for design,groups in estimates.items():
        h=design[:3]; p=BASE[h]
        if design=="A06-02":
            continue  # selection is an opportunity audit, not a replacement endpoint.
        for weight in ("unweighted","pooled","overlap"):
            a=groups["E"][weight];b=groups["C"][weight]
            if not a or not b:
                continue
            c_e=groups["E"][weight+"_clusters"];c_c=groups["C"][weight+"_clusters"]
            def cluster(c):
                return 1+sum(rho*(c[key] or 0) for key,rho in [("game",.03),("actor",.01),("team",.001)])
            dependencies={"DE1":(1,1),"DE1.5":(1.5,1.5),"DE2":(2,2),"DE3":(3,3),"DE4":(4,4),
                          "交差ICC感度":(cluster(c_e),cluster(c_c))}
            for dep,(d1,d2) in dependencies.items():
                for alpha in (.05,.05/3):
                    for rate in (.25,p,.45):
                        for target in TARGETS:
                            ratio=target/100
                            observed=directional(a,b,rate,ratio,alpha,d1,d2)
                            entry=dict(id=h,design=design,weight=weight,base_rate=rate,alpha=alpha,dependency=dep,
                                       de_E=d1,de_C=d2,effective_n_E=a,effective_n_C=b,goal_pp=target)
                            power.append(dict(entry,power=observed,variance_source="率とICCは仮定。分類/群別結果は未推定"))
                            if rate!=p or alpha!=.05/3 or dep not in {"DE1","DE2","DE3","交差ICC感度"}:
                                continue
                            for desired in (.8,.9):
                                f=required_factor(a,b,rate,ratio,alpha,desired,d1,d2)
                                if f is None:
                                    continue
                                raw_a,raw_b=groups["E"]["n"],groups["C"]["n"]
                                count=math.ceil(TRAIN*f)
                                notes="2026学習での支持・機会・群比とESS比、依存を固定。独立用は別確保"
                                req.append(dict(entry,desired_power=desired,multiplier=f,need_effective_E=math.ceil(a*f),
                                                need_effective_C=math.ceil(b*f),need_raw_E=math.ceil(raw_a*f),
                                                need_raw_C=math.ceil(raw_b*f),limitations=notes))
                                games.append(dict(entry,desired_power=desired,required_games=count,
                                                  additional_games=max(0,count-TRAIN),season_equivalents=count/SEASON,
                                                  add_full_seasons_development_only=math.ceil(max(0,count-TRAIN)/SEASON),
                                                  standalone_untouched_seasons=math.ceil(count/SEASON),
                                                  limitations=notes,independent_frozen_check="独立年度の実際の収率・制度差を別監査"))
            if weight not in {"unweighted","pooled"} or not design.endswith(("01","03","04","05","08")):
                continue
            for name,count,hold in [("現行学習",TRAIN,0),*[("合計"+str(y)+"年相当",(y-int(y>=2))*SEASON,SEASON if y>=2 else 0) for y in range(1,6)]]:
                # One full season is a pure capacity reference; current 2026 partitions never expand.
                n_dev_scale=count/TRAIN
                mde=bisect_target(lambda q:directional(a*n_dev_scale,b*n_dev_scale,p,q,.05/3,2,2),min(p,1-p)-.001,.8)
                mde_hold=bisect_target(lambda q:directional(a*hold/TRAIN,b*hold/TRAIN,p,q,.05/3,2,2),min(p,1-p)-.001,.8) if hold else None
                mult.append(dict(id=h,design=design,weight=weight,scenario=name,total_capacity=count+hold,
                                 illustrative_development_games=count,illustrative_untouched_games=hold,
                                 developmental_ESS_E=a*n_dev_scale,developmental_ESS_C=b*n_dev_scale,
                                 developmental_mde_pp=mde*100 if mde is not None else None,
                                 untouched_confirmation_mde_pp=mde_hold*100 if mde_hold is not None else None,
                                 protected_2026=360,adopted="未採用・単純シナリオ。実際の2026分割は固定"))
    for name,rows in [("existing_power_calculation_audit",audits),("power_sensitivity_analysis",power),
                      ("required_sample_size_by_hypothesis",req),("required_games_by_hypothesis",games),
                      ("multiyear_sample_size_scenarios",mult)]:
        pd.DataFrame(rows).to_csv(out/(name+".csv"),index=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    settings=parser.parse_args()
    settings.output.mkdir(parents=True,exist_ok=False)
    estimates=observations(settings.base,settings.output)
    save_planning(settings.base,settings.output,estimates)


if __name__=="__main__":
    main()
