"""Audit PBP interval sufficiency against observed physical-pitch counts, sealed inputs only."""
import argparse,json,os,sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import Source,write_csv
from history_models.official import inspect_pbp

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",type=Path,required=True);ap.add_argument("--output",type=Path,required=True);ap.add_argument("--safe-inputs",type=Path,required=True);a=ap.parse_args()
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(a.safe_inputs)
    root=Path(json.loads(a.config.read_text())["data_root"]);s=Source(root);summary=[];issues=[]
    for split in ("train","validation"):
        p=s.read(s.rebuilt/"future_outcome_build_20261127/pitch_behavior_outcome_2026.csv",["game_pk","at_bat_number","Y_actual_pitches"],split,True)
        manifest=s.read(s.e2/"official_game_data_manifest.csv",["game_pk","kind","status","pbp_path","sha256","pbp_sha256"],split)
        refs={}
        for e in manifest.to_dict("records"):
            path=Path(e["pbp_path"]);e["pbp_path"]=str(path if path.is_absolute() else s.e2/path)
            status,plays=inspect_pbp(e)
            for n,play in plays.items():refs[(e["game_pk"],n)]=play
        less=missing=badorder=checked=0
        for row in p.itertuples():
            play=refs.get((row.game_pk,row.at_bat_number))
            if play is None:missing+=1;continue
            pes=play["playEvents"];order=[pe.get("index") for pe in pes]
            valid=all(isinstance(i,int) for i in order) and order==sorted(set(order))
            if not valid:badorder+=1
            observed=sum(bool(pe.get("isPitch") or pe.get("type")=="pitch") and pe.get("details",{}).get("call",{}).get("code") not in ["AB","AC"] for pe in pes)
            if pd.notna(row.Y_actual_pitches):
                checked+=1
                if observed<row.Y_actual_pitches:
                    less+=1;issues.append(dict(partition=split,game_pk=row.game_pk,at_bat_number=row.at_bat_number,raw_physical_pitches=row.Y_actual_pitches,pbp_physical_pitches=observed))
        summary.append(dict(partition=split,PA=len(p),checked_pitch_counts=checked,PBP_shorter_than_observed=less,PA_without_PBP=missing,bad_event_order=badorder))
    write_csv(pd.DataFrame(summary),a.output,"h2_interval_coverage_audit")
    write_csv(pd.DataFrame(issues,columns=["partition","game_pk","at_bat_number","raw_physical_pitches","pbp_physical_pitches"]),a.output,"h2_interval_coverage_issues")
    print(pd.DataFrame(summary).to_string(index=False))
