"""Review original per-game PBP for known discrepancy games only."""
import json, gzip
from pathlib import Path
import pandas as pd
from phase_k_r3_2_audit import OLD, OUT, sha, read, save
def main():
    acq=read("acquisition_log").set_index("game_pk")
    targets={823854,823263,823317}
    assert targets<=set(acq.index)
    source=next(iter(json.loads((OLD/"read_sources.json").read_text())))
    root=Path(source).parents[1]
    manifest_path=root/"supplement_build_20261127/official_game_data_manifest.csv"
    expected=json.loads((OLD/"read_sources.json").read_text())[str(manifest_path)]
    assert sha(manifest_path)==expected
    m=pd.read_csv(manifest_path).set_index("game_pk")
    result=[]
    for game in sorted(targets):
        ac=acq.loc[game]
        path=Path(ac.path)
        assert sha(path)==ac.sha256
        payload=json.load(gzip.open(path,"rt"))
        if ac.kind=="feed":
            box=payload["liveData"]["boxscore"]
            plays=payload["liveData"]["plays"]["allPlays"]
        else:
            box=payload
            r=m.loc[game]
            path=Path(r.pbp_path)
            if not path.is_absolute():path=manifest_path.parent/path
            assert sha(path)==r.pbp_sha256
            pb=json.loads(path.read_text())
            plays=pb.get("allPlays",pb.get("liveData",{}).get("plays",{}).get("allPlays"))
        if game==823317:
            pitcher=box["teams"]["away"]["players"]["ID607536"]
            result.append(dict(game_pk=game,kind="zero_pitch_boxscore",pa=None,description=json.dumps(pitcher.get("stats",{}).get("pitching",{})),details=json.dumps(pitcher.get("gameStatus",{})),source=str(path)))
            for play in plays:
                for pe in play.get("playEvents",[]):
                    if pe.get("player",{}).get("id")==607536 or pe.get("replacedPlayer",{}).get("id")==607536:
                        result.append(dict(game_pk=game,kind="player_action",pa=play["atBatIndex"]+1,description=pe.get("details",{}).get("description"),details=json.dumps(pe),source=str(path)))
        else:
            evidence=pd.read_csv(OUT/"outs_event_evidence.csv")
            orders={823854:[71,72],823263:[376,377]}[game]
            pas=set(evidence.loc[evidence.game_pk.eq(game)&evidence.event_order.isin(orders),"at_bat_number"])
            for play in plays:
                n=play["atBatIndex"]+1
                if n not in pas:continue
                for pe in play.get("playEvents",[]):
                    result.append(dict(game_pk=game,kind="PBP event",pa=n,description=pe.get("details",{}).get("description"),details=json.dumps({"index":pe["index"],"count":pe.get("count"),"eventType":pe.get("details",{}).get("eventType"),"runners":[r for r in play.get("runners",[]) if r.get("details",{}).get("playIndex")==pe["index"]]}),source=str(path)))
    save("official_discrepancy_evidence",pd.DataFrame(result))
    print(pd.DataFrame(result)[["game_pk","kind","pa","description"]].to_string(index=False))
if __name__=="__main__":
    main()
