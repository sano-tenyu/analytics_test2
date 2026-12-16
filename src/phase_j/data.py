"""Reuse H2 inputs and separately seal additional raw/event tables."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from baseline_models.safe_input import SafeInputs,prepare
from baseline_models.data import digest
from baseline_models.design import KEY
from history_models.data import HistorySource
from model_comparison.io import write_csv


def extra_paths(root):
    b=root/"research_pa_2026_build";e=b/"supplement_build_20261127";r=e/"rebuilt_data/research_pa_2026_build"
    return [root/"statcast_2026_regular_season_raw.csv",*[e/n for n in ("pitcher_change_supplemented_2026.csv","event_analysis_eligibility_2026.csv","position_player_pitching_2026.csv","pinch_hit_runner_supplemented_2026.csv","bunt_supplemented_2026.csv")],r/"future_outcome_build_20261127/intervention_future_outcome_2026.csv"]


class JSource(HistorySource):
    def __init__(self,root,extra):
        super().__init__(root);self.extra=SafeInputs(self.split_path,extra)
    def additional(self,path,columns,partition,dtype=None):
        if partition=="validation" and not self.validation_open:raise ValueError("Freeze training choices before opening validation")
        safe,table=self.extra.resolve(path,partition)
        opts=dict(usecols=list(dict.fromkeys(["game_pk"]+columns)),low_memory=False)
        if dtype:opts["dtype"]=dtype
        p=pd.read_csv(safe,**opts)
        allowed=set(self.split.loc[self.split.dataset_split.eq(partition),"game_pk"])
        if not set(p.game_pk)<=allowed:raise ValueError("J extra input game mismatch")
        self.hashes[str(safe)]=table["files"][partition]["sha256"]
        return p
    def load_partition(self,partition):
        p=self.inputs(partition)
        # D2 labels are reused, not reconstructed from later model predictions.
        ycols=KEY+["Y_h1_reached","Y_h1_strikeout","Y_h1_runs_attached"]+[f"target_h{h}_at_bat_number" for h in range(1,6)]
        y=self.read(self.ydir/"future_outcome_Y_2026.csv",ycols,partition,True)
        p=p.merge(y,on=KEY,validate="one_to_one",suffixes=("","_D2"))
        legacy=self.read(self.hdir/"past_history_H_2026.csv",KEY+["team_consecutive_hits","last_pa_half_inning_index","pitcher_change_flag"],partition)
        p=p.merge(legacy,on=KEY,validate="one_to_one",suffixes=("","_legacy"))
        score_known=p.pa_end_state_confirmed.eq(True)&p.Y_current_pa_runs_attached.notna()&p.runs_in_pa.notna()&np.isclose(p.Y_current_pa_runs_attached,p.runs_in_pa,equal_nan=False)
        p["J_runs"]=p.Y_current_pa_runs_attached.where(score_known&p.is_completed.eq(1))
        p["J_anchor"]=p.core_analysis_eligible.eq(True)&p.is_completed.eq(1)
        p["J_partition"]=partition
        cols=KEY+"pitch_number description type zone pitch_type release_speed plate_x plate_z sz_top sz_bot balls strikes pitcher batter p_throws stand outs_when_up on_1b on_2b on_3b home_score away_score post_home_score post_away_score home_win_exp delta_home_win_exp".split()
        raw=self.additional(self.root/"statcast_2026_regular_season_raw.csv",cols,partition).sort_values(KEY+["pitch_number"]).reset_index(drop=True)
        return p,raw


def save_cache(value,path):
    """Seal trusted newly generated caches before any later pickle parsing."""
    import joblib
    path=Path(path);tmp=path.with_suffix(".tmp")
    joblib.dump(value,tmp,compress=1);tmp.replace(path)
    path.with_suffix(path.suffix+".sha256").write_text(digest(path))


def load_cache(path):
    import joblib
    path=Path(path);seal=path.with_suffix(path.suffix+".sha256")
    if not seal.is_file() or digest(path)!=seal.read_text().strip():
        raise ValueError("J cache fingerprint mismatch; refusing payload parsing")
    return joblib.load(path)
