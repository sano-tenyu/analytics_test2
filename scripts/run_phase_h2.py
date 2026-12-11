"""Repair-only reevaluation: original grid/rule, selective reuse, independent output."""
import argparse,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config",required=True,type=Path)
    ap.add_argument("--output",required=True,type=Path)
    ap.add_argument("--safe-inputs",required=True,type=Path)
    ap.add_argument("--previous",required=True,type=Path)
    ap.add_argument("--stage",choices=["cv","all"],default="all")
    args=ap.parse_args()
    if not args.output.name.startswith("history_model_repair_") or args.output.resolve()==args.previous.resolve():
        ap.error("Independent history_model_repair_ output required")
    if (args.output/"h_summary.csv").exists():
        ap.error("Completed H2 output is protected; choose a new output")
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(args.safe_inputs.resolve())
    os.environ.setdefault("MPLCONFIGDIR",str(args.output/"matplotlib_cache"))
    from history_models.run import run
    root=Path(json.loads(args.config.read_text())["data_root"])
    run(root,args.output,resume=True,cv_only=args.stage=="cv",repair_from=args.previous)

if __name__=="__main__":main()
