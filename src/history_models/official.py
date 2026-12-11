"""Validate existing PBP and interval mappings; never fetch data."""
from pathlib import Path
import gzip
import json
import hashlib
import numpy as np
import pandas as pd


def inspect_pbp(entry):
    result = dict(game_pk=int(entry["game_pk"]), kind=entry.get("kind"), available=False,
                  reason="missing_file", play_count=0)
    path = Path(str(entry.get("pbp_path", "")))
    if not path.is_file():
        return result, {}
    try:
        expected = entry.get("pbp_sha256")
        if pd.isna(expected) or not expected:
            expected = entry.get("sha256") if entry.get("kind") == "feed" else None
        if pd.notna(expected) and expected:
            with path.open("rb") as f:
                actual_hash = hashlib.file_digest(f, "sha256").hexdigest()
            if actual_hash != expected:
                raise ValueError("PBP_hash_mismatch")
        with (gzip.open(path, "rt") if path.suffix == ".gz" else path.open()) as f:
            payload = json.load(f)
        actual = payload.get("gamePk")
        if actual is not None and int(actual) != result["game_pk"]:
            raise ValueError("game_id_mismatch")
        plays = payload.get("allPlays", payload.get("liveData", {}).get("plays", {}).get("allPlays", []))
        if not plays:
            raise ValueError("no_plays")
        mapped = {}
        for play in plays:
            n = int(play["atBatIndex"]) + 1
            if n in mapped or not isinstance(play.get("playEvents"), list):
                raise ValueError("duplicate_or_malformed_PA")
            mapped[n] = play
        result.update(available=True, reason="valid_cached_PBP", play_count=len(mapped))
        return result, mapped
    except (OSError, ValueError, TypeError, KeyError) as e:
        result["reason"] = "corrupt_or_unusable_PBP:" + type(e).__name__
        return result, {}


def interval_events(p, manifest, matches, events, states):
    """Outputs refer to this PA interval; calculate() shifts them strictly earlier.

    A confirmed absence requires usable PBP, official PA identity/result/score
    matching and absence in the PBP. A recorded occurrence also requires an exact
    canonical event-order match to confirmed E2 runner and event-state records.
    """
    from baseline_models.design import KEY
    if manifest.game_pk.duplicated().any() or matches.duplicated(KEY).any():
        raise ValueError("Duplicate official source keys")
    coverage, playmap = [], {}
    for entry in manifest.to_dict("records"):
        record, plays = inspect_pbp(entry)
        coverage.append(record)
        for n, play in plays.items():
            playmap[(int(entry["game_pk"]), n)] = play
    coverage = pd.DataFrame(coverage)
    usable = set(coverage.loc[coverage.available, "game_pk"])
    matching = matches.set_index(KEY).confirmed
    state_index = states.set_index("event_id")
    if not state_index.index.is_unique:
        raise ValueError("Duplicate canonical event IDs")
    out = p.copy()
    out["feed_known"] = out.game_pk.isin(usable)
    for short, pattern in [("cs", "caught_stealing"), ("wp", "wild_pitch")]:
        relevant = events.official_event_type.str.contains(pattern, na=False) | events.advance_method.str.contains(pattern, na=False)
        grouped = {key: frame for key, frame in events[relevant].groupby(KEY)}
        values, reasons = [], []
        for row in p.itertuples():
            key = (int(row.game_pk), int(row.at_bat_number))
            play = playmap.get(key)
            reason, value = "record_unknown", np.nan
            if row.game_pk not in usable:
                reason = "pbp_unavailable"
            elif play is None:
                reason = "PA_not_in_PBP"
            elif (int(play.get("matchup", {}).get("batter", {}).get("id", -1)) != int(row.batter_end)
                  or int(play.get("matchup", {}).get("pitcher", {}).get("id", -1)) != int(float(row.pitcher_end))
                  or int(play.get("about", {}).get("inning", -1)) != int(row.inning)
                  or bool(play.get("about", {}).get("isTopInning")) != (row.inning_topbot == "Top")):
                reason = "PBP_identity_unmatched"
            elif matching.get(key, False) != True:
                reason = "PA_identity_result_score_unmatched"
            else:
                pes = {int(pe["index"]): pe for pe in play["playEvents"] if "index" in pe}
                expected = getattr(row, "Y_actual_pitches", None)
                observed_pitches = sum(bool(pe.get("isPitch") or pe.get("type") == "pitch") and pe.get("details", {}).get("call", {}).get("code") not in ["AB", "AC"] for pe in pes.values())
                if pd.notna(expected) and observed_pitches < expected:
                    values.append(np.nan)
                    reasons.append("interval_incomplete")
                    continue
                official_hit = any(pattern in str(pe.get("details", {}).get("eventType", "")) for pe in pes.values())
                official_hit |= any(pattern in str(r.get("details", {}).get("eventType", "")) for r in play.get("runners", []))
                candidates = grouped.get(key)
                if candidates is None:
                    value, reason = (np.nan, "event_mapping_unknown") if official_hit else (0., "confirmed_no_event")
                else:
                    good = []
                    for event in candidates.itertuples():
                        parts = event.event_id.split("/")
                        state = state_index.loc[event.event_id] if event.event_id in state_index.index else None
                        valid = (len(parts) == 4 and parts[:3] == ["mlb", str(key[0]), str(key[1])]
                                 and parts[3].isdigit() and int(parts[3]) in pes and event.confirmed_flag == True
                                 and state is not None and state.confirmed_flag == True
                                 and int(state.game_pk) == key[0] and int(state.at_bat_number) == key[1]
                                 and int(state.event_order) == int(parts[3]))
                        good.append(valid)
                    value, reason = (1., "confirmed_event") if all(good) and official_hit else (np.nan, "event_time_or_ID_unconfirmed")
            values.append(value)
            reasons.append(reason)
        out["event_" + short] = values
        out["event_" + short + "_reason"] = reasons
    return out, coverage
