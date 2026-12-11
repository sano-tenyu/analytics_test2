"""Run Phase H using the existing local project configuration."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",required=True,type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--stage",choices=["cv","all"],default="all")
    args = parser.parse_args()
    root = Path(json.loads(args.config.read_text())["data_root"]).expanduser()
    output = args.output or root/"research_pa_2026_build/history_model_build_20261204"
    if args.stage == "cv" and (output / "h_summary.csv").exists():
        parser.error("Choose a separate output folder for a CV-only run after validation")
    os.environ.setdefault("MPLCONFIGDIR",tempfile.mkdtemp(prefix="phase_h_mpl_"))
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
    from history_models.run import run
    run(root,output,resume=args.resume,cv_only=args.stage=="cv")


if __name__ == "__main__":
    main()
