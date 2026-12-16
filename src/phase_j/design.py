"""Prespecified J contract; no outcome-guided expansion."""
from baseline_models.design import SETS,SEED
from history_models.design import HSETS,FAMILIES

VERSION="J1_fixed_origin_v1"
HORIZONS=tuple(range(1,11))
PRIMARY_HORIZONS=tuple(range(1,6))
HISTORY={"none":[],"H4":HSETS["H4"],"attack":FAMILIES["recent"],"pitcher":FAMILIES["pitcher"]}
OUTCOMES={"reach":dict(kind="binary",source="Y_current_pa_reached",metric="log_loss"),
          "strikeout":dict(kind="binary",source="Y_current_pa_strikeout",metric="log_loss"),
          "score":dict(kind="binary",source="J_runs",metric="log_loss"),
          "runs":dict(kind="count",source="J_runs",metric="mae")}
BATTER_EVENTS={"HR_team":"team","two_outs_batter":"batter","reach_streak_team":"team","rally_team":"team",
               "tie_reverse_team":"team","first_RISP_team":"team","CS_team":"team"}
PITCHER_EVENTS={"K_streak_pitcher":"pitcher","hits_streak_pitcher":"pitcher","error_pitcher":"pitcher","runs_pitcher":"pitcher","walks_streak_pitcher":"pitcher","tie_reverse_defense":"pitcher"}
BATTER_PRIMARY={"HR_team":"first_swing","two_outs_batter":"chase","reach_streak_team":"swing","rally_team":"first_swing"}
PITCHER_PRIMARY_EVENTS=("K_streak_pitcher","hits_streak_pitcher","error_pitcher","runs_pitcher")
PITCHER_PRIMARY_METRICS=("zone","FF_velocity")
BEHAVIOR_METRICS={"swing":("swings","swing_trials"),"first_swing":("first_swings","first_trials"),
 "chase":("chases","out_zone"),"zone_swing":("zone_swings","in_zone"),"whiff":("whiffs","swings"),
 "zone":("in_zone","zone_known"),"velocity":("speed_sum","speed_n"),"FF_velocity":("FF_speed_sum","FF_speed_n"),
 "FF_share":("FF_n","typed_n"),"plate_x":("plate_x_sum","plate_x_n"),"plate_z":("plate_z_sum","plate_z_n")}
MIN_GROUP=30
MIN_GAMES=20
BOOTSTRAP_REPS=300
FAMILY_RULE="J1 main: BH across 60 h1-5/outcome/history contrasts; long h6-10 separate. J3 primary batter20 and pitcher40 separate BH families; supplementary/context/S2-S3 separate. J2 four S0 comparisons separate BH family."
DEFINITION="流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。"
