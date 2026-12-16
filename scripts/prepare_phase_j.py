"""Prepare additional J inputs by ID-only byte routing; never parse test outcomes."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from baseline_models.safe_input import prepare
from phase_j.data import extra_paths
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);a=ap.parse_args()
 r=Path(json.loads(a.config.read_text())["data_root"])
 prepare(extra_paths(r),r/"research_pa_2026_build/metric_build_20261127/game_split_2026.csv",a.output)
