#!/usr/bin/env python3
"""Run only J, on development_7, using sealed train/validation partitions."""
import argparse,json,sys,os,subprocess,shutil,fcntl
from pathlib import Path
import joblib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import digest
from phase_j.data import JSource,extra_paths,save_cache,load_cache
from baseline_models.safe_input import prepare

def main():
    a=argparse.ArgumentParser();a.add_argument("--stage",choices=["prepare","j1","j2","j3","report","audit"],required=True);a.add_argument("--output",type=Path);args=a.parse_args()
    repo=Path(__file__).resolve().parents[1];os.chdir(repo)
    branch=subprocess.check_output(["git","branch","--show-current"],text=True).strip()
    if branch!="development_7":raise RuntimeError("Only development_7 is allowed")
    root=Path(json.loads((repo/"config/paths.local.json").read_text())["data_root"])
    base=root/"research_pa_2026_build";out=args.output or base/"phase_j_temporal_intervention_behavior_20261216"
    if not out.name.startswith("phase_j_temporal_intervention_behavior_") or out.parent.resolve()!=base.resolve():raise ValueError("Use a new J-specific directory under the research data root")
    out.mkdir(exist_ok=True)
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(base/"history_model_repair_20261211/input_partitions")
    lock=(out/(args.stage+".lock")).open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=repo/"docs/phase_j_analysis_plan.md";saved=out/"analysis_plan.md"
    if not saved.exists():shutil.copyfile(plan,saved)
    elif digest(plan)!=digest(saved):raise ValueError("Analysis plan changed after freeze")
    if args.stage in ["prepare","j1"] and not (out/"train_input.joblib").exists():
        if not (out/"input_partitions/index.json").exists():prepare(extra_paths(root),base/"metric_build_20261127/game_split_2026.csv",out/"input_partitions")
        source=JSource(root,out/"input_partitions");p,raw=source.load_partition("train");save_cache((p,raw,source),out/"train_input.joblib")
    if args.stage=="prepare":return
    if args.stage=="j1":
        from phase_j.modeling import run
        p,raw,source=load_cache(out/"train_input.joblib");run(source,p,raw,out)
    elif args.stage in ["j2","j3"]:
        if not (out/"J1/training_family_selection.json").is_file():raise ValueError("Training selection not frozen")
        source=JSource(root,out/"input_partitions");source.validation_open=True
        parts=[]
        for split in ["train","validation"]:
            p,raw,_=load_cache(out/(split+"_input.joblib"))
            prepared=load_cache(out/"J1/prepared_final.joblib")[0 if split=="train" else 1]
            if not p[["game_pk","at_bat_number"]].equals(prepared[["game_pk","at_bat_number"]]):raise ValueError("Metric keys disagree")
            p[["re_before","li_before"]]=prepared[["re_before","li_before"]]
            parts.append((split,p,raw))
        if args.stage=="j2":
            from phase_j.interventions import run
        else:
            from phase_j.behavior import run
        run(source,parts,out)
    else:
        from phase_j.reporting import run
        run(repo,out,args.stage)
if __name__=="__main__":main()
