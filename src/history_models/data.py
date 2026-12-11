"""Join frozen G inputs and construct history with explicit earlier-PA pointers."""
import numpy as np
import pandas as pd

from baseline_models.data import Source, digest
from baseline_models.design import KEY, OUTCOMES
from baseline_models.metrics import nested_metrics
from .design import F_FIVE, F_TARGET, FAMILIES, HALF_COLUMNS, HSETS, WINDOWS, RECENT, Y_SPECS


def join(frame, other, key=KEY, how="left", cardinality="one_to_one"):
    return frame.merge(other, on=key, how=how, validate=cardinality)


def shift_completed(frame, groups, completed, n=1):
    """For every anchor return the n-th earlier completed row, skipping unfinished PA."""
    groupers = [frame[c] for c in groups]
    rank = completed.astype(int).groupby(groupers, sort=False).cumsum()
    lookup = pd.MultiIndex.from_arrays([*groupers, rank - completed.astype(int) - n + 1])
    index = pd.MultiIndex.from_arrays([*[g[completed] for g in groupers], rank[completed]])
    return pd.Series(pd.Series(frame.index[completed], index=index, dtype=int).reindex(lookup).to_numpy(), index=frame.index)


def prior_value(values, pointer):
    return pointer.map(values)


def earlier_streak(values, groupers):
    # A missing prior outcome breaks the measured streak. Keep its uncertainty separate.
    good = values.eq(1).astype(int)
    segment = good.eq(0).groupby(groupers, sort=False).cumsum()
    return good.groupby([*groupers, segment], sort=False).cumsum()


def last_event_age(done, flag, groupers):
    ordinal = done.astype(int).groupby(groupers, sort=False).cumsum()
    latest = ordinal.where(flag.eq(1)).groupby(groupers, sort=False).ffill()
    return ordinal - done.astype(int) - latest.groupby(groupers, sort=False).shift()


class HistorySource(Source):
    def __init__(self, root, legacy_pbp=False):
        super().__init__(root)
        self.legacy_pbp = legacy_pbp
        self.pbp_coverage = []
        self.g = self.base / "baseline_model_build_20261204"
        self.f = self.base / "eda_hypothesis_build_20261204"
        self.audits = []
        self.train = set(self.split.loc[self.split.dataset_split.eq("train"),"game_pk"])
        self.validation_open = False
        self.hdir = self.rebuilt / "history_build_20261127"
        self.ydir = self.rebuilt / "future_outcome_build_20261127"

    def read(self, path, columns, partition, outcome=False):
        if partition == "validation" and not self.validation_open:
            raise ValueError("Freeze the training selection before reading validation")
        frame = super().read(path, columns, partition, outcome)
        if partition == "train":
            # Reuse the same hashes across incremental reads without changing upstream files.
            assert set(frame.game_pk) <= self.train
        return frame

    def check(self, name, passed, **details):
        self.audits.append(dict(check=name, passed=bool(passed), **details))

    def inputs(self, partition):
        p = super().load(partition)
        def read(path, cols, outcome=False):
            return self.read(path, cols, partition, outcome)
        s = read(self.rebuilt / "state_build_20261127/current_state_S_2026.csv", KEY + ["batting_team","fielding_team"])
        seq = read(self.base / "sequence_build_20261127/research_pa_2026_sequence.csv", KEY + ["events","pitcher_end","batter_end","pa_number_gap_before"])
        y = read(self.ydir / "future_outcome_Y_2026.csv", KEY + ["Y_current_pa_hit","Y_current_pa_strikeout","Y_current_pa_out","Y_current_pa_runs_attached","target_h1_at_bat_number","target_h3_at_bat_number","target_h5_at_bat_number"], True)
        behavior = read(self.ydir / "pitch_behavior_outcome_2026.csv", KEY + ["Y_actual_pitches","Y_avg_velocity","Y_zone_pct","Y_first_pitch_swing","Y_chase_pct","Y_out_zone","Y_chases"], True)
        ends = read(self.e2 / "pa_end_state_supplemented_2026.csv", KEY + ["base_out_state_after","pa_end_state_confirmed"], True)
        re = read(self.e2 / "re24_pa_rebuilt_2026.csv", KEY + ["re24","re_after","runs_in_pa","end_state","end_state_source","end_zero"], True)
        legacy = read(self.hdir / "past_history_H_2026.csv", KEY + ["prior_pa_1","prior_pa_3","prior_pa_5",*HALF_COLUMNS])
        for q in [s,seq,y,behavior,ends,re,legacy]:
            before = len(p)
            p = join(p,q)
            assert len(p) == before
        p = p.sort_values(KEY).reset_index(drop=True)
        p["re_end_key"] = p.base_out_state_after.where(p.end_state_source.eq("E2_official_confirmed"), p.end_state)
        p["re_terminal"] = p.re_after.eq(0)
        p["re_allowed"] = p.re24.notna() & (p.re_terminal | p.re_end_key.notna())
        self.check(partition + "_E2_RE24_endpoints_mappable", p.re_allowed.eq(p.re24.notna()).all())
        event = read(self.e2 / "runner_advance_supplemented_2026.csv", KEY + ["event_id","advance_method","official_event_type","confirmed_flag"], True)
        feeds = read(self.e2 / "official_game_data_manifest.csv", ["game_pk","kind","status","pbp_path","sha256","pbp_sha256"])
        # Manifest PBP paths can be relative to E2, independently of acquisition kind.
        from pathlib import Path
        feeds["pbp_path"] = feeds.pbp_path.map(lambda value: str(Path(value) if Path(value).is_absolute() else self.e2/str(value)))
        if self.legacy_pbp:
            feed_games = set(feeds.loc[feeds.kind.eq("feed") & feeds.status.isin(["cached","downloaded"]),"game_pk"])
            p["feed_known"] = p.game_pk.isin(feed_games)
            for name, pattern in [("cs", "caught_stealing"), ("wp", "wild_pitch")]:
                hit = event.official_event_type.str.contains(pattern, na=False) | event.advance_method.str.contains(pattern, na=False)
                matches = event[hit].groupby(KEY).confirmed_flag.agg(["any","all"])
                mapped = matches.reindex(pd.MultiIndex.from_frame(p[KEY])).set_axis(p.index)
                p["event_" + name] = mapped["any"].eq(True).astype(float).where(p.feed_known & ~mapped["all"].eq(False))
        else:
            from .official import interval_events
            matching = read(self.e2 / "official_pa_matching.csv", KEY + ["confirmed"])
            states = read(self.e2 / "event_state_supplemented_2026.csv", KEY + ["event_id","event_order","confirmed_flag"])
            legacy_known = p.game_pk.isin(set(feeds.loc[feeds.kind.eq("feed") & feeds.status.isin(["cached","downloaded"]), "game_pk"]))
            for short, pattern in [("cs", "caught_stealing"), ("wp", "wild_pitch")]:
                hit = event.official_event_type.str.contains(pattern, na=False) | event.advance_method.str.contains(pattern, na=False)
                m = event[hit].groupby(KEY).confirmed_flag.agg(["any", "all"]).reindex(pd.MultiIndex.from_frame(p[KEY])).set_axis(p.index)
                prior = m["any"].eq(True).astype(float).where(legacy_known & ~m["all"].eq(False))
                p["old_h_" + short + "_prior_interval"] = prior.groupby([p.game_pk, p.batting_team], sort=False).shift()
            p, coverage = interval_events(p, feeds, matching, event, states)
            coverage["partition"] = partition
            self.pbp_coverage.append(coverage)
        half_cols = list(set(v[1] for v in HALF_COLUMNS.values()))
        half = read(self.hdir / "half_inning_summary_2026.csv", ["game_pk","half_inning_index","half_inning_completed",*half_cols])
        half = half[half.half_inning_completed.eq(1)].set_index(["game_pk","half_inning_index"])
        for c,(offset, col) in HALF_COLUMNS.items():
            ix = pd.MultiIndex.from_arrays([p.game_pk,p.half_inning_index + offset])
            expected = half[col].reindex(ix).set_axis(p.index)
            known = expected.notna() & p[c].notna()
            self.check(partition + "_half_" + c, expected[known].astype(float).eq(p.loc[known,c].astype(float)).all(), rows=int(known.sum()))
            p[c] = pd.to_numeric(expected).astype(float)
        p["h_escaped_risp"] = (p.prev_defensive_inning_risp.eq(1) & p.prev_defensive_inning_runs_allowed.eq(0)).astype(float).where(p.prev_defensive_inning_risp.notna() & p.prev_defensive_inning_runs_allowed.notna())
        p = calculate(p)
        for n in WINDOWS:
            expected = p[f"ptr_team_{n}"].map(p.at_bat_number)
            prior = p[f"prior_pa_{n}"]
            self.check(partition + f"_team_lag_{n}", (prior.eq(expected) | (prior.isna() & expected.isna())).all())
            done = p.is_completed.eq(1)
            nxt = p.loc[done].groupby(["game_pk","batting_team"]).at_bat_number.shift(1-n)
            found = p.loc[done,f"target_h{n}_at_bat_number"]
            self.check(partition + f"_future_anchor_{n}", (found.eq(nxt) | (found.isna() & nxt.isna())).all())
            source = p.loc[p[f"ptr_team_{n}"].dropna().astype(int)]
            target = p.loc[p[f"ptr_team_{n}"].notna()]
            self.check(partition + f"_strict_team_ptr_{n}", np.array_equal(source.batting_team, target.batting_team) and np.array_equal(source.game_pk, target.game_pk) and (source.at_bat_number.to_numpy() < target.at_bat_number.to_numpy()).all())
        pt = p.ptr_pitcher_1.notna()
        earlier = p.loc[p.loc[pt,"ptr_pitcher_1"].astype(int)]
        self.check(partition + "_pitcher_history_nonvacuous", pt.mean()>.70 and p.h_pitcher_k_streak.ge(2).sum()>100 and p.h_pitch_change_prior.eq(1).mean()<.25, attributed_rows=int(pt.sum()))
        self.check(partition + "_strict_pitcher_pointer", np.array_equal(earlier.pitcher_start,p.loc[pt,"pitcher_start"]) and np.array_equal(earlier.game_pk,p.loc[pt,"game_pk"]) and (earlier.at_bat_number.to_numpy() < p.loc[pt,"at_bat_number"].to_numpy()).all())
        self.check(partition + "_event_interval_strict_prior_PA", p.at_bat_number.groupby(p.game_pk).diff().dropna().gt(0).all())
        self.check(partition + "_wpa_sign_and_source", (p.h_wpa_1.eq(p.ptr_team_1.map(p.wpa_batting.where(p.we_after_confirmed_flag.eq(True)))) | p.h_wpa_1.isna()).all())
        for name,n in [("Y2",3),("Y3",5)]:
            col = OUTCOMES[name]["column"]
            self.check(partition + f"_missing_future_{n}_is_NaN", p.loc[~p[f"future_window_complete_{n}pa"].eq(True),col].isna().all())
        return p


def calculate(p):
    p = p.copy()
    done = p.is_completed.eq(1)
    team = ["game_pk","batting_team"]
    pitcher = ["game_pk","fielding_team","pitcher_start"]
    by_team = [p[c] for c in team]
    by_pitcher = [p[c] for c in pitcher]
    for n in range(1,6):
        p[f"ptr_team_{n}"] = shift_completed(p,team,done,n)
    current_pid = pd.to_numeric(p.pitcher_start,errors="coerce")
    end_pid = pd.to_numeric(p.pitcher_end,errors="coerce")
    pitcher_done = done & p.multi_pitcher_pa.eq(0) & current_pid.eq(end_pid)
    for n in range(1,4):
        p[f"ptr_pitcher_{n}"] = shift_completed(p,pitcher,pitcher_done,n)
    ptr = p.ptr_team_1
    h = {}
    event = lambda codes: p.events.isin(codes).astype(float).where(done & p.events.notna())
    flags = dict(reached=p.Y_current_pa_reached,hit=p.Y_current_pa_hit,strikeout=p.Y_current_pa_strikeout,
                 hr=event(["home_run"]),runs=p.Y_current_pa_runs_attached,
                 wpa=p.wpa_batting.where(p.we_after_confirmed_flag.eq(True)))
    for n in WINDOWS:
        for name in [*RECENT, "wpa"]:
            h[f"h_{name}_{n}"] = pd.concat([prior_value(flags[name],p[f"ptr_team_{j}"]) for j in range(1,n+1)],axis=1).sum(axis=1,min_count=n)
        h[f"h_we_change_{n}"] = p.batting_we_before - prior_value(p.batting_we_before,p[f"ptr_team_{n}"])
        h[f"h_half_reached_{n}"] = h[f"h_reached_{n}"].where(prior_value(p.half_inning_index,p[f"ptr_team_{n}"]).eq(p.half_inning_index))
    for name,codes in {"walk":["walk"],"gidp":["grounded_into_double_play"],"error":["field_error"],"bunt":["sac_bunt"]}.items():
        h[f"h_{name}_1"] = prior_value(event(codes),ptr)
    for name,c in [("reach_streak","Y_current_pa_reached"),("out_streak","Y_current_pa_out")]:
        streak = earlier_streak(p.loc[done,c],[x[done] for x in by_team])
        h["h_" + name] = ptr.map(streak).where(ptr.map(p[c]).notna())
    # A change of pitcher, or a mixed-pitcher PA, breaks consecutive K attribution.
    defense = [p.game_pk,p.fielding_team]
    same_pitcher = current_pid.eq(end_pid.groupby(defense,sort=False).shift())
    prior_mixed = p.multi_pitcher_pa.groupby(defense,sort=False).shift().eq(1)
    segment = (~same_pitcher | prior_mixed).groupby(defense,sort=False).cumsum()
    k_streak = earlier_streak(p.Y_current_pa_strikeout.where(pitcher_done),[*defense,segment])
    h["h_pitcher_k_streak"] = k_streak.groupby([*defense,segment],sort=False).shift().fillna(0)
    for name,c in [("hits","Y_current_pa_hit"),("walks","events"),("runs","Y_current_pa_runs_attached"),("pitch_count","Y_actual_pitches")]:
        values = event(["walk"]) if name == "walks" else p[c]
        h[f"h_pitcher_{name}_3"] = pd.concat([p[f"ptr_pitcher_{j}"].map(values) for j in range(1,4)],axis=1).sum(axis=1,min_count=3)
    for name,c in [("speed","Y_avg_velocity"),("zone","Y_zone_pct")]:
        h[f"h_pitcher_{name}_delta"] = p.ptr_pitcher_1.map(p[c]) - p.ptr_pitcher_2.map(p[c])
    h["h_pitcher_last_error"] = p.ptr_pitcher_1.map(event(["field_error"]))
    # Score path restricted to observed pre-PA snapshots. Changes between snapshots can be missed.
    home_margin = (p.bat_score_before-p.fld_score_before).where(p.inning_topbot.eq("Bot"), p.fld_score_before-p.bat_score_before)
    hv = home_margin.groupby(p.game_pk,sort=False)
    prev = hv.shift()
    top = p.inning_topbot.eq("Top")
    mx = hv.cummax().groupby(p.game_pk).shift().clip(lower=0)
    mn = hv.cummin().groupby(p.game_pk).shift().clip(upper=0)
    h["h_prior_max_lead"] = mx.where(~top,-mn)
    h["h_prior_max_deficit"] = (-mn).where(~top,mx)
    for name, condition in [("ties",home_margin.eq(0)&prev.ne(0)&prev.notna()),
                            ("take_lead",np.sign(home_margin).ne(np.sign(prev))&home_margin.ne(0)&prev.notna()),
                            ("reverse",home_margin.mul(prev).lt(0))]:
        h[f"h_prior_{name}"] = condition.astype(int).groupby(p.game_pk).cumsum().groupby(p.game_pk).shift(fill_value=0)
    snapshot_scores = pd.DataFrame({"home":p.bat_score_before.where(~top,p.fld_score_before),"away":p.fld_score_before.where(~top,p.bat_score_before)})
    first_seen = snapshot_scores.sum(axis=1).gt(0)
    first_pos = first_seen & first_seen.astype(int).groupby(p.game_pk).cumsum().eq(1)
    stamp = home_margin.where(first_pos).groupby(p.game_pk).ffill().groupby(p.game_pk).shift()
    h["h_prior_scored_first"] = (stamp.gt(0) ^ top).astype(float).where(stamp.notna() & stamp.ne(0))
    h["h_prior_score_step"] = p.bat_score_before - ptr.map(p.bat_score_before)
    h["h_prior_conceded_step"] = p.fld_score_before - ptr.map(p.fld_score_before)
    # Full prior PA intervals only, with unknown coverage separate from no event.
    for c in ("cs","wp"):
        h[f"h_{c}_prior_interval"] = p[f"event_{c}"].groupby(by_team,sort=False).shift()
        if f"event_{c}_reason" in p:
            h[f"h_{c}_reason"] = p[f"event_{c}_reason"].groupby(by_team,sort=False).shift().fillna("no_prior_interval")
    change = (~same_pitcher & current_pid.notna() & end_pid.groupby(defense,sort=False).shift().notna()).astype(float)
    h["h_pitch_change_prior"] = change.groupby(defense,sort=False).shift()
    midhalf = p.half_inning_index.eq(p.half_inning_index.groupby(defense).shift())
    h["h_pitch_change_mid_half_prior"] = (change.eq(1)&midhalf).astype(float).groupby(defense,sort=False).shift()
    for c,v in [("hr",flags["hr"]),("error",event(["field_error"])),("reach",flags["reached"]),("run",flags["runs"].gt(0))]:
        h[f"h_age_{c}"] = last_event_age(done,v,by_team)
    h["h_age_pitch_change"] = last_event_age(done,change,defense)
    # Count offensive halves since latest prior confirmed three-up/three-down half.
    three_up = p.prev_offensive_inning_3up3down.eq(1)
    observed_half = (p.half_inning_index - 2).where(three_up).groupby(by_team,sort=False).ffill()
    h["h_age_off_3up"] = (p.half_inning_index - observed_half - 2) / 2
    half = [p.game_pk,p.half_inning_index]
    pitch = p.Y_actual_pitches
    cum_pitch = pitch.fillna(0).groupby(half).cumsum() - pitch.fillna(0)
    ever_missing = pitch.isna().astype(int).groupby(half).cumsum() - pitch.isna().astype(int)
    in_risp = p.runner_state.str.slice(1).isin(["01","10","11"])
    first_risp = in_risp & in_risp.astype(int).groupby(half).cumsum().eq(1)
    h["h_first_risp_formation_pitches"] = cum_pitch.where(first_risp & ever_missing.eq(0))
    batter = ["game_pk","batter_start"]
    bvalues = p.Y_current_pa_out.where(p.multi_batter_pa.eq(0))
    first = shift_completed(p,batter,done,1).map(bvalues)
    second = shift_completed(p,batter,done,2).map(bvalues)
    h["h_batter_prev_out"] = first
    h["h_batter_two_outs"] = (first.eq(1)&second.eq(1)).astype(float).where(first.notna() & second.notna())
    return pd.concat([p,pd.DataFrame(h,index=p.index)],axis=1)


def apply_re_history(p, mapper_for_fold):
    """RE24 for previous completed PAs from the E2 endpoint and this fit-period RE."""
    p = p.copy()
    re_after = pd.Series(np.nan,index=p.index)
    for fold, mapper in mapper_for_fold.items():
        mask = p.fold_id.eq(fold) if fold is not None else pd.Series(True,index=p.index)
        re_after.loc[mask] = p.loc[mask,"re_end_key"].map(mapper.re_)
    delta = (p.runs_in_pa + re_after.mask(p.re_terminal,0.) - p.re_before).where(p.re_allowed)
    for n in WINDOWS:
        p[f"h_re24_{n}"] = pd.concat([p[f"ptr_team_{j}"].map(delta) for j in range(1,n+1)],axis=1).sum(axis=1,min_count=n)
    return p


def prepare_fold(train, target):
    # The run keeps globally unique DataFrame indices per partition for pointer lookup.
    from baseline_models.metrics import StateMetrics
    tx, vx, mapper, provenance = nested_metrics(train,target)
    inner = {f:StateMetrics().fit(train[train.fold_id.ne(f)]) for f in train.fold_id.unique()}
    return apply_re_history(tx,inner),apply_re_history(vx,{None:mapper}),mapper,provenance


def take_cohort(p, y, spec):
    mask = p[f"common_{y}"].copy()
    if spec["cohort"] == "complete":
        mask &= p[HSETS["complete_probe"]].notna().all(axis=1)
    elif spec["cohort"] == "original_F":
        number = next(num for num,name in F_TARGET.items() if name == y)
        mask = p.core_analysis_eligible.eq(True) & p.is_completed.eq(1) & p[Y_SPECS[y]["column"]].notna()
        mask &= p[F_FIVE[number]].notna()
        if number in (20, 21):
            c = F_FIVE[number]
            mask &= p[c].eq(0) | p[c].ge(2)
        if number == 21:
            mask &= p.multi_pitcher_pa.eq(0)
        if number == 26:
            mask &= p.ptr_team_1.map(p.half_inning_index).eq(p.half_inning_index)
        if number == 27:
            mask &= p.h_batter_two_outs.eq(1) | p.h_batter_prev_out.eq(0)
        if number in (26, 27):
            mask &= p.multi_batter_pa.eq(0)
    return p.loc[mask]
