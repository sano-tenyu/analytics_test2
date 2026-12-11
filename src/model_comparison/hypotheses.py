"""Reviewed F-to-H bridge. Related predictors are not original-hypothesis retests."""
import pandas as pd
from history_models.design import HSETS,F_TARGET

LINKS={
1:(["prev_offensive_inning_3up3down"],"half-origin contrast not individually repeated"),
2:(["prev_defensive_inning_3up3down"],"original no-run restriction not individually repeated"),
3:(["prev_defensive_inning_strikeouts"],"numeric count rather than original >=2 vs 0 contrast"),
4:(["prev_defensive_inning_pitches"],"numeric count rather than train quantile contrast"),
5:(["prev_offensive_inning_runs"],"related history; original next-defense outcome differs"),
6:(["h_prior_scored_first","h_prior_take_lead","h_prior_reverse"],"past path snapshots differ from scoring-event origins"),
7:(["prev_offensive_inning_risp_lob"],"original next-defense outcome differs"),
8:(["h_escaped_risp"],"group predictor only"),
9:(["h_wp_prior_interval"],"not a wild-pitch vs hit-advance comparison; no common support in F"),
10:(["h_first_risp_formation_pitches"],"H uses continuous pitches; F uses <=8 vs >=13 at first RISP"),
11:(["h_hit_1","h_error_1"],"two predictors do not reproduce the hit/error group contrast"),
12:([],"retrospective winner/loser description at end6, not a predictive H task"),
13:(["h_prior_ties"],"not the paired tying-team/tied-team comparison"),
14:(["h_prior_scored_first","h_prior_reverse"],"win outcome not among the five main H outcomes"),
15:(["h_prior_max_deficit","h_prior_score_step"],"stable-one-run history restriction and lead-acquisition outcome absent"),
16:([],"distributed vs concentrated scoring path is not explicitly encoded"),
17:(["h_prior_ties","h_hr_1"],"not the tying method/consecutive-hit combination; F support absent"),
18:([],"response half and following attack origin not encoded"),
19:(["h_we_change_3"],"WE snapshots include intervening defensive play; group contrast not repeated"),
20:(["h_reach_streak"],"research reach outcome matches; continuous streak prediction vs standardized association"),
21:(["h_pitcher_k_streak"],"same pitcher and K outcome; prediction loss differs from F adjusted rate contrast"),
22:(["h_pitcher_walks_3","h_pitcher_hits_3"],"three-PA counts are not consecutive walk/hit streaks"),
23:(["h_hr_1"],"F23 reach outcome is not the separate F26 swing task"),
24:(["h_pitcher_last_error"],"current hit outcome has no dedicated single-feature test"),
25:(["h_cs_prior_interval"],"prior observed interval differs from F recent-CS flag"),
26:(["h_hr_1"],"same-half first-pitch swing auxiliary; prediction loss is not F adjusted rate"),
27:(["h_batter_two_outs"],"F averages PA Chase fractions; H weights out-zone opportunities; F control code is prior non-out"),
28:(["h_runs_3","h_we_change_3"],"no dedicated comeback-condition first-swing prediction test"),
29:(["h_pitcher_last_error","h_pitcher_zone_delta"],"Zone outcome not individually predicted"),
30:(["h_pitch_change_prior","h_pitcher_hits_3"],"lagged change/count proxy; not change-vs-stay intervention origin"),
31:(["h_pitch_change_prior","h_prior_conceded_step"],"not before/after-run change timing; event WE unresolved; full reanalysis reserved for J"),
32:(["h_pitch_change_mid_half_prior"],"not the original official event-origin comparison; full reanalysis reserved for J"),
33:([],"official pinch-hit data exist but no direct current-decision H predictor"),
34:([],"past h_bunt_1 is not current first-pitch bunt intent; no dedicated model"),
35:(["h_pitch_change_prior"],"lagged proxy, not current RISP change decision"),
36:(["h_bunt_1"],"does not compare productive-out vs sacrifice-bunt advancement"),
}


def correspondence(fdir,h2):
    plan=pd.read_csv(fdir/"f_hypothesis_analysis_plan.csv").set_index("hypothesis_id")
    uncertainty=pd.read_csv(fdir/"f_hypothesis_uncertainty.csv").set_index("hypothesis_id")
    pairs=pd.read_csv(h2/"h_g_vs_h_validation_comparison.csv")
    target_names={10:"Y4",20:"Y1",21:"F21_K",26:"F26_Swing",27:"F27_Chase"}
    rows=[]
    for n in range(1,37):
        f=plan.loc[n];u=uncertainty.loc[n];features,note=LINKS[n]
        sets=[s for s in [f"H{i}" for i in range(1,8)] if set(features)&set(HSETS[s])]
        auxiliary=n in target_names
        q=pairs[pairs.h.eq(f"F{n}")&pairs.cohort.eq("original_F")&pairs.metric.eq("log_loss")] if auxiliary else pd.DataFrame()
        row=dict(hypothesis_id=n,hypothesis=f.description,group_A=f.group_A,group_B=f.group_B,F_result=u.classification,F_Y=f.Y,
            F_effect=u.effect,F_ci_low=u.ci_low,F_ci_high=u.ci_high,F_p=u.p_value,F_q=u.q_value,
            H_features=";".join(features),related_H_sets=";".join(sets),H_main_Y="Y1-Y5 group models; not the original Y-specific contrast" if sets else "none",
            H_aux_Y=target_names.get(n,"none"),individual_prediction_test=auxiliary,original_contrast_retested=False,
            definition_difference=note,additional_work="J feasibility/anchor specification first" if n in [9,17,30,31,32] else "retain F result; only purpose-driven future evaluation, no requirement to add all to ML")
        if len(q):
            a=q.iloc[0];row.update(aux_loss_difference=a.difference,aux_ci_low=a.ci_low,aux_ci_high=a.ci_high,aux_n=a.n)
        rows.append(row)
    return pd.DataFrame(rows)
