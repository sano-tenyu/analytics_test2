"""Design-only MLB feasibility counts. No future labels are aggregated or modeled."""
import argparse
from collections import Counter
import csv
from datetime import datetime
import gzip
from hashlib import file_digest
import io
import json
from pathlib import Path
import re
from statistics import NormalDist

import numpy as np
import pandas as pd

SPLIT_DIGEST = "cc2bf6efd3c741d9bbc77e3980d48e7b5c07e5457c37affbf8652cf37a2f1e3e"
R2 = "phase_k_r3_2_r_reconstruction_20261219"
R35 = "phase_k_r3_5_pitcher_vector_momentum_analysis_20261225"
J = "phase_j_temporal_intervention_behavior_20261216"
BLOCK = re.compile(r"speed|velocity|future|until_next|^y_|^target_|^observed_y", re.I)
CATALOG = {
    "pitcher_appearance_events": (
        "877d12e13433490d09f6622a68eb97bd1f94c6d4650dc116fbe94776b964d1ea",
        "game_pk event_order at_bat_number pitch_number inning half_index inning_half appearance_id "
        "pitcher_id batter_id batting_team_id fielding_team_id venue_id event_type pa_result "
        "pa_terminal is_physical_pitch end_time start_time home_before home_after away_before away_after "
        "outs_before outs_after balls_before strikes_before runner_1_before runner_2_before runner_3_before "
        "runner_1_after runner_2_after runner_3_after state_replay_confirmed home_WE_before home_WE_after "
        "home_WPA_pitch attack_RE_before attack_RE_after attack_LI_before attack_RE24_pa "
        "statcast_matched pitch_type plate_x plate_z start_hand batter_hand swing_trials zone_known"),
    "pitcher_appearances": (
        "1b713e7d8a57688c8bbd061d467c9da2b6f7fc4708ed83009e8cdc5de84a7fd3",
        "game_pk appearance_id pitcher_id pitching_team_id appearance_order game_date official_starter"),
    "pitcher_appearance_pa_map": (
        "42a0687df7c91e38e5ea3fbf3571b5368fdd9f41e3bb6186cdfeb42e081eadea",
        "game_pk at_bat_number appearance_id actual_terminal_pitcher mixed_pitcher"),
    "offensive_half_innings": (
        "7e8c341850227610ddfb0f7d02a0406f50f13202e8a5b13a6f3b458a3d6cfedc",
        "game_pk half_index completed_three_outs runs first_event_order last_event_order end_time"),
}
J_COLUMNS = {
    "table_00": "game_pk at_bat_number pitch_number inning inning_topbot batter pitcher description "
                "balls strikes plate_x plate_z sz_top sz_bot pitch_type stand p_throws",
    "table_01": "game_pk event_id event_order event_type pitcher_change_mid_pa at_half_start confirmed_flag",
    "table_04": "game_pk event_id event_order event_type confirmed_flag pinch_hitter_flag pinch_runner_flag",
    "table_05": "game_pk at_bat_number bunt_attempt_flag sacrifice_bunt_flag confirmed_flag",
}
HIT = {"single", "double", "triple", "home_run"}
REACH = HIT | {"walk", "hit_by_pitch"}
OUT = {"field_out", "force_out", "grounded_into_double_play", "double_play", "triple_play",
       "strikeout", "strikeout_double_play", "sac_fly", "sac_bunt", "fielders_choice_out",
       "sac_fly_double_play", "sac_bunt_double_play"}
SWING = ("hit_into_play", "foul", "swinging_strike", "missed_bunt", "bunt_foul_tip")
TAKE = ("ball", "called_strike", "blocked_ball", "hit_by_pitch", "pitchout", "intent_ball")
PAK = ["game_pk", "at_bat_number"]
HALF = ["game_pk", "half_index"]
PITCH = PAK + ["pitch_number"]


def sha(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def yes(series):
    return series.astype(str).str.lower().isin(["true", "1", "1.0"])


def fixed_games(base):
    split = base / "metric_build_20261127/game_split_2026.csv"
    if sha(split) != SPLIT_DIGEST:
        raise ValueError("Fixed split fingerprint mismatch")
    games = pd.read_csv(split, usecols=["game_pk", "game_date", "dataset_split"])
    if not games.game_pk.is_unique or games.dataset_split.value_counts().to_dict() != {
        "train": 1705, "validation": 364, "test": 360
    }:
        raise ValueError("Fixed split population mismatch")
    approved = pd.read_csv(base / R35 / "allowed_games.csv", usecols=["game_pk", "dataset_split"])
    exact = games.loc[games.dataset_split.ne("test"), ["game_pk", "dataset_split"]]
    if not approved.game_pk.is_unique or set(approved.itertuples(index=False, name=None)) != set(exact.itertuples(index=False, name=None)):
        raise ValueError("Producer allowlist mismatch")
    return games


def selected_fields(line, indexes):
    """Extract selected fields only. Unsupported multiline records stop the audit."""
    limit = max(indexes)
    chosen = {}
    for i, token in enumerate(re.finditer(rb'(?:^|,)(?:"((?:[^"]|"")*)"|([^,"\r\n]*))(?=,|\r?$)', line.rstrip(b'\n'))):
        if i in indexes:
            value = token[1] if token[1] is not None else token[2]
            chosen[i] = value.replace(b'""', b'"').decode("utf-8") if token[1] is not None else value.decode("utf-8")
        if i == limit:
            break
    if chosen.keys() != indexes:
        raise ValueError("CSV record lacks required fields")
    return chosen


def project(path, digest, requested, games, permitted_partitions, expected_rows=None):
    cols = requested.split()
    if len(cols) != len(set(cols)) or "game_pk" not in cols or any(BLOCK.search(c) for c in cols):
        raise ValueError("Column allowlist violation")
    if sha(path) != digest:
        raise ValueError(f"Unverified input: {path}")
    payload = {c: [] for c in cols}
    keys = dict(zip(games.game_pk, games.dataset_split))
    source_counts = Counter()
    with (gzip.open(path, "rb") if path.suffix == ".gz" else path.open("rb")) as handle:
        header = next(csv.reader(io.StringIO(handle.readline().decode("utf-8-sig"))))
        if len(header) != len(set(header)) or not set(cols) <= set(header):
            raise ValueError(f"Invalid schema: {path}")
        key_column = header.index("game_pk")
        by_index = {header.index(name): name for name in cols}
        for raw in handle:
            key = selected_fields(raw, {key_column})[key_column]
            partition = keys.get(int(key)) if key.isdecimal() else None
            if partition not in permitted_partitions:
                raise ValueError("Partition contract violated before any record fields are decoded")
            source_counts[partition] += 1
            if partition == "train":
                for index, value in selected_fields(raw, by_index.keys()).items():
                    payload[by_index[index]].append(value or None)
    if expected_rows is not None and sum(source_counts.values()) != expected_rows:
        raise ValueError("Seal row count mismatch")
    frame = pd.DataFrame(payload)
    for column in frame:
        valid = frame[column].dropna()
        if len(valid) and pd.to_numeric(valid, errors="coerce").notna().all():
            frame[column] = pd.to_numeric(frame[column])
    return frame, source_counts


def load_inputs(base, games, output):
    old_audit = json.loads((base / R2 / "13_final_audit/final_audit.json").read_text())
    contract = json.loads((base / R35 / "analysis_contract.json").read_text())
    if old_audit["final360_content_reads"] != 0 or contract["final360_reads"] != 0:
        raise ValueError("Missing historical final-exclusion confirmation")
    frames = {}
    checks = []
    features = []
    for name, (digest, cols) in CATALOG.items():
        path = base / R2 / "05_reconstructed_datasets_v2" / f"{name}.csv.gz"
        if digest != contract["hashes"].get(str(path)):
            raise ValueError("R3-5 recorded producer fingerprint mismatch")
        frame, counts = project(path, digest, cols, games, {"train", "validation"})
        frames[name] = frame
        record_input(checks, features, name, path, digest, counts, frame, "R3-2-R v2 / R3-5契約")
    location = base / J / "input_partitions"
    index = json.loads((location / "index.json").read_text())
    if index["version"] != "H2_key_only_verbatim_v1" or index["split_sha256"] != SPLIT_DIGEST:
        raise ValueError("J train seal mismatch")
    entries = {Path(row["files"]["train"]["path"]).parent.name: row["files"]["train"]
               for row in index["tables"].values()}
    for name, cols in J_COLUMNS.items():
        entry = entries[name]
        path = location / name / "train.csv"
        if not path.resolve().is_relative_to(location.resolve()):
            raise ValueError("Sealed dataset escaped its directory")
        frame, counts = project(path, entry["sha256"], cols, games, {"train"}, entry["rows"])
        frames[name] = frame
        record_input(checks, features, name, path, entry["sha256"], counts, frame, "J物理分離train")
    pd.DataFrame(checks).to_csv(output / "data_availability_audit.csv", index=False)
    pd.DataFrame(features).to_csv(output / "feature_availability_audit.csv", index=False)
    return frames


def record_input(checks, features, name, path, digest, counts, frame, version):
    checks.append(dict(table=name,path=path,sha256=digest,version=version,train_rows=len(frame),
                       train_games=frame.game_pk.nunique(),validation_existing_keys_checked="R3のみ。値と行集計は未出力" if counts["validation"] else "対象外",
                       final_content_rows=0,validation_payload_rows=0,load="許可列のみ。封印照合済み"))
    for col in frame:
        features.append(dict(table=name,field=col,dtype=frame[col].dtype,missing=frame[col].isna().sum(),
                             missing_pct=100*frame[col].isna().mean(),train_rows=len(frame),
                             source=path,version=version,scope="固定学習 2026-03-25〜08-04",
                             timing=field_timing(col),velocity="内部球速非使用; pitch_typeは外部分類" if col=="pitch_type" else "許可列、球速不使用"))


def field_timing(col):
    if col.endswith("_before") or col in {"balls","strikes","pitch_number","appearance_id"}:
        return "該当起点前またはイベント直前"
    if col.endswith("_after") or col in {"pa_result","runs","description"}:
        return "イベント後。起点前のX不可。履歴ラベルまたは観測可否に限定"
    if col in {"pitch_type","plate_x","plate_z","home_WPA_pitch","attack_RE24_pa"}:
        return "当球・PA結果確定後。未来の起点調整不可"
    return "ID・観測・供給属性。時点は設計表で個別確認"


def state(frame, step):
    result = frame[["inning","inning_half"]].copy()
    sign = np.where(result.inning_half.eq("top"), -1, 1)
    result["gap"] = (frame[f"home_{step}"]-frame[f"away_{step}"]) * sign
    result["outs"] = frame[f"outs_{step}"]
    result["base"] = sum((2**(i-1))*frame[f"runner_{i}_{step}"].notna() for i in (1,2,3))
    return result


def attach_state(out, event, stage, prefix=""):
    values = state(event, stage)
    for col in values:
        out[prefix+col] = values[col].to_numpy()
    return out


def next_count(pitches, anchors, keys, rank="event_order"):
    result = pd.Series(0,index=anchors.index,dtype=int)
    pools = pitches.groupby(keys,sort=False,dropna=True).indices
    for key, idx in anchors.groupby(keys,sort=False,dropna=True).indices.items():
        lookup = pools.get(key)
        if lookup is not None:
            pool = np.sort(pitches[rank].to_numpy()[lookup])
            result.iloc[idx] = len(pool)-np.searchsorted(pool,anchors[rank].to_numpy()[idx],side="right")
    return result


def normalize(frames):
    events = frames["pitcher_appearance_events"].sort_values(["game_pk","event_order"]).reset_index(drop=True)
    if events.duplicated(["game_pk","event_order"]).any():
        raise ValueError("Duplicate official sequence")
    # Apply only the documented R3-2-R v3 corrections, located by physical pitch key.
    published_repair_keys = {(823854,16,2), (823263,73,7)}
    # v3 is represented by the official reconstruction for these event rows. Compare
    # the published repairs to event state through the quality audit; do not mutate rows.
    repair_count = sum(events.set_index(PITCH).index.isin(published_repair_keys))
    raw = frames["table_00"]
    classified = raw.description.fillna("").str.startswith(SWING + TAKE)
    geometry = raw[["plate_x","plate_z","sz_top","sz_bot"]].notna().all(axis=1) & raw.sz_top.gt(raw.sz_bot)
    raw_keys = raw[PITCH+["batter","pitcher"]].assign(swing_obs=classified, zone_obs=geometry)
    if raw_keys.duplicated(PITCH).any():
        raise ValueError("Duplicate Statcast pitch key")
    pitches = events.loc[yes(events.is_physical_pitch)].copy()
    pitches = pitches.merge(raw_keys,on=PITCH,how="left",validate="many_to_one")
    identity = pitches.batter.eq(pitches.batter_id) & pitches.pitcher.eq(pitches.pitcher_id)
    pitches["swing_obs"] = pitches.swing_obs.eq(True) & identity
    pitches["zone_obs"] = pitches.zone_obs.eq(True) & identity
    pitches["pit_seq"] = pitches.groupby("appearance_id",dropna=True).cumcount()
    first = pitches.drop_duplicates(PAK,keep="first").set_index(PAK)
    terminals = events.loc[yes(events.pa_terminal)].copy()
    if terminals.duplicated(PAK).any():
        raise ValueError("Duplicate completed PA")
    mapping = frames["pitcher_appearance_pa_map"]
    pure = mapping.loc[~yes(mapping.mixed_pitcher) & yes(mapping.actual_terminal_pitcher),PAK+["appearance_id"]]
    key = terminals.set_index(PAK).index
    term = terminals.copy()
    terminal_key = pd.MultiIndex.from_frame(terminals[PAK+["appearance_id"]])
    term["pure"] = terminal_key.isin(pd.MultiIndex.from_frame(pure))
    term["first_swing_obs"] = first.swing_obs.reindex(key).eq(True).to_numpy()
    term["first_pitcher"] = first.pitcher_id.reindex(key).to_numpy()
    term["first_batter"] = first.batter_id.reindex(key).to_numpy()
    term["first_pitch_order"] = first.event_order.reindex(key).to_numpy()
    term["first_left"] = first.batter_hand.reindex(key).to_numpy()
    term["first_pit_seq"] = first.pit_seq.reindex(key).to_numpy()
    for col in ("inning","inning_half","home_before","away_before","outs_before","runner_1_before","runner_2_before","runner_3_before"):
        term["pa_start_"+col]=first[col].reindex(key).to_numpy()
    term["half_pa_order"] = term.groupby(HALF).cumcount() + 1
    term["out"] = term.pa_result.isin(OUT) & term.outs_after.gt(term.outs_before)
    term["one_batter_out"] = term.pa_result.isin({"field_out","strikeout","sac_fly","sac_bunt"}) & term.outs_after.sub(term.outs_before).eq(1)
    term["a05_clean"] = term.one_batter_out | term.outs_after.eq(term.outs_before)
    term["pi_bf"] = term.groupby("appearance_id",dropna=True).cumcount()+1
    for i in ["before","after"]:
        term["risp_"+i] = term[f"runner_2_{i}"].notna() | term[f"runner_3_{i}"].notna()
    return events,pitches,term,repair_count


def cohorts(frames, events, pitches, term):
    group = term.groupby(HALF,sort=False)
    following = group[["at_bat_number","event_order","first_pitch_order","first_batter","first_pitcher","first_swing_obs",
                       "first_left","pure","pitcher_id","appearance_id"]].shift(-1)
    pre_columns = ["inning","inning_half","home_before","away_before","outs_before",
                   "runner_1_before","runner_2_before","runner_3_before"]
    previous = group[["at_bat_number","appearance_id","pure","one_batter_out","a05_clean","state_replay_confirmed","outs_after",
                      *["pa_start_"+c for c in pre_columns]]].shift(1)
    adjacent_next = following.at_bat_number.eq(term.at_bat_number.add(1))
    groups = {}
    movement = []
    def flags(target, source, label, eligible, who, hypothesis):
        keep = source.loc[eligible].copy()
        data = keep[["game_pk","half_index","event_order","batting_team_id","fielding_team_id","pitcher_id",
                     "batter_id","appearance_id","venue_id","attack_RE_after","attack_LI_before",
                     "home_WE_after","start_hand","batter_hand","pi_bf"]].rename(
                         columns={"attack_RE_after":"RE","attack_LI_before":"LI","home_WE_after":"WE"})
        data = attach_state(data, keep, "after")
        data = attach_state(data, keep, "before", "pre_")
        data["group"] = np.where(label.loc[keep.index],"E","C")
        data["actor"] = who.loc[keep.index]
        data["endpoint_observable"] = target.loc[keep.index].fillna(False).astype(bool)
        data["next_exists"] = following.event_order.loc[keep.index].notna()
        data["next_pitcher"] = following.first_pitcher.loc[keep.index]
        data["opponent"] = following.first_batter.loc[keep.index] if hypothesis=="A05" else keep.pitcher_id
        data["same_pitcher_next"] = following.first_pitcher.loc[keep.index].eq(keep.pitcher_id)
        data["elapsed"] = np.nan
        data["pitch_load"] = keep.first_pit_seq
        data["lineup_turn"] = ((keep.half_pa_order-1)%9)+1
        for i in (1,2,3,5,10):
            data[f"pa_{i}"] = group.cumcount(ascending=False).loc[keep.index].ge(i)
        if hypothesis == "A05":
            term["pure_appearance"] = term.appearance_id.where(term.pure)
            for i in range(1,11):
                valid = group["pure_appearance"].shift(-i).loc[keep.index].eq(keep.appearance_id)
                valid &= group.at_bat_number.shift(-i).loc[keep.index].eq(keep.at_bat_number.add(i))
                if i in (1,2,3,5,10):
                    data[f"pa_{i}"] &= valid
                    if i>1:
                        prior = max(h for h in (1,2,3,5,10) if h<i)
                        data[f"pa_{i}"] &= data[f"pa_{prior}"]
                else:
                    for h in (3,5,10):
                        if h>i:
                            data[f"pa_{h}"] &= valid
        return data

    runs = term.home_after.sub(term.home_before)+term.away_after.sub(term.away_before)
    hr = term.pa_result.eq("home_run")
    scoring = runs.gt(0) & term.pa_result.ne("home_run")
    base = yes(term.state_replay_confirmed)&term.outs_after.between(0,2)
    data = flags(following.first_swing_obs.eq(True)&adjacent_next,term,hr,(hr|scoring)&base,
                 following.first_batter,"A01")
    data["other_actor"] = data.pitcher_id
    data["history_group"] = data.group
    data["first_pitch_exists"] = following.first_pitch_order.loc[data.index].notna()
    groups["A01"] = data
    movement.append(("A01","HR/その他の得点を伴う完了PA",int(hr.sum()),int(scoring.sum())))
    movement.append(("A01","公式状態確認かつ半回継続",sum(hr&base),sum(scoring&base)))

    paired = (term.pure & previous.pure.eq(True) & previous.appearance_id.eq(term.appearance_id)
              & term.a05_clean & previous.a05_clean.eq(True)
              & previous.at_bat_number.eq(term.at_bat_number.sub(1))
              & previous.outs_after.eq(term.pa_start_outs_before))
    pair_count = term.one_batter_out.astype(int)+previous.one_batter_out.eq(True).astype(int)
    label = pair_count.eq(2)
    mask = paired & pair_count.ge(1) & base & yes(previous.state_replay_confirmed)
    next_pure = following.pure.eq(True) & following.appearance_id.eq(term.appearance_id) & following.first_pitch_order.notna() & adjacent_next
    data = flags(next_pure,term,label,mask,term.pitcher_id,"A05")
    pre = previous.loc[data.index].rename(columns={"pa_start_"+c:c for c in pre_columns})
    data = attach_state(data, pre, "before", "pre_")
    data["other_actor"] = data.opponent
    data["first_pitch_exists"] = following.first_pitch_order.loc[data.index].notna()
    groups["A05"] = data
    movement.append(("A05","同一半回・同一登板の純粋2連続PA",sum(paired&label),sum(paired&pair_count.eq(1))))
    movement.append(("A05","公式状態確認かつ半回継続",sum(mask&label),sum(mask&~label)))

    h = frames["offensive_half_innings"].set_index(HALF)
    halves = events.drop_duplicates(HALF,keep="last").set_index(HALF)
    risp = (events[["runner_2_before","runner_3_before","runner_2_after","runner_3_after"]]
            .notna().any(axis=1).groupby([events.game_pk,events.half_index]).any())
    confirmed = yes(events.state_replay_confirmed).groupby([events.game_pk,events.half_index]).all()
    halves = halves.join(h[["completed_three_outs","runs","last_event_order"]]).join(risp.rename("risp")).join(confirmed.rename("verified"))
    first_terminal = term.drop_duplicates(HALF).set_index(HALF)
    first_phys = pitches.drop_duplicates(HALF).set_index(HALF)
    eligible = yes(halves.completed_three_outs)&halves.runs.eq(0)&halves.outs_after.eq(3)
    eligible &= halves.event_order.eq(halves.last_event_order)
    for name,mask in [("三アウト完了かつ無失点",eligible),("半回全イベントの状態確認",eligible&halves.verified)]:
        movement.append(("A06",name,sum(halves.risp&mask),sum(~halves.risp&mask)))
    end = halves.loc[eligible & halves.verified].reset_index()
    later = pd.MultiIndex.from_frame(end[HALF].assign(half_index=end.half_index+2))
    start = first_phys.reindex(later).reset_index(drop=True)
    next_end = first_terminal.reindex(later).reset_index(drop=True)
    d = end[["game_pk","half_index","event_order","batting_team_id","fielding_team_id","pitcher_id",
             "batter_id","appearance_id","venue_id","start_hand","batter_hand"]].copy()
    d["pi_bf"] = np.nan  # Full appearance BF is unavailable at the fixed origin.
    d["pitch_load"] = np.nan
    d["lineup_turn"] = np.nan
    d["WE"],d["RE"],d["LI"]=end.home_WE_after,end.attack_RE_after,end.attack_LI_before
    d = attach_state(d,end,"after")
    first = events.drop_duplicates(HALF).set_index(HALF).reindex(pd.MultiIndex.from_frame(end[HALF]))
    d = attach_state(d,first,"before","pre_")
    d["base"] = 0  # completed-half state resets the bases, raw ending bases are LOB.
    d["group"] = np.where(end.risp,"E","C")
    d["actor"] = end.pitcher_id
    d["next_exists"] = later.isin(halves.index)
    d["same_pitcher_next"] = start.pitcher_id.eq(end.pitcher_id)&start.appearance_id.eq(end.appearance_id)
    d["first_pitch_exists"] = start.event_order.notna()
    d["endpoint_observable"] = (d.same_pitcher_next & next_end.pure.eq(True)
                                  & next_end.appearance_id.eq(end.appearance_id)
                                  & next_end.first_pitch_order.eq(start.event_order))
    d["next_pitcher"] = start.pitcher_id
    d["opponent"] = start.batting_team_id # opponent team known, the realized batter is not a baseline variable.
    d["other_actor"] = end.batter_id
    d["elapsed"] = (pd.to_datetime(start.start_time,utc=True,errors="coerce",format="mixed")
                    -pd.to_datetime(end.end_time,utc=True,errors="coerce",format="mixed")).dt.total_seconds().where(d.next_exists)
    remaining = d.same_pitcher_next.copy()
    for i in range(1,11):
        kth = term.loc[term.half_pa_order.eq(i)].set_index(HALF).reindex(later).reset_index(drop=True)
        remaining &= kth.pure.eq(True) & kth.appearance_id.eq(end.appearance_id)
        if i in (1,2,3,5,10):
            d[f"pa_{i}"] = remaining.copy()
    d["pa_1"] &= d.endpoint_observable
    groups["A06"] = d
    app = frames["pitcher_appearances"][["appearance_id","official_starter"]].drop_duplicates()
    for k,d in groups.items():
        old_index = d.index
        d = d.merge(app,on="appearance_id",how="left",validate="many_to_one")
        d.index = old_index
        # Count preceding actual pitches via event order, without using any future result.
        total = pitches.groupby(["game_pk","appearance_id"]).size()
        d["pitch_load"] = total.reindex(pd.MultiIndex.from_frame(d[["game_pk","appearance_id"]])).to_numpy() - next_count(pitches,d,["game_pk","appearance_id"])
        pa_total = term.groupby(["game_pk","appearance_id"]).size()
        d["pi_bf"] = pa_total.reindex(pd.MultiIndex.from_frame(d[["game_pk","appearance_id"]])).to_numpy() - next_count(term,d,["game_pk","appearance_id"])
        groups[k] = d
    return groups, movement


def support(d, columns, minimum=1):
    complete = d.dropna(subset=columns)
    sizes = complete.groupby(columns+["group"],dropna=False).size().unstack(fill_value=0)
    if not {"E","C"}.issubset(sizes.columns):
        return complete.iloc[:0], 0, ""
    shared = sizes.loc[sizes.E.ge(minimum)&sizes.C.ge(minimum),["E","C"]]
    keys = pd.MultiIndex.from_frame(complete[columns])
    target = pd.MultiIndex.from_frame(shared.reset_index()[columns])
    kept = complete.loc[keys.isin(target)]
    ratio = (shared.E/shared.C) if len(shared) else pd.Series(dtype=float)
    return kept,len(shared),float(np.median(ratio)) if len(ratio) else ""


def count_rows(data, hyp, stage, **extra):
    for label in ("E","C"):
        x=data.loc[data.group.eq(label)]
        yield dict(id=hyp,stage=stage,group=label,n=len(x),games=x.game_pk.nunique(),
                   pitchers=x.pitcher_id.nunique(),actors=x.actor.nunique(),
                   batting_teams=x.batting_team_id.nunique(),fielding_teams=x.fielding_team_id.nunique(),**extra)


def smd(a,b):
    scale=np.sqrt((a.var()+b.var())/2)
    return float((a.mean()-b.mean())/scale) if np.isfinite(scale) and scale>0 else None


def assess(groups,movement,pitches,output):
    size,shared,followers,ended,balance,within=[],[],[],[],[],[]
    primary={}
    for k,d in groups.items():
        if not d.endpoint_observable.le(d.next_exists).all():
            raise ValueError(f"Observed without opportunity: {k}")
        stages={"状態確認済み起点":d,"次機会あり":d.loc[d.next_exists],"主要観測機会":d.loc[d.endpoint_observable]}
        z=stages["主要観測機会"].copy()
        z["load_bin"] = pd.cut(z.pitch_load,[-1,15,30,60,90,np.inf],labels=False)
        z["gap_bin"] = z.gap.clip(-3,3)
        z["inning_bin"] = pd.cut(z.inning,[0,3,6,9,np.inf],labels=False)
        for name,subset in stages.items():
            size.extend(count_rows(subset,k,name))
        for mode,cols in {
            "S−厳密":["pre_inning","pre_inning_half","pre_gap","pre_outs","pre_base"],
            "S＋厳密":["inning","inning_half","gap","outs","base"],
            "S＋粗層（早中終延長、差±3で上限）":["inning_bin","inning_half","gap_bin","outs","base"],
            "S＋厳密＋主体":["inning","inning_half","gap","outs","base","actor"],
            "S＋厳密＋主体＋既知相手チーム":["inning","inning_half","gap","outs","base","actor","fielding_team_id" if k=="A01" else "batting_team_id"],
            "S＋厳密＋役割・投球数帯":["inning","inning_half","gap","outs","base","official_starter","load_bin"],
            "S＋厳密で各群2件以上":["inning","inning_half","gap","outs","base"],
        }.items():
            pool=z
            if k=="A01" and mode in {"S＋厳密","S＋厳密＋主体","S＋厳密＋主体＋既知相手チーム","S＋厳密＋役割・投球数帯","S＋厳密で各群2件以上"}:
                pool=z.loc[z.base.eq(0)]
            sub,cells,ratio=support(pool,cols,2 if "2件" in mode else 1)
            shared.extend(count_rows(sub,k,mode,cells=cells,median_group_ratio=ratio,pre_E=sum(pool.group.eq("E")),pre_C=sum(pool.group.eq("C")),
                                     ess="未算定・採用重みなし",cluster="未確定",basis="主要観測機会に限る診断。規準は未採用"))
            if mode=="S＋厳密":
                primary[k] = {"eligible":{x["group"]:x for x in count_rows(d,k,"状態確認済み起点")},
                              "observed":{x["group"]:x for x in count_rows(z,k,"主要観測機会")},
                              "support":{x["group"]:x for x in count_rows(sub,k,mode)},"cells":cells}
                for name,v in [("支持前",pool),("支持後",sub)]:
                    for var in ("inning","gap","outs","pitch_load","pi_bf","RE","LI","WE"):
                        a=v.loc[v.group.eq("E"),var].dropna()
                        b=v.loc[v.group.eq("C"),var].dropna()
                        balance.append(dict(id=k,stage=name,field=var,n_E=len(a),n_C=len(b),smd=smd(a,b),
                                            E_min=a.min(),E_max=a.max(),C_min=b.min(),C_max=b.max(),
                                            restriction="記述的、アウトカムを含まない。LIは原イベント前"))
            if mode in ("S＋厳密＋主体","S＋厳密＋主体＋既知相手チーム"):
                active=sub.actor.nunique()
                within.append(dict(id=k,stage=mode,actors_both=active,n_E=sum(sub.group.eq("E")),n_C=sum(sub.group.eq("C")),
                                   actors_E=sub.loc[sub.group.eq("E"),"actor"].nunique(),actors_C=sub.loc[sub.group.eq("C"),"actor"].nunique(),
                                   note="後続打者（A01）、投手本人（A05/A06）。同一試合を要求する比較は別仕様"))
        only=d.dropna(subset=["actor"])
        for stage,pool in [("学習内で両群",only),("主観測機会ありで両群",z.dropna(subset=["actor"]))]:
            a=set(pool.loc[pool.group.eq("E"),"actor"])
            b=set(pool.loc[pool.group.eq("C"),"actor"])
            within.append(dict(id=k,stage=stage,actors_both=len(a&b),n_E=sum(pool.group.eq("E")),n_C=sum(pool.group.eq("C")),
                               actors_E=len(a),actors_C=len(b),note="状態照合をする前の共通主体"))
        for g,x in d.groupby("group"):
            ended.extend(dict(id=k,group=g,reason=n,n=int(v) if v is not None else None,origin_n=len(x),
                              note="該当数を集計。交代代理と混合は排他でない")
                         for n,v in {"次機会なし（A06試合終了/他は同半回）":(~x.next_exists).sum(),
                                     "次機会あり・実投球確認なし":(x.next_exists&~x.first_pitch_exists).sum(),
                                     "次の実投球で投手IDが変化":(x.first_pitch_exists&~x.same_pitcher_next).sum(),
                                     "次機会あり・主要観測なし":(x.next_exists&~x.endpoint_observable).sum(),
                                     "経過秒確認":x.elapsed.ge(0).sum() if k=="A06" else None}.items())
            for h in (1,2,3,5,10):
                followers.append(dict(id=k,group=g,clock="味方次守備半回（本人）" if k=="A06" else "同半回・完了PA",
                                      h=h,n_origins=len(x),n_reachable=int(x[f"pa_{h}"].sum()),
                                      note="Yなし。A01はPA時計で初球観測は別表。A05/A06は同一投手で純粋PAの連続"))
        if k in ("A01","A05"):
            for g,x in d.groupby("group"):
                pitch_count=next_count(pitches,x,HALF if k=="A01" else HALF+["appearance_id"])
                for h in (1,3,5,10,20):
                    followers.append(dict(id=k,group=g,clock="同半回・実投球" if k=="A01" else "同半回・本人実投球",
                                          h=h,n_origins=len(x),n_reachable=int(pitch_count.ge(h).sum()),note="Yなし"))
        if k=="A06":
            primary[k]["next_elapsed_valid"] = int(d.elapsed.ge(0).sum())
    for name,rows in [("sample_size_audit",size),("common_support_audit",shared),("covariate_balance_audit",balance),
                      ("same_player_comparison_audit",within),("persistence_followup_audit",followers),("censoring_audit",ended)]:
        pd.DataFrame(rows).to_csv(output/f"{name}.csv",index=False)
    pd.DataFrame(movement,columns=["id","stage","n_E","n_C"]).to_csv(output/"sample_attrition_audit.csv",index=False)
    return primary


def power_probability(n1,n2,base,delta,alpha,deff):
    if min(n1,n2) == 0 or not 0 < base+delta < 1:
        return None
    nd=NormalDist()
    threshold=nd.inv_cdf(1-alpha/2)
    se=np.sqrt(deff*(base*(1-base)/n2+(base+delta)*(1-base-delta)/n1))
    value=abs(delta)/se
    return nd.cdf(value-threshold)+nd.cdf(-value-threshold)


def power_tables(summary,output):
    table,detect=[],[]
    for label,body in summary.items():
        n1=body["support"]["E"]["n"]
        n2=body["support"]["C"]["n"]
        for alpha in (.05,.05/3):
            for deff in (1,1.5,2,3):
                for base in ((.25,.35,.45) if label=="A01" else (.25,.32,.40)):
                    metadata=dict(id=label,n_E=n1,n_C=n2,alpha=alpha,design_effect=deff,baseline_rate=base,
                                  source="仮定した基準率。群別未来結果未使用",method="二側Wald近似、乗数は効果の実測値ではない")
                    for pp in (.5,1,2,3,5,10):
                        table.append(dict(metadata,delta_pp=pp,power=power_probability(n1,n2,base,pp/100,alpha,deff)))
                    for target in (.80,.90):
                        left,right=0,.35
                        upper=power_probability(n1,n2,base,right,alpha,deff)
                        mde=None
                        if upper is not None and upper>=target:
                            for _ in range(50):
                                mid=(left+right)/2
                                if power_probability(n1,n2,base,mid,alpha,deff)<target:
                                    left=mid
                                else:
                                    right=mid
                            mde=right*100
                        detect.append(dict(metadata,target_power=target,mde_pp=mde,
                                           status="概算" if mde is not None else "算定範囲外または支持不足"))
    for name,rows in [("power_analysis",table),("minimum_detectable_effect",detect)]:
        pd.DataFrame(rows).to_csv(output/f"{name}.csv",index=False)


def opportunities(frames, events, pitches, term, output):
    raw=frames["table_00"]
    mask=raw.description.fillna("").str.startswith(SWING+TAKE)
    geom=raw[["plate_x","plate_z","sz_top","sz_bot"]].notna().all(axis=1)&raw.sz_top.gt(raw.sz_bot)
    zone=raw.plate_x.abs().le(.83)&raw.plate_z.ge(raw.sz_bot)&raw.plate_z.le(raw.sz_top)
    first=pitches.drop_duplicates(PAK)
    movement={"初球：物理球":len(first),"初球：判定可能":int(first.swing_obs.sum()),"Swing：投球記述分類可":int(mask.sum()),
              "Chase：ゾーン外・Swing分類可":int((geom&~zone&mask).sum()),
              "Zone Swing：ゾーン内・Swing分類可":int((geom&zone&mask).sum()),
              "Zone：位置と境界あり":int(geom.sum()),"球種：提供ラベルあり":int(raw.pitch_type.notna().sum()),
              "コース：座標あり":int(raw[["plate_x","plate_z"]].notna().all(axis=1).sum()),
              "カウント別：両カウント記録あり":int(raw[["balls","strikes"]].notna().all(axis=1).sum()),
              "打席結果：公式完了PA":len(term),"投手結果：同一投手の純粋PA":int(term.pure.sum()),
              "無失点・得点結果：完了半回":int(yes(frames["offensive_half_innings"].completed_three_outs).sum())}
    pd.DataFrame([dict(indicator=k,n=v,scope="許可学習試合、非群別の観測機会",numerator="未集計",
                       caveat="physical firstとStatcast判定を照合。Swing判定規則・ゾーン境界は候補")
                  for k,v in movement.items()]).to_csv(output/"observation_opportunity_audit.csv",index=False)
    a,b,c=(frames[key] for key in ("table_01","table_04","table_05"))
    choices={"投手交代":yes(a.confirmed_flag).sum(),"代打":(yes(b.confirmed_flag)&yes(b.pinch_hitter_flag)).sum(),
             "代走":(yes(b.confirmed_flag)&yes(b.pinch_runner_flag)).sum(),
             "犠打":(yes(c.confirmed_flag)&yes(c.sacrifice_bunt_flag)).sum(),
             "敬遠":term.pa_result.eq("intent_walk").sum(),
             "盗塁企図候補":events.event_type.fillna("").str.startswith(("stolen_base","caught_stealing","pickoff_caught_stealing")).sum(),
             "続投":None}
    pd.DataFrame([dict(choice=k,recorded=int(v) if v is not None else None,risk_set="未確認",
                       missing="控え・起用制約・ベンチ意図。成立可能だった機会は実行記録からは確定しない")
                  for k,v in choices.items()]).to_csv(output/"decision_risk_set_feasibility.csv",index=False)
    return movement


def occurrence(events,pitches,term,halves,output):
    group=term.groupby(HALF,sort=False)
    home=term.home_after-term.home_before
    away=term.away_after-term.away_before
    runs=home+away
    margin=state(term,"before").gap
    post=state(term,"after").gap
    run=term.pa_result.isin(REACH)
    previous=run.groupby([term.game_pk,term.half_index]).shift().eq(True)
    previous_out=group.out.shift().eq(True)
    raw_type=events.event_type.fillna("")
    slices={"安打":term.pa_result.isin(HIT),"長打":term.pa_result.isin({"double","triple","home_run"}),
            "HR":term.pa_result.eq("home_run"),"通常四球":term.pa_result.eq("walk"),
            "死球":term.pa_result.eq("hit_by_pitch"),"連続出塁2":run&previous,
            "得点PA":runs.gt(0),"追い上げ":margin.lt(post)&post.lt(0),
            "同点":margin.lt(0)&post.eq(0),"逆転":margin.lt(0)&post.gt(0),
            "追加点":margin.gt(0)&post.gt(margin),"得点圏出塁":term.risp_before&run,
            "得点圏非出塁":term.risp_before&~run,"連続アウト2":term.out&previous_out,
            "奪三振":term.pa_result.str.startswith("strikeout",na=False),
            "三者凡退":yes(halves.completed_three_outs)&halves.half_index.notna() &
                       halves.set_index(HALF).index.isin(group.size().loc[lambda x:x.eq(3)].index) & halves.runs.eq(0),
            "無失点半回":yes(halves.completed_three_outs)&halves.runs.eq(0),
            "併殺":term.pa_result.str.contains("double_play",na=False),"失策":term.pa_result.eq("field_error"),
            "盗塁":raw_type.str.startswith("stolen_base"),"盗塁死":raw_type.str.startswith(("caught_stealing","pickoff_caught_stealing")),
            "走者イベント候補":raw_type.str.startswith(("stolen_base","caught_stealing","pickoff","wild_pitch","passed_ball","balk"))}
    strike=slices["奪三振"];slices["連続奪三振2"]=strike&strike.groupby(term.appearance_id).shift().eq(True)&group.appearance_id.shift().eq(term.appearance_id)
    table=[]
    for name,mask in slices.items():
        scope=events if name in {"盗塁","盗塁死","走者イベント候補"} else halves if name.endswith("半回") or name=="三者凡退" else term
        if name=="三者凡退":
            name="完了・無失点・3完了PAの代理（三者凡退の公式定義とは別）"
        table.append(dict(event=name,n=int(mask.sum()),games=int(scope.loc[mask,"game_pk"].nunique()),
                          source="R3-2-R v2 公式再構築", status="訓練の事象頻度・比較群は別"))
    pd.DataFrame(table).to_csv(output/"event_count_audit.csv",index=False)


def secondary_opportunities(term, frames, output):
    """Count exposure candidates and available sequence opportunity for secondary A designs."""
    half = term.groupby(HALF, sort=False)
    app = term.groupby("appearance_id", sort=False)
    valid = yes(term.state_replay_confirmed)
    same_next = half.appearance_id.shift(-1).eq(term.appearance_id) & half.pure.shift(-1).eq(True)
    next_pa = half.event_order.shift(-1).notna()
    margin = state(term,"before").gap
    post = state(term,"after").gap
    reach = term.pa_result.isin(REACH)
    prior_reach = reach.groupby([term.game_pk,term.half_index]).shift(1).eq(True)
    strike = term.pa_result.str.startswith("strikeout",na=False)
    past_strike = strike.groupby(term.appearance_id).shift(1).eq(True)&half.appearance_id.shift(1).eq(term.appearance_id)
    same_person = term.groupby(["game_pk","batter_id"]).event_order.shift(-1).notna()
    prior_ending = half.event_order.shift(1).notna()
    hits = term.pa_result.eq("home_run")
    walk = term.pa_result.isin({"walk","hit_by_pitch"})
    halves=frames["offensive_half_innings"]
    prev_half=halves[HALF].assign(half_index=halves.half_index+1)
    next_half_exists=pd.MultiIndex.from_frame(prev_half).isin(pd.MultiIndex.from_frame(halves[HALF]))
    terminal_score = term.home_after.sub(term.home_before)+term.away_after.sub(term.away_before)
    rel = [
        ("A02",margin.lt(0)&post.gt(0),margin.lt(0)&post.lt(0)&post.gt(margin),next_pa,"逆転と接近のイベント候補。相手の後続時計は未照合"),
        ("A03",reach&prior_reach,reach^prior_reach,next_pa&prior_ending,"固定2PA、完了終端。カウントは出塁順でなく機会"),
        ("A04",term.risp_before&reach,term.risp_before&~reach,same_person,"RISPの出塁/非出塁の代理。次本人の行動機会の有無"),
        ("A07",strike&past_strike,strike^past_strike,same_next&term.pure&half.pure.shift(1).eq(True)&half.appearance_id.shift(1).eq(term.appearance_id),"固定2PA中2K/1K、同一投手。Kの派生定義に注意"),
        ("A08",hits|walk,~(hits|walk),same_next&term.pure,"HR・四死球は別感度。公式バント、敬遠、通常対照の精査が必要"),
        ("A12",hits,~hits,next_pa&same_person,"同起点で本人・後続の2機会。両方観測される集団への選択"),
    ]
    rows=[]
    for hid,e,c,opportunity,sem in rel:
        candidate=valid
        for lab,mask in [("E",e),("C",c)]:
            pool=term.loc[candidate&mask]
            obs=pool.loc[opportunity.loc[pool.index]]
            rows.append(dict(id=hid,group=lab,event_n=len(pool),observed_n=len(obs),
                             games=obs.game_pk.nunique(),players=obs.pitcher_id.nunique() if hid in {"A07","A08"} else obs.batter_id.nunique(),
                             state_support="未算定・対照の厳密仕様保留",definition=sem))
    for hid,title,mask in [("A09","味方攻撃の得点半回",halves.runs.gt(0)),("A10","味方守備の完了無失点",halves.runs.eq(0))]:
        completed=yes(halves.completed_three_outs)
        for lab,eligible in [("E",completed&mask),("C",completed&~mask)]:
            rows.append(dict(id=hid,group=lab,event_n=sum(eligible),observed_n=sum(eligible&next_half_exists),
                             games=halves.loc[eligible&next_half_exists,"game_pk"].nunique(),players=None,
                             state_support="未算定・先頭選手と守備のRISP別機会は未照合",definition=title+"。次半回存在のみ"))
    observed_change=frames["table_01"].loc[yes(frames["table_01"].confirmed_flag)]
    rows.append(dict(id="A11",group="E",event_n=len(observed_change),observed_n=None,games=observed_change.game_pk.nunique(),
                     players=None,state_support="対照定義不能",definition="公式照合済み投手交代。後続の割当と続投の起用可能集合は別"))
    rows.append(dict(id="A11",group="C",event_n=None,observed_n=None,games=None,players=None,
                     state_support="真の続投リスク集合未確認",definition="他に起用可能な投手を特定できない"))
    pd.DataFrame(rows).to_csv(output/"_secondary_counts.csv",index=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    base=args.base
    out=args.output
    out.mkdir(parents=True,exist_ok=False)
    games=fixed_games(base)
    frames=load_inputs(base,games,out)
    events,pitches,term,repair_count=normalize(frames)
    groups,movement=cohorts(frames,events,pitches,term)
    summary=assess(groups,movement,pitches,out)
    secondary_opportunities(term,frames,out)
    power_tables(summary,out)
    metrics=opportunities(frames,events,pitches,term,out)
    occurrence(events,pitches,term,frames["offensive_half_innings"],out)
    stats=dict(assessments=summary,opportunities=metrics,events=len(events),pitches=len(pitches),pa=len(term),games=events.game_pk.nunique(),
               two_documented_pitch_keys_in_training=repair_count,
               train_dates=games.loc[games.dataset_split.eq("train"),"game_date"].nunique(),
               final_content_rows=0,validation_payload_rows=0,
               now=datetime.now().astimezone().isoformat())
    (out/"_preflight_summary.json").write_text(json.dumps(stats,indent=2,ensure_ascii=False,default=int))
    print(json.dumps(stats,ensure_ascii=False,default=int)[:2300])


if __name__ == "__main__":
    main()
