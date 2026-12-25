"""Prepare sealed K-R3-5 inputs and strictly lagged pitcher features."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

import joblib
import numpy as np
import pandas as pd

BASE = Path("/Users/tenyu/dataのコピー/research_pa_2026_build")
R2 = BASE / "phase_k_r3_2_r_reconstruction_20261219"
R3 = BASE / "phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3"
R4 = BASE / "phase_k_r3_4_vector_momentum_analysis_20261225"
R6 = BASE / "phase_k_r3_6_composite_formula_design_20261224"
DATA = R2 / "05_reconstructed_datasets_v2"
SEED = 20261225
KEY = ["game_pk", "at_bat_number"]
NAMES = ["pitcher_appearance_events", "pitcher_appearances", "pitcher_appearance_context",
         "pitcher_appearance_outcomes", "pitcher_appearance_history", "pitcher_appearance_pa_map",
         "pitcher_previous_attack", "offensive_half_innings", "official_boxscore_comparison"]
INPUTS = [DATA / f"{x}.csv.gz" for x in NAMES] + [R6 / "RE_reference.csv",
          R3 / "hypothesis_final_status.csv", R4 / "allowed_games.csv",
          *[R6 / f"LI_reference_{x}" for x in ["fine.csv","parent.csv","overall.json"]]]
STATE = ["inning","margin","outs","base","half","RE","WE","LI","in_stint_pitches",
         "pitcher_prior_K","pitcher_prior_BB","pitcher_prior_ERA","pitcher_prior_pitches7",
         "pitcher_rest","batter_prior_reach","batter_prior_K","official_starter","venue"]
BASIC = ["inning","margin","outs","base","half","RE","WE","LI","official_starter","venue"]
AP_STATE = [x for x in STATE if x != "in_stint_pitches"]
REACH = {"single","double","triple","home_run","walk","hit_by_pitch"}
K = {"strikeout","strikeout_double_play"}
PQ = [
    ("01","本人履歴と投球結果","PA","reach","PM05:PM00"),
    ("02","本人履歴と投球行動","pitch","velocity","PM08:PM00"),
    ("03","連続成功・失敗の種類","PA","strikeout","streak:0"),
    ("04","ピンチ脱出","PA","reach","escape:0"),
    ("05","味方攻撃","appearance","reach_first","PM11:PM00"),
    ("06","交代と履歴効果","PA","reach","交代局面の記述"),
    ("07","前任から後続","appearance","reach_first","PM12:PM00"),
    ("08","直近登板の履歴","appearance","zero","PM13:PM00"),
    ("09","先発・救援","PA","reach","role subgroup"),
    ("10","能力・疲労調整","PA","reach","basic and full"),
    ("11","登板内持続性","PA and pitch","reach and velocity","h1–5"),
    ("12","登板間持続性","appearance","zero","h1–5"),
    ("13","蓄積・増幅・反転","PA","reach","PM06:PM05 and descriptive"),
    ("14","スカラーとベクトル","PA","reach","PM05:PM02"),
    ("15","本人とチーム","PA","reach","PM05:PM03"),
]


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def save(output, name, frame):
    pd.DataFrame(frame).to_csv(output / name, index=False)


def seal(output):
    assert git("branch", "--show-current") == "development_20"
    assert not git("--no-optional-locks", "status", "--porcelain")
    subprocess.run(["git", "merge-base", "--is-ancestor", "development_19", "HEAD"], check=True)
    split = pd.read_csv(BASE / "metric_build_20261127/game_split_2026.csv", usecols=["game_pk","dataset_split"])
    assert split.game_pk.is_unique
    assert split.dataset_split.value_counts().to_dict() == {"train":1705,"validation":364,"test":360}
    allowed = pd.read_csv(R4 / "allowed_games.csv")
    assert allowed.game_pk.is_unique and len(allowed.merge(split, on=["game_pk","dataset_split"])) == 2069
    assert set(allowed.game_pk) == set(split.loc[split.dataset_split.ne("test"), "game_pk"])
    assert json.loads((R2 / "13_final_audit/final_audit.json").read_text())["final360_content_reads"] == 0
    prior = json.loads((R4 / "analysis_contract.json").read_text())
    previous = pd.read_csv(R4 / "artifact_manifest.csv").query("scope == 'output'")
    hashes = {str(R4 / x.path): x.sha256 for x in previous.itertuples()}
    hashes.update(prior["upstream"])
    for name, digest in hashes.items():
        assert sha(Path(name)) == digest, name
    hashes.update({str(x): sha(x) for x in INPUTS})
    output.mkdir(exist_ok=False)
    plan = dict(branch=git("branch","--show-current"), head=git("rev-parse","HEAD"),
                main=git("rev-parse","main"), previous=git("rev-parse","development_19"),
                seed=SEED, warmup=prior["reference"], hashes=hashes,
                split={"train":1705,"validation":364,"protected":360}, final360_reads=0,
                origins={"PA":"first pitch, pure completed PA, 5 prior contiguous pure PA",
                         "pitch":"pitch start, 5 physical previous pitches; reproducible every fourth row",
                         "appearance":"entry or before first physical pitch, kept distinct"},
                clocks={"PA":list(range(1,11)),"pitch":[1,2,3,4,5,6,8,10,12,16,20],
                        "appearance":list(range(1,6))},
                models="fixed matched linear C=1/Ridge alpha=1, HistGB sensitivity; no validation tuning",
                comparison="families PA, pitch, appearance, within-horizon 1–5, auxiliary 6+, associations",
                metrics="binary log loss and continuous RMSE; game cluster pairs, pitcher cluster sensitivity",
                bounds="0.5% relative loss scale descriptive benchmark; not an equivalence margin",
                sampling="contiguous histories, no fill of unavailable endpoints, 100 representative game refits",
                metrics_reference="inherit early 328 RE map; early 328 also scale W and R; later train for model")
    dump(output / "analysis_contract.json", plan)
    allowed.to_csv(output / "allowed_games.csv", index=False)
    save(output,"PQ_registry.csv",[dict(id=f"PQ{i}", question=q, unit=u, target=y, comparison=cmp,
          null="conditional difference or loss increment equals zero",
          alternative="conditional difference nonzero or paired loss decreases",
          inference="95% cluster CI and BH within family", practical="relative loss ±0.5% for orientation only")
          for i,q,u,y,cmp in PQ])
    return plan, allowed


def read(name, allowed, columns=None):
    d = pd.read_csv(DATA / f"{name}.csv.gz", low_memory=False, usecols=columns)
    assert d.game_pk.notna().all() and set(d.game_pk) <= set(allowed.game_pk), name
    return d


def add_lags(d, group, columns, n):
    series = d.groupby(group, sort=False)[columns]
    lag = [series.shift(k).add_suffix(f"_L{k}") for k in range(1,n+1)]
    return pd.concat([d,*lag],axis=1)


def state(d, ability, batter):
    d = d.copy()
    d["margin"] = (d.home_before - d.away_before) * np.where(d.inning_half.eq("top"),1,-1)
    d["WE"] = d.home_WE_before.where(d.inning_half.eq("top"),1-d.home_WE_before)
    d["half"], d["outs"], d["venue"] = d.inning_half, d.outs_before, d.venue_id
    d = d.merge(ability,on="appearance_id",how="left",validate="many_to_one")
    return d.merge(batter,on=["batter_id","game_date"],how="left",validate="many_to_one")


def prior_rates(a, h, pa):
    ability = a[["appearance_id","official_starter"]].merge(h,on="appearance_id",validate="one_to_one")
    for alias,col in [("K","season_strikeOuts"),("BB","season_baseOnBalls")]:
        ability[f"pitcher_prior_{alias}"] = ability[col] / ability.season_battersFaced.replace(0,np.nan)
    ability = ability.rename(columns={"season_ERA":"pitcher_prior_ERA","prior_7d_pitches":"pitcher_prior_pitches7",
                                      "days_since_prior":"pitcher_rest"})
    acols = [x for x in STATE if x.startswith("pitcher_")] + ["appearance_id","official_starter"]
    b = pa.groupby(["batter_id","game_date"]).agg(n=("event_id","size"),reach=("reach","sum"),
                                                    K=("strikeout","sum")).sort_index().reset_index()
    counts = b[["n","reach","K"]]
    pre = b.groupby("batter_id")[["n","reach","K"]].cumsum() - counts
    b["batter_prior_reach"] = pre.reach / pre.n.replace(0,np.nan)
    b["batter_prior_K"] = pre.K / pre.n.replace(0,np.nan)
    return ability[acols], b[["batter_id","game_date","batter_prior_reach","batter_prior_K"]]


def physical_state(e, reference):
    for suffix in ["before","after"]:
        cols = [f"runner_{i}_{suffix}" for i in [1,2,3]]
        base = e[cols].notna().astype("int8").astype(str).agg("".join,axis=1)
        key = e[f"outs_{suffix}"].astype(str)+"_"+base
        e[f"RE_{suffix}"] = key.map(reference).where(e.state_replay_confirmed & e.inning.le(9))
        if suffix == "after":
            e.loc[e.outs_after.eq(3) & e.state_replay_confirmed,"RE_after"] = 0
        else:
            e["base"] = base
    e["RE"] = e.RE_before
    fine = pd.read_csv(R6/"LI_reference_fine.csv",index_col=0)
    parent = pd.read_csv(R6/"LI_reference_parent.csv",index_col=0).iloc[:,0]
    overall = json.loads((R6/"LI_reference_overall.json").read_text())["mean_absolute_WPA"]
    margin = (e.home_before-e.away_before)*np.where(e.inning_half.eq("top"),-1,1)
    parent_key = e.inning.clip(upper=10).astype(str)+"|"+margin.clip(-5,5).astype(str)+"|"+e.outs_before.astype(str)
    fine_key = parent_key+"|"+e.base
    n = fine_key.map(fine["size"]).fillna(0)
    e["LI"] = ((n*fine_key.map(fine["mean"]).fillna(0)+30*parent_key.map(parent).fillna(overall))/(n+30)/overall).where(e.state_replay_confirmed)
    e["risp"] = e.runner_2_before.notna() | e.runner_3_before.notna()
    return e


def build_pa(e, a, mapping, history, warmup):
    terminal = e[e.pa_terminal].copy()
    assert not terminal.duplicated(KEY).any()
    terminal["reach"] = terminal.pa_result.isin(REACH).astype(float)
    terminal["strikeout"] = terminal.pa_result.isin(K).astype(float)
    terminal["hit"] = terminal.pa_result.isin(["single","double","triple","home_run"]).astype(float)
    terminal["walk"] = terminal.pa_result.isin(["walk","intent_walk","hit_by_pitch"]).astype(float)
    terminal["outcome_out"] = terminal.outs_after.gt(terminal.outs_before).astype(float)
    pitch = e[e.is_physical_pitch].copy()
    pitch["in_stint_pitches"] = pitch.groupby("appearance_id").cumcount()
    first = pitch.drop_duplicates(KEY).copy()
    safe = mapping.loc[~mapping.mixed_pitcher & mapping.actual_terminal_pitcher, KEY+["appearance_id"]]
    safe = safe.drop_duplicates()
    first = first.merge(safe.assign(pure=True),on=KEY+["appearance_id"],how="left",validate="one_to_one")
    g = e.groupby(KEY,sort=False)
    bundle = g.agg(runs=("runs_scored","sum"),confirmed=("state_replay_confirmed","all"),
                   pitches=("is_physical_pitch","sum"),risp_any=("risp","max")).reset_index()
    rk = terminal.groupby("appearance_id").cumcount()
    terminal["pa_rank"] = rk
    last = terminal[KEY+["appearance_id","event_order","pa_rank","reach","strikeout","hit","walk",
                        "outcome_out","RE_after","home_WE_after","outs_after","pa_result","home_after","away_after"]].rename(
                        columns={"event_order":"end_order","appearance_id":"terminal_appearance"})
    keep = KEY+["appearance_id","event_order","game_date","dataset_split","batter_id","pitcher_id",
                "fielding_team_id","half_id","half_index","segment_id","inning","inning_half","venue_id",
                "home_before","away_before","home_WE_before","RE_before","RE","LI","outs_before",
                "base","in_stint_pitches","pure"]
    pa = first[keep].merge(last,on=KEY,how="right",validate="one_to_one").merge(bundle,on=KEY,validate="one_to_one")
    # Unpitched / mixed PA still occupies its true terminal rank and cannot silently shift horizons.
    pa["pure"] = pa.pure.eq(True) & pa.appearance_id.eq(pa.terminal_appearance) & pa.confirmed
    pa["runs"] = pa.home_after + pa.away_after - pa.home_before - pa.away_before
    sign = np.where(pa.inning_half.eq("top"),1,-1)
    pa["W_raw"] = ((pa.home_WE_after-pa.home_WE_before)*sign).where(pa.pure)
    pa["R_raw"] = (pa.RE_before-pa.RE_after-pa.runs).where(pa.pure)
    early = pa.game_date.le(warmup) & pa.dataset_split.eq("train")
    scale = {x: float(pa.loc[early,f"{x}_raw"].std(ddof=0)) for x in ["W","R"]}
    for col,s in scale.items():
        pa[col] = pa[f"{col}_raw"]/s
    pa["LI_R"] = pa.R*np.sqrt(pa.LI.clip(lower=0))
    pa = pa.sort_values(["game_pk","end_order"]).reset_index(drop=True)
    for x in ["reach","strikeout","hit","walk","outcome_out"]:
        pa[x] = pa[x].where(pa.pure)
    ability, batter = prior_rates(a, history, terminal)
    pa = state(pa,ability,batter).sort_values(["game_pk","end_order"]).reset_index(drop=True)
    pa["prior_terminal"] = pa.groupby("terminal_appearance").end_order.shift()
    pseq = pa.groupby("terminal_appearance")
    for name in ["reach","strikeout","runs"]:
        eligible_outcome = pa[name].where(pa.pure)
        for k in range(1,11):
            pa[f"{name}_h{k}"] = eligible_outcome.groupby(pa.terminal_appearance).shift(1-k)
    for k in range(1,11):
        pa[f"target_pa_h{k}"] = pseq.at_bat_number.shift(1-k)
        pa[f"target_order_h{k}"] = pseq.event_order.shift(1-k)
    lagged = ["W","R","hit","walk","strikeout","reach","outcome_out","LI_R"]
    pa = add_lags(pa,"terminal_appearance",lagged,5)
    team = add_lags(pa[["game_pk","fielding_team_id","W","R"]],["game_pk","fielding_team_id"],["W","R"],5)
    for c in [x for x in team if "_L" in x]:
        pa["team_"+c] = team[c]
    # Last earlier qualifying defensive segment is known only after its completion.
    ends = pa.loc[pa.outs_after.eq(3),["segment_id","terminal_appearance","end_order"]]
    seg = pa.groupby("segment_id").agg(seg_runs=("runs","sum"),seg_risp=("risp_any","max"),
                                      seg_confirmed=("confirmed","all")).reset_index()
    ends = ends.merge(seg,on="segment_id",validate="many_to_one")
    pa["escape"] = np.nan
    indexes_by_app = pa.groupby("terminal_appearance").groups
    for app,x in ends.groupby("terminal_appearance"):
        ix = indexes_by_app[app]
        indexes = np.searchsorted(x.end_order.to_numpy(),pa.loc[ix,"event_order"].to_numpy(),side="left")-1
        valid = (indexes>=0) & pa.loc[ix,"event_order"].notna().to_numpy()
        q = x.iloc[indexes[valid]]
        pa.loc[ix[valid],"escape"] = (q.seg_risp & q.seg_runs.eq(0)).astype(float).where(q.seg_confirmed).to_numpy()
    return pa, pitch, ability, batter, scale


def components(d, prefix=""):
    d = d.copy()
    for k in ["W","R"]:
        cols = [f"{prefix}{k}_L{i}" for i in range(1,6)]
        lag = d[cols].to_numpy(dtype=float)
        d[f"{prefix}{k}5"] = lag @ (.7 ** np.arange(5))
        d[f"{prefix}{k}pos"] = np.maximum(lag,0) @ (.7 ** np.arange(5))
        d[f"{prefix}{k}neg"] = np.maximum(-lag,0) @ (.7 ** np.arange(5))
    d[prefix+"F"] = (d[prefix+"W5"]+d[prefix+"R5"])/2
    return d


def build_appearance(a, sources, pa, pitch, ability, batter):
    c, y, attack = (sources[k] for k in ["pitcher_appearance_context","pitcher_appearance_outcomes","pitcher_previous_attack"])
    keep_a = ["appearance_id","game_pk","dataset_split","game_date","pitcher_id","pitching_team_id","venue_id",
              "official_numberOfPitches","official_battersFaced","official_outs","official_earnedRuns"]
    d = a[keep_a].merge(c.drop(columns=["venue_id","venue_name"]),on=["game_pk","appearance_id"],validate="one_to_one")
    d = d.merge(y.drop(columns="entry_margin"),on=["game_pk","appearance_id"],validate="one_to_one")
    d = d.merge(ability,on="appearance_id",validate="one_to_one")
    d["batter_id"] = d.entry_batter_id
    d = d.merge(batter,on=["batter_id","game_date"],how="left",validate="many_to_one")
    d["inning"],d["half"],d["margin"],d["outs"],d["venue"] = d.entry_inning,d.entry_half,d.entry_margin,d.entry_outs,d.venue_id
    d["base"] = d[[f"entry_runner_{i}" for i in [1,2,3]]].notna().astype("int8").astype(str).agg("".join,axis=1)
    d["WE"] = d.entry_pitcher_side_WE
    pfirst = pitch.drop_duplicates("appearance_id").set_index("appearance_id")
    same = d.entry_event_order.eq(d.appearance_id.map(pfirst.event_order))
    d["RE"] = d.appearance_id.map(pfirst.RE).where(same)
    d["LI"] = d.appearance_id.map(pfirst.LI).where(same)
    d["first_velocity"] = d.appearance_id.map(pfirst.release_speed_mph)
    first_pa = pa[pa.pa_rank.eq(0)].set_index("terminal_appearance")
    d["reach_first"] = d.appearance_id.map(first_pa.reach)
    d["zero"] = d.observed_zero_runs.astype(float).where(d.observed_opponent_runs_during.notna())
    d["prev_attack_id"] = d.previous_attack_half_id
    attack = attack.loc[attack.completed_three_outs,["appearance_id","last_event_order","runs","reached","hits","pa_count","attack_duration_seconds"]]
    attack = attack.rename(columns={x:"attack_"+x for x in attack.columns if x!="appearance_id"})
    d = d.merge(attack,on="appearance_id",how="left",validate="one_to_one")
    attack_features = ["attack_runs","attack_reached","attack_hits","attack_pa_count","attack_attack_duration_seconds"]
    valid_attack = d.attack_last_event_order.lt(d.entry_event_order)
    d[attack_features] = d[attack_features].where(valid_attack)
    for k in ["W","R"]:
        w = pa.groupby("half_id")[k].sum(min_count=1)
        observed = pa.groupby("half_id")[k].count().eq(pa.groupby("half_id").size())
        d[f"attack_{k}"] = -d.prev_attack_id.map(w.where(observed)).where(valid_attack)
    sums = pa.groupby("terminal_appearance").agg(W=("W",lambda x:x.sum(min_count=len(x))),
                                                   R=("R",lambda x:x.sum(min_count=len(x))),
                                                   prior_K=("strikeout","sum"),prior_runs=("runs","sum"))
    d = d.merge(sums,left_on="appearance_id",right_index=True,how="left",validate="one_to_one")
    d = d.sort_values(["game_pk","pitching_team_id","entry_event_order"]).reset_index(drop=True)
    g = d.groupby(["game_pk","pitching_team_id"],sort=False)
    d["predecessor_id"] = g.appearance_id.shift()
    valid_prev = g.exit_event_order.shift().lt(d.entry_event_order)
    d["predecessor_exit"] = g.exit_event_order.shift().where(valid_prev)
    for k in ["W","R","zero","prior_K","prior_runs"]:
        d[f"previous_{k}"] = g[k].shift().where(valid_prev)
    d["entry_ts"] = pd.to_datetime(d.entry_time,utc=True,format="mixed",errors="coerce")
    d["exit_ts"] = pd.to_datetime(d.exit_time,utc=True,format="mixed",errors="coerce")
    d = d.sort_values(["pitcher_id","entry_ts","game_pk"]).reset_index(drop=True)
    clock = d.groupby("pitcher_id",sort=False)
    for k in range(1,6):
        earlier = clock.exit_ts.shift(k).lt(d.entry_ts)
        for col in ["zero","prior_runs","prior_K","W","R"]:
            d[f"app_{col}_L{k}"] = clock[col].shift(k).where(earlier)
        target = clock.appearance_id.shift(1-k)
        in_split = clock.dataset_split.shift(1-k).eq(d.dataset_split) & clock.entry_ts.shift(1-k).notna() & d.entry_ts.notna()
        d[f"target_appearance_h{k}"] = target.where(in_split)
        d[f"zero_h{k}"] = clock.zero.shift(1-k).where(in_split)
        d[f"days_h{k}"] = (clock.entry_ts.shift(1-k)-d.entry_ts).dt.total_seconds().div(86400).where(in_split)
    for k in range(1,6):
        d[f"prior_exit_L{k}"] = clock.exit_ts.shift(k)
    d["streak2"] = (d.app_zero_L1.eq(1) & d.app_zero_L2.eq(1)).astype(float).where(d[["app_zero_L1","app_zero_L2"]].notna().all(axis=1))
    return d


def decorate_pa(pa):
    d = components(components(pa),"team_")
    for k in ["hit","walk","strikeout","reach","outcome_out"]:
        cols = [f"{k}_L{i}" for i in range(1,6)]
        d[f"{k}5"] = d[cols].sum(axis=1,min_count=5)
        d[f"{k}_streak2"] = d[cols[:2]].eq(1).all(axis=1).astype(float).where(d[cols[:2]].notna().all(axis=1))
    xy = d[[f"{k}_L{i}" for i in range(5,0,-1) for k in ("W","R")]].to_numpy().reshape(-1,5,2)
    path = np.cumsum(xy,axis=1)
    step = np.linalg.norm(xy,axis=2)
    d["path_length"] = step.sum(axis=1)
    d["norm"] = np.linalg.norm(path[:,-1],axis=1)
    d["path_eff"] = d.norm/d.path_length.replace(0,np.nan)
    inner = np.sum(xy[:,1:,:]*xy[:,:-1,:],axis=2)
    d["reversals"] = (inner<0).sum(axis=1).astype(float)
    d["reversals"] = d.reversals.where(d.path_length.notna())
    d["W_sd"],d["R_sd"] = np.std(xy,axis=1).T
    d["LI_R5"] = d[[f"LI_R_L{i}" for i in range(1,6)]].sum(axis=1,min_count=5)
    d["five_valid"] = d.pure & d[["W5","R5"]].notna().all(axis=1) & d.prior_terminal.lt(d.event_order)
    d["margin2"] = d.margin ** 2
    d["WE_u"] = 4*d.WE*(1-d.WE)
    return d


def build_pitch(pitch, ability, batter, pa):
    p = state(pitch,ability,batter)
    p = p.sort_values(["game_pk","event_order"]).reset_index(drop=True)
    p["velocity"] = p.release_speed_mph
    p["fastball"] = p.pitch_type.isin(["FF","SI","FC"]).astype(float).where(p.pitch_type.notna())
    p["zone"] = p.in_zone.astype(float).where(p.zone_known.eq(True))
    p["swing"] = p.swings.astype(float).where(p.swing_trials.eq(1) & p.statcast_matched)
    p["whiff"] = p.whiffs.astype(float).where(p.swing.eq(1))
    p["chase"] = p.chases.astype(float).where(p.swing_trials.eq(1) & p.out_zone.eq(True) & p.statcast_matched)
    p["plate_abs"] = p.plate_x.abs()
    p["pitch_type_conditional"] = p.pitch_type
    p["PA_key"] = p.at_bat_number
    cols = ["W5","R5","F","team_W5","team_R5","hit5","strikeout5","walk5","five_valid","escape"]
    p = p.merge(pa[KEY+cols],on=KEY,how="left",validate="many_to_one")
    p[cols] = p[cols].where(p.five_valid.eq(True))
    p = add_lags(p,"appearance_id",["velocity","fastball","zone","plate_abs"],5)
    for k in ["velocity","fastball","zone","plate_abs"]:
        p[k+"_lag5"] = p[[f"{k}_L{i}" for i in range(1,6)]].mean(axis=1,skipna=False)
    # Pitches missing velocity or swing remain positions in the chronology.
    grp = p.groupby("appearance_id",sort=False)
    p["previous_pitch_order"] = grp.event_order.shift()
    p["same_pitch_gap"] = (pd.to_datetime(p.start_time,utc=True,format="mixed",errors="coerce") -
                          pd.to_datetime(grp.end_time.shift(),utc=True,format="mixed",errors="coerce")).dt.total_seconds()
    p["same_pitch_gap"] = p.same_pitch_gap.where(p.same_pitch_gap.ge(0))
    for k in [1,2,3,4,5,6,8,10,12,16,20]:
        for y in ["velocity","fastball","zone","swing"]:
            p[f"{y}_h{k}"] = grp[y].shift(1-k)
        p[f"target_pitch_h{k}"] = grp.event_order.shift(1-k)
    p = p.loc[p.in_stint_pitches.ge(5)&p.in_stint_pitches.mod(4).eq(1)&p.state_replay_confirmed].copy()
    return p


def prepare(output):
    contract = json.loads((output/"analysis_contract.json").read_text())
    assert git("branch","--show-current")==contract["branch"]
    allowed = pd.read_csv(output/"allowed_games.csv")
    assert len(allowed)==2069 and sha(R4/"allowed_games.csv")==contract["hashes"][str(R4/"allowed_games.csv")]
    # The inherited contract already hashes the entire verified phase-6 reference archive.
    for f in INPUTS:
        if str(f) not in contract["hashes"]:
            # Existing early reference inputs are registered before inspecting any new predictions.
            contract["hashes"][str(f)] = sha(f)
        assert sha(f)==contract["hashes"][str(f)]
    dump(output/"analysis_contract.json",contract)
    sources = {name: read(name,allowed) for name in NAMES}
    e = sources["pitcher_appearance_events"].merge(allowed,on="game_pk",validate="many_to_one")
    e = e.sort_values(["game_pk","event_order"]).reset_index(drop=True)
    assert not e.duplicated(["game_pk","event_order"]).any() and e.event_id.is_unique
    box = sources["official_boxscore_comparison"]
    save(output,"official_comparison.csv",box.groupby(["metric","status"]).size().reset_index(name="rows"))
    refs = pd.read_csv(R6/"RE_reference.csv",index_col=0)["mean"]
    e = physical_state(e,refs)
    a = sources["pitcher_appearances"]
    pa,pitch,ability,batter,scale = build_pa(e,a,sources["pitcher_appearance_pa_map"],
                                            sources["pitcher_appearance_history"],contract["warmup"])
    app = build_appearance(a,sources,pa,pitch,ability,batter)
    pa = decorate_pa(pa)
    pitch = build_pitch(pitch,ability,batter,pa)
    raw_audit = e.groupby("dataset_split").agg(games=("game_pk","nunique"),events=("event_id","size"),
           physical_pitches=("is_physical_pitch","sum"),completed_PA=("pa_terminal","sum")).reset_index()
    raw_audit = raw_audit.merge(a.groupby("dataset_split").agg(appearances=("appearance_id","size"),
                     pitchers=("pitcher_id","nunique")).reset_index(),on="dataset_split")
    raw_audit["warmup_games"] = raw_audit.dataset_split.map(allowed.loc[allowed.game_date.le(contract["warmup"])].groupby("dataset_split").size()).fillna(0)
    save(output,"source_counts.csv",raw_audit)
    dump(output/"reference_scales.json",scale)
    save(output,"exclusions.csv",pd.DataFrame([
        dict(split=k, raw_pa=len(x), pure=int(x.pure.sum()), five=int(x.five_valid.sum()),
             postreference_five=int((x.five_valid & x.game_date.gt(contract["warmup"])).sum()))
        for k,x in pa.groupby("dataset_split")]))
    for name,data in [("pa",pa),("pitch",pitch),("appearance",app)]:
        keep = [x for x in data.columns if x not in ["description","runner_tokens_before","runner_tokens_after","runner_owners_before"]]
        joblib.dump(data[keep],output/f"{name}_features.joblib",compress=1)
        save(output,f"{name}_missingness.csv",data[keep].isna().groupby(data.dataset_split).mean().T.reset_index())
    print("ready",len(pa),len(pitch),len(app),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--stage",choices=["seal","prepare"],required=True)
    args = parser.parse_args()
    globals()[args.stage](args.output)
