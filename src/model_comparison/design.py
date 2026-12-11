"""Predeclared Phase I settings; no optimization or reselection."""
import numpy as np
from baseline_models.design import OUTCOMES,SETS,SEED
from history_models.design import HSETS

VERSION="I_existing_H2_v1"
ZERO_ATOL=1e-12  # Numerical equivalence, NOT a meaningful-flow threshold.
BOOTSTRAP_REPS=300
AUXILIARY=[dict(y_name=y,s=s,h="H4",family="hist",cohort="common",tune="base",param=7,
                model_id=f"I_aux_{s}_H4_hist_base") for y in ("Y2","Y4") for s in ("S2","S3")]
METRICS={
 "WE_start":dict(column="batting_we_before",time="before current PA",unit="probability",view="batting team",in_S="S1/S2/S3",in_H="past start-WE changes",definition="Statcast provided home WE converted to batting perspective; provider fit data unverified"),
 "RE_start":dict(column="re_before",time="before current PA",unit="expected runs",view="batting team",in_S="S1/S2/S3",in_H="reference for past RE24",definition="24 base-out state remaining-run mean; train-only reference, regulation three-out halves"),
 "LI_start":dict(column="li_before",time="before current PA",unit="dimensionless relative leverage",view="importance, not favorable direction",in_S="S1/S2/S3",in_H="not standalone in H1-H7",definition="Smoothed state E(abs(WPA))/train E(abs(WPA)); custom empirical LI, not guaranteed identical to published LI"),
 "WPA_prior":dict(column="h_wpa_1",time="previous completed same-team PA; known before anchor",unit="win-probability change",view="batting team",in_S="no",in_H="H3/H5/H6",definition="Confirmed previous PA batting WE_after-WE_before; not current PA outcome"),
 "RE24_prior":dict(column="h_re24_1",time="previous completed same-team PA; known before anchor",unit="runs",view="batting team",in_S="no",in_H="H3/H5/H6",definition="Previous PA runs+RE_after-RE_before using the frozen train reference"),
 "WPA_post":dict(column="WPA_post",time="after current PA; retrospective ONLY",unit="win-probability change",view="batting team",in_S="forbidden as current-start feature",in_H="only at a later anchor",definition="Confirmed current PA batting WPA, descriptive comparison only"),
 "RE24_post":dict(column="RE24_post",time="after current PA; retrospective ONLY",unit="runs",view="batting team",in_S="forbidden as current-start feature",in_H="only at a later anchor",definition="Current PA runs+RE_after-RE_before; descriptive comparison only"),
}


def sign_category(values,atol=ZERO_ATOL):
    x=np.asarray(values,float)
    return np.where(~np.isfinite(x),"missing",np.where(np.abs(x)<=atol,"numerically_zero",np.where(x>0,"positive","negative")))


def decision(low,high):
    if not np.isfinite(low+high):return "uncertainty_unavailable"
    if high<0:return "lower_loss_interval_below_zero"
    if low>0:return "higher_loss_interval_above_zero"
    return "stable_improvement_not_confirmed"
