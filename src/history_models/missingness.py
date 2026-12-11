"""Diagnostic reasons; these do not change primary model feature values."""
import numpy as np
import pandas as pd


def reasons(q, c):
    if c in ("h_cs_prior_interval", "h_wp_prior_interval"):
        short = "cs" if c == "h_cs_prior_interval" else "wp"
        if "h_" + short + "_reason" in q:
            return q["h_" + short + "_reason"].astype(str)
        return pd.Series(np.where(~q.feed_known, "pbp_unavailable", "no_prior_interval_or_event_unconfirmed"), index=q.index)
    if c.startswith(("h_wpa_", "h_re24_", "h_we_change_")):
        n = int(c.rsplit("_", 1)[1])
        return pd.Series(np.where(q[f"ptr_team_{n}"].isna(), "insufficient_window", "unconfirmed_metric_in_window"), index=q.index)
    if c.startswith("prev_offensive") or c == "h_age_off_3up":
        return pd.Series(np.where(q.half_inning_index.le(2), "no_previous_offense", "prior_state_or_event_unavailable"), index=q.index)
    if c.startswith("prev_defensive") or c == "h_escaped_risp":
        return pd.Series(np.where(q.half_inning_index.le(1), "no_previous_defense", "prior_state_unverified"), index=q.index)
    if c.startswith("h_pitcher"):
        return pd.Series(np.where(q.ptr_pitcher_1.isna(), "no_prior_same_pitcher", "window_or_pitch_metric_missing"), index=q.index)
    if c.startswith("h_age_"):
        return pd.Series("no_observed_prior_event", index=q.index)
    if c == "h_first_risp_formation_pitches":
        return pd.Series("not_first_RISP_or_pitch_count_unknown", index=q.index)
    known = c in {"h_reach_streak", "h_out_streak", "h_walk_1", "h_gidp_1", "h_error_1", "h_bunt_1", "h_pitch_change_prior", "h_pitch_change_mid_half_prior", "h_batter_two_outs"} or c.startswith(("h_reached_", "h_hit_", "h_strikeout_", "h_hr_", "h_runs_", "h_prior_"))
    return pd.Series(np.where(q.ptr_team_1.isna(), "no_prior_completed_PA", "unobserved_value_or_not_applicable") if known else "unknown_feature", index=q.index)
