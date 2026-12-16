#!/usr/bin/env python3
"""K-only stages. Never invoke L, mutate Git, or rewrite J artifacts."""
import argparse,json,sys,subprocess,fcntl,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.data import digest

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--stage",choices=["prepare","train","predict","analyze","audit","report"],required=True);parser.add_argument("--output",type=Path);args=parser.parse_args()
    repo=Path(__file__).resolve().parents[1];os.chdir(repo)
    if subprocess.check_output(["git","branch","--show-current"],text=True).strip()!="development_8":raise ValueError("development_8 required")
    root=Path(json.loads((repo/"config/paths.local.json").read_text())["data_root"]);base=root/"research_pa_2026_build";out=args.output or base/"phase_k_m_indicator_validation_20261216"
    if args.stage=="prepare":
        from phase_k.setup import initialize
        initialize(repo,base,out);return
    if not out.name.startswith("phase_k_m_indicator_validation_") or out.parent.resolve()!=base.resolve():raise ValueError("K-specific output required")
    initial=json.loads((out/"initial_environment.json").read_text())
    if digest(repo/"docs/phase_k_analysis_plan.md")!=initial["plan_sha256"] or digest(out/"analysis_plan.md")!=initial["plan_sha256"]:raise ValueError("K plan changed after freeze")
    lock=(out/"pipeline.lock").open("a");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    j=base/"phase_j_temporal_intervention_behavior_20261216";i=base/"phase_i_existing_model_comparison_20261211";h2=base/"history_model_repair_20261211_r2"
    if args.stage=="train":
        from phase_k.workflow import training
        training(j,out)
    elif args.stage=="predict":
        from phase_k.workflow import new_predictions,import_j,import_i,supplement_scores
        import pandas as pd
        split=pd.read_csv(base/"metric_build_20261127/game_split_2026.csv")
        import_j(j,out,split);new_predictions(j,out);supplement_scores(j,out);import_i(i,h2,out,split)
    elif args.stage=="analyze":
        from phase_k.analysis import run
        run(repo,j,out)
    else:
        from phase_k.reporting import run
        run(repo,j,out,args.stage)
if __name__=="__main__":main()
