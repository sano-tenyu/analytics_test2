"""Feature families, experiment grid, and selection rules fixed before validation."""
from baseline_models.design import OUTCOMES, SETS, SEED, candidates as g_candidates

VERSION = "H1_forward_paired"
PRIMARY = ("Y2", "Y4")
WINDOWS = (1, 3, 5)
RECENT = ("reached", "hit", "strikeout", "hr", "runs")
TIMING = {
    "recent": "Strictly earlier completed PA, same game and batting team",
    "pitcher": "Earlier observed PA with same game, fielding team and pitcher; no mixed pitcher attribution",
    "halves": "Previous ended offensive/defensive half, same game, keyed by half index minus 2/1",
    "path": "Earlier recorded PA start scoreboard, current offensive perspective",
    "metrics": "Confirmed earlier same-team PA WPA, fold-specific earlier RE24, or same-team prior start WE",
    "interventions": "Strictly earlier PA only; confirmed runner events or observed start pitcher identity change",
    "age": "Number of prior completed PA since observed event; zero means immediately prior",
}
FAMILY_ID = dict(zip(TIMING, ["H1", "H2", "H3", "H4", "H5", "H6", "H7"]))
HALF_COLUMNS = {
    "prev_offensive_inning_runs": (-2, "runs_scored"),
    "prev_offensive_inning_3up3down": (-2, "three_up_three_down_flag"),
    "prev_offensive_inning_risp_lob": (-2, "risp_left_on_base"),
    "prev_defensive_inning_runs_allowed": (-1, "runs_scored"),
    "prev_defensive_inning_3up3down": (-1, "three_up_three_down_flag"),
    "prev_defensive_inning_strikeouts": (-1, "strikeouts"),
    "prev_defensive_inning_pitches": (-1, "actual_pitch_count"),
    "prev_defensive_inning_risp": (-1, "risp"),
}
FAMILIES = {
    "recent": [f"h_{v}_{n}" for n in WINDOWS for v in RECENT] + ["h_reach_streak", "h_out_streak", "h_walk_1", "h_gidp_1"],
    "pitcher": ["h_pitcher_k_streak", "h_pitcher_hits_3", "h_pitcher_walks_3", "h_pitcher_runs_3", "h_pitcher_pitch_count_3", "h_pitcher_speed_delta", "h_pitcher_zone_delta", "h_pitcher_last_error"],
    "halves": list(HALF_COLUMNS) + ["h_escaped_risp"],
    "path": ["h_prior_max_deficit", "h_prior_max_lead", "h_prior_ties", "h_prior_take_lead", "h_prior_reverse", "h_prior_scored_first", "h_prior_score_step", "h_prior_conceded_step"],
    "metrics": [f"h_{v}_{n}" for n in WINDOWS for v in ("wpa", "re24", "we_change")],
    "interventions": ["h_error_1", "h_bunt_1", "h_cs_prior_interval", "h_wp_prior_interval", "h_pitch_change_prior", "h_pitch_change_mid_half_prior"],
    "age": ["h_age_hr", "h_age_error", "h_age_reach", "h_age_run", "h_age_pitch_change", "h_age_off_3up"],
}
F_FIVE = {10: "h_first_risp_formation_pitches", 20: "h_reach_streak", 21: "h_pitcher_k_streak", 26: "h_hr_1", 27: "h_batter_two_outs"}
HSETS = {
    "H0": [],
    "H1": FAMILIES["recent"] + FAMILIES["pitcher"][:3],
    "H2": FAMILIES["halves"],
    "H3": FAMILIES["path"] + FAMILIES["metrics"],
    "H4": FAMILIES["interventions"] + ["h_pitcher_last_error", "h_age_pitch_change"],
}
HSETS["H5"] = list(dict.fromkeys(sum((HSETS[f"H{i}"] for i in range(1, 5)), [])))
HSETS["H6"] = list(dict.fromkeys(sum(FAMILIES.values(), []) + list(F_FIVE.values())))
HSETS["H7"] = list(F_FIVE.values())
for n in WINDOWS:
    HSETS[f"L{n}"] = [f"h_{v}_{n}" for v in RECENT]
HSETS["no_WPA_RE24"] = [c for c in HSETS["H5"] if not c.startswith(("h_wpa_", "h_re24_"))]
for family, cols in FAMILIES.items():
    HSETS["omit_" + family] = [c for c in HSETS["H6"] if c not in cols]
HSETS["complete_probe"] = HSETS["L5"] + ["h_wpa_5", "h_re24_5"]
for i, c in F_FIVE.items():
    HSETS[f"F{i}"] = [c]

# Auxiliary outcomes are separate from G's five PA outcomes.
Y_SPECS = {**OUTCOMES,
    "F21_K": dict(column="Y_current_pa_strikeout", kind="binary", priority="exploratory"),
    "F26_Swing": dict(column="Y_first_pitch_swing", kind="binary", priority="exploratory"),
    "F27_Chase": dict(column="Y_chase_pct", kind="ratio", priority="exploratory"),
}
F_TARGET = {10:"Y4", 20:"Y1", 21:"F21_K", 26:"F26_Swing", 27:"F27_Chase"}


def grid(y):
    kind = Y_SPECS[y]["kind"]
    rows = []
    def add(s, h, family, cohort="common", tune="base"):
        if family == "dummy":
            param = 0
        elif family == "hist":
            param = 15 if tune == "flex" else 7
        else:
            param = (10. if kind == "count" else .1) if tune == "flex" else 1.
        rows.append(dict(s=s, h=h, family=family, cohort=cohort, tune=tune, param=param,
                         model_id=f"{cohort}_{s}_{h}_{family}_{tune}"))
    add("none","H0","dummy")
    if y in PRIMARY:
        for family in ("linear", "hist"):
            for h in [f"H{i}" for i in range(8)]:
                add("S0",h,family)
            for h in ("H0", "H5"):
                add("S0",h,family,tune="flex")
                add("S2",h,family)
        for h in ("H0", "H5"):
            add("S3",h,"hist")
        for h in ["L1","L3","L5","no_WPA_RE24","complete_probe"] + ["omit_" + f for f in FAMILIES]:
            add("S0",h,"hist")
        for h in ("H0", "complete_probe"):
            add("S0",h,"hist",cohort="complete")
    else:
        for family in ("linear", "hist") if kind != "ratio" else ("linear",):
            for h in ["H0","H1","H5","H7"] if y in OUTCOMES else ["H0"]:
                add("S0",h,family)
    for n, target in F_TARGET.items():
        if target == y:
            add("S0",f"F{n}","hist" if kind != "ratio" else "linear",cohort="original_F")
            add("S0","H0","hist" if kind != "ratio" else "linear",cohort="original_F")
    return rows


def paired_base(spec, grid_rows):
    return next(r for r in grid_rows if all(r[k] == spec[k] for k in ["s","family","cohort","tune"]) and r["h"] == "H0")


def features(spec):
    return SETS[spec["s"]] + HSETS[spec["h"]]
