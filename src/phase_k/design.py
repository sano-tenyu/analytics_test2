"""Frozen K contract. M units and temporal axes never silently combine."""
from baseline_models.design import SETS,SEED,KEY
from history_models.design import HSETS
from phase_j.design import OUTCOMES as J_OUTCOMES,BEHAVIOR_METRICS
from phase_j.design import DEFINITION
VERSION="K_candidate_validation_v1"
ZERO=1e-12
SPEED=1.609344
PRIMARY=["first_swing","swing","chase","zone_swing","whiff","FF_velocity","zone","FF_share"]
AUXILIARY=["velocity","plate_x","plate_z"]
BINARY=set(PRIMARY)-{"FF_velocity"}
PITCHER={"FF_velocity","zone","FF_share","velocity","plate_x","plate_z"}
NOW=["swing","chase","zone","FF_velocity"]
CONTEXT_NUM=["balls","strikes","pitcher_pitch_count_before"]
CONTEXT_CAT=["stand","p_throws","venue_id","pitcher_start","batter_start","pitcher_role","previous_pitch_type"]
HISTORY={"none":[],"H4":HSETS["H4"],"H7":HSETS["H7"]}
UNIT={m:("km/h" if "velocity" in m else "feet" if "plate_" in m else "probability") for m in PRIMARY+AUXILIARY}
DOMAIN={**{k:"batter_behavior" for k in PRIMARY if k not in PITCHER},**{k:"pitcher_behavior" for k in PITCHER},"reach":"reach","strikeout":"strikeout","score":"score","runs":"score"}


def definition(metric,axis="PA"):
    return dict(y=metric,domain=DOMAIN[metric],kind="ratio" if metric in BINARY else "continuous",unit=UNIT[metric],axis="pitch" if axis=="NOW" else "pitcher" if metric in PITCHER else "team",reference_time="before_physical_pitch" if axis=="NOW" else "before_origin_PA",primary_metric="log_loss" if metric in BINARY else "rmse",target="current pitch" if axis=="NOW" else "individual completed future PA; h1=current",view="current pitching player" if metric in PITCHER else "batting team",positive_meaning="increased expectation of this Y, not necessarily favorable")

I_HORIZONS={"Y1":"current_PA","Y2":"cumulative_3PA","Y3":"cumulative_5PA","Y4":"remaining_half","Y5":"next_offensive_half"}
