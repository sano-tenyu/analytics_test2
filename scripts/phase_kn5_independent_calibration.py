"""Limited synthetic calibration. The only inputs are a committed design and RNG."""
import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.stats import t


CONFIG = Path(__file__).resolve().parents[1] / "config/K_N5_Independent_Synthetic_Calibration.json"


def wilson_upper(count, total):
    if not total:
        return None
    prob = count / total
    z = 1.96
    return (prob + z*z/(2*total) + z*math.sqrt(prob*(1-prob)/total+z*z/(4*total*total))) / (1+z*z/total)


def design_rows(rng, config, case):
    g_count, t_count = config["games"], config["teams"]
    mode = case["design"]
    lengths = rng.choice(config["slots_by_game"], size=g_count)
    game = np.repeat(np.arange(g_count), lengths)
    within = np.concatenate([np.arange(n) for n in lengths])
    first_team = rng.integers(t_count, size=g_count)
    other_team = (first_team + rng.integers(1, t_count, size=g_count)) % t_count
    team = np.where(within % 2 == 0, first_team[game], other_team[game])
    player = 5*team + rng.integers(5, size=len(game))
    state = rng.integers(4, size=len(game))
    size = len(game)
    covariate = rng.uniform(-1, 1, size)
    # Variables operate in probability points per +0.10 observed U.
    centered = (rng.uniform(-1.7, 1.7, size) if mode == "base" else
                (rng.beta(2, 5, size)-2/7)*5)
    x_true = .25*covariate + .16*(state-1.5)+centered
    game_shock = rng.choice([-1., 1.], size=g_count)
    team_shock = rng.choice([-1., 1.], size=t_count)
    player_shock = rng.choice([-1., 1.], size=t_count*5)
    crossed = mode in {"crossed", "p_error"}
    prob = .35+.03*(state-1.5)+.045*covariate+.038*game_shock[game]+case["true_pp"]*.01*x_true
    if crossed:
        prob += .045*team_shock[team]+.025*player_shock[player]
    outcome = (rng.random(size)<prob).astype(float)
    x_obs = x_true.copy()
    if mode == "p_error":
        # One shared intercept drift per artificial era, measurement error, and
        # outcome/exposure-dependent observability. This changes the estimand.
        era = game // (g_count//3)
        x_obs += rng.normal(0,.55,size) + np.array([-.35, 0., .35])[era]
        missing_probability=np.clip(.18+.14*outcome*np.tanh(x_true)+.06*(era==2),.02,.5)
    else:
        missing_probability = .05 if mode=="base" else .15
    if mode=="thin":
        x_obs = .12*np.tanh(x_obs)+.07*(state-1.5)
    keep = rng.random(size)>=missing_probability
    weight = np.where(covariate>.8, 4., 1.) if mode=="p_error" else np.ones(size)

    # Frozen baseline trim, then local criteria using only observed X and S.
    keep &= (x_obs>=-2.2)&(x_obs<=2.2)
    comparison = np.zeros(size,dtype=bool)
    for cell in range(4):
        idx = np.flatnonzero(keep & (state==cell))
        if len(idx)<20:
            continue
        x=x_obs[idx]
        low, mid, high = np.quantile(x, [.1,.5,.9])
        if high-low<1-1e-12 or np.sum(x<=mid-.5)<5 or np.sum(x>=mid+.5)<5:
            continue
        comparison[idx[(x>=low)&(x<=high)]]=True
    if comparison.sum()<100 or len(np.unique(game[comparison]))<20 or len(np.unique(state[comparison]))<2:
        return None
    g,team,s,x,z,w,y = (v[comparison] for v in (game,team,state,x_obs,covariate,weight,outcome))
    states = np.unique(s)
    whiten = np.sqrt(w)
    design = np.column_stack([x, z, s[:,None]==states[None,:]])*whiten[:,None]
    return design,y*whiten,g,team


def sum_variance(score, ids, n_params):
    _, inv = np.unique(ids, axis=0, return_inverse=True)
    summed = np.bincount(inv, weights=score)
    groups = len(summed)
    if groups<2 or len(score)<=n_params:
        return float("nan"),groups
    df_adj=groups/(groups-1)*(len(score)-1)/(len(score)-n_params)
    return df_adj*float(summed @ summed),groups


def game_cr2(design, inverse, contrast, residual, game):
    """Full-design adjustment with whitened working covariance I.

    Padded blocks share a maximum row count. No absorption shortcut or inversion
    of the full N×N projection matrix is used.
    """
    ids, inv, counts = np.unique(game, return_inverse=True, return_counts=True)
    groups=len(ids)
    if groups<2:
        return np.nan,np.nan
    max_n=int(max(counts))
    pad=np.zeros((groups,max_n,design.shape[1]))
    err=np.zeros((groups,max_n))
    offsets=np.cumsum(counts)-counts
    position=np.arange(len(game))-offsets[inv]  # game sorted by construction
    pad[inv,position]=design
    err[inv,position]=residual
    hat=(pad @ inverse) @ np.swapaxes(pad,1,2)
    values,vectors=np.linalg.eigh(np.eye(max_n)[None,:,:]-hat)
    if (values < 1e-9).any():
        return np.nan,np.nan
    projected=(pad @ contrast)[...,None]
    coords=np.swapaxes(vectors,1,2) @ projected
    adjust=(vectors @ (coords/np.sqrt(values)[...,None]))[...,0]
    variance=float(np.sum(np.sum(adjust*err,axis=1)**2))

    z=(np.swapaxes(pad,1,2) @ adjust[...,None])[...,0]
    gram=np.diag(np.sum(adjust*adjust,axis=1))-(z @ inverse) @ z.T
    square=float(np.sum(gram*gram))
    df=float(np.trace(gram)**2/square) if square>0 else np.nan
    return variance,df


def assess(design,y,game,team,times=None):
    inverse=np.linalg.inv(design.T @ design)
    contrast=inverse[:,0]
    beta=float((design @ contrast) @ y)
    residual=y-design@(inverse@(design.T@y))
    score=(design @ contrast)*residual
    start = time.perf_counter()
    v_g,g=sum_variance(score,game,design.shape[1])
    game_elapsed = time.perf_counter() - start
    start = time.perf_counter()
    v_cr2, df_cr2 = game_cr2(design, inverse, contrast, residual, game)
    cr2_elapsed = time.perf_counter() - start
    start = time.perf_counter()
    v_t,clusters=sum_variance(score,team,design.shape[1])
    v_gt,_=sum_variance(score,np.column_stack([game,team]),design.shape[1])
    if times is not None:
        times["game_CR1"] += game_elapsed
        times["game_CR2_Satt"] += cr2_elapsed
        times["game_team_two_way_CR1"] += game_elapsed + time.perf_counter() - start
    return beta, {
        "game_CR1":(v_g,g-1),
        "game_CR2_Satt":(v_cr2,df_cr2),
        "game_team_two_way_CR1":(v_g+v_t-v_gt,min(g,clusters)-1),
    }


def run(config,frozen_sha):
    reps=config["replicates_per_case"]
    alpha=config["nominal_alpha"]
    methods=config["methods"]
    for case_index,case in enumerate(config["cases"]):
        rng=np.random.default_rng(np.random.SeedSequence([config["seed"],case_index]))
        accepted=0
        draws={key:[] for key in methods}
        times={key:0. for key in methods}
        truth=case["true_pp"]
        elapsed=time.monotonic()
        for _ in range(reps):
            data=design_rows(rng,config,case)
            if data is None:
                continue
            accepted+=1
            try:
                beta,results=assess(*data,times=times)
            except np.linalg.LinAlgError:
                continue
            for method,(variance,df) in results.items():
                if not (math.isfinite(variance) and math.isfinite(df) and variance>0 and df>0):
                    continue
                margin=100*t.ppf(1-alpha/2,df)*math.sqrt(variance)
                estimate=100*beta
                draws[method].append((estimate,estimate-margin,estimate+margin,df,len(data[1])))
        end=time.monotonic()
        for method in methods:
            result=draws[method]
            n=len(result)
            rejection=sum(lo>0 or hi<0 for _,lo,hi,_,_ in result)
            covered=sum(lo<=truth<=hi for _,lo,hi,_,_ in result)
            expected_direction=sum(lo>0 if truth>0 else hi<0 for _,lo,hi,_,_ in result) if truth else None
            yield dict(case=case["id"],design=case["design"],method=method,truth_pp=truth,replicates=reps,
                support_pass=accepted,successful=n,success_rate=n/reps,
                rejected_zero=rejection,zero_rejection_all=rejection/reps,
                rejection_wilson_upper=wilson_upper(rejection,reps) if n else None,
                covered=covered,coverage_all=covered/reps,
                coverage_success=covered/n if n else None,
                sign_correct_power_all=expected_direction/reps if truth else None,
                bias_pp=sum(a-truth for a,*_ in result)/n if n else None,
                mean_df=sum(x[3] for x in result)/n if n else None,
                mean_selected_rows=sum(x[4] for x in result)/n if n else None,
                case_elapsed_seconds_shared=round(end-elapsed,3),
                variance_elapsed_seconds=round(times[method],4),config_sha256=frozen_sha,
                metric_scope=("latent-slope sensitivity under error/selection" if case["design"]=="p_error"
                else "support-abstention only" if case["design"]=="thin" else "synthetic statistical calibration"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True,help="New CSV path, exclusive write")
    parser.add_argument("--config",type=Path,default=CONFIG)
    cli=parser.parse_args()
    contents=cli.config.read_bytes()
    config=json.loads(contents)
    result=run(config,hashlib.sha256(contents).hexdigest())
    with cli.out.open("x",encoding="utf-8",newline="") as stream:
        first=next(result)
        writer=csv.DictWriter(stream,list(first))
        writer.writeheader()
        writer.writerow(first)
        writer.writerows(result)


if __name__=="__main__":
    main()
