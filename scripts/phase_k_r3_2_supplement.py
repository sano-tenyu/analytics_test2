"""Create versioned corrections and registries without fitting any models."""
import json, hashlib
from pathlib import Path
import pandas as pd
import joblib
from phase_k_r3_2_audit import OLD, OUT, K, save, read, sha, git

def main():
    assert git("branch","--show-current")=="development_13"
    v=pd.read_csv(OUT/"venue_game_id_mapping.csv").set_index("game_pk")
    corrections=[]
    for split in ["train","validation"]:
        source=K/f"{split}_decorated.joblib"
        assert sha(source)==(K/f"{split}_decorated.joblib.sha256").read_text().strip()
        frames=joblib.load(source)
        for i,frame in enumerate(frames):
            if not isinstance(frame,pd.DataFrame) or "game_pk" not in frame: continue
            assert set(frame.game_pk)<=set(v.index[v.dataset_split.eq(split)])
            ids=frame.game_pk.map(v.venue_id)
            original=frame["venue_id"] if "venue_id" in frame else pd.Series(index=frame.index,dtype=float)
            old=pd.to_numeric(original,errors="coerce")
            conflicting=old.notna()&ids.notna()&old.ne(ids)
            assert not conflicting.any()
            corrected=old.combine_first(ids)
            key=[c for c in ["game_pk","at_bat_number","pitch_number"] if c in frame]
            patch=frame[key].copy()
            patch["venue_id_before"]=old
            patch["venue_id_after"]=corrected
            patch["changed"]=old.isna()&corrected.notna()
            patch.to_csv(OUT/f"venue_patch_{split}_{i}.csv.gz",index=False)
            corrections.append(dict(table=f"{split}_{i}",rows=len(frame),missing_before=int(old.isna().sum()),missing_after=int(corrected.isna().sum()),new_values=int(patch.changed.sum()),conflicts=int(conflicting.sum()),source="official gameData.venue via verified game_pk"))
    save("before_after_data_comparison",pd.DataFrame(corrections))
    ev=read("pitcher_appearance_events")
    app=read("pitcher_appearances")
    terminal=ev.loc[ev.pa_terminal,["appearance_id","event_id","pa_result"]].copy()
    # Terminal PBP play can be a runner-only event; retain play row, give a separate count.
    runner_only=terminal.pa_result.str.fullmatch(r"(?:caught_stealing|pickoff|pickoff_caught_stealing|stolen_base)_(?:1b|2b|3b|home)|wild_pitch|passed_ball|balk",na=False)
    grouped=terminal.assign(runner_only=runner_only).groupby("appearance_id").agg(original_terminal_play_count=("event_id","size"),runner_only_count=("runner_only","sum"))
    result=app[["appearance_id","game_pk","official_battersFaced"]].merge(grouped,on="appearance_id",how="left")
    result["terminal_nonrunner_play_count"]=result.original_terminal_play_count-result.runner_only_count
    result["candidate_difference"]=result.terminal_nonrunner_play_count-result.official_battersFaced
    result["status"]="review_required"
    result.loc[result.candidate_difference.eq(0),"status"]="matches_official_count"
    result.loc[result.original_terminal_play_count.isna(),"status"]="unknown"
    save("pitcher_bf_definition_patch",result)
    save("runner_only_terminal_events",terminal.loc[runner_only])
    print(pd.DataFrame(corrections).to_string(index=False))
    print(result.status.value_counts())
    # Copy pre-existing F results with documented training-only scope.
    f=Path("docs/phase_f_hypothesis_results.md").read_text().splitlines()
    rows=[]
    for line in f:
        if line.startswith("| "):
            fields=[x.strip() for x in line.split("|")[1:-1]]
            if fields[0].isdigit() and len(fields)==8:
                rows.append(fields)
    save("hypothesis_36_review",pd.DataFrame(rows,columns=["hypothesis_id","n_A","n_B","effect","ci_low","ci_high","q_value","classification"]))
    save("p06_model_specifications",pd.DataFrame([("0","S","全比較と同じ対象"),("1","S + 直前攻撃H","攻撃後点差を調整した追加情報"),("2","S + 介在守備H","介在守備の独自情報"),("3","S + 両H","双方の増分")],columns=["model","features","estimand"]))
    save("p06_eligibility_definition",pd.DataFrame([("A","official save or blown on completed game, previous attack observed","事後条件、1,674件"),("B","nonstarter, lead>0 and lead<=3 or tying runner on base/at bat/on deck; entry known","研究代理、役割とイニングを事前層別、公式成立の判定不能を保持"),("C","entry and previous attack known; outcome-specific coverage","登板中得点・被出塁・K・WPA・RE24")],columns=["spec","eligibility","interpretation"]))
if __name__=="__main__":
    main()
