"""Run Phase I on existing repaired H2 results, with four predeclared auxiliaries."""
import argparse,json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config",type=Path,required=True);ap.add_argument("--h2",type=Path,required=True)
    ap.add_argument("--safe-inputs",type=Path,required=True);ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(a.safe_inputs.resolve())
    os.environ["MPLCONFIGDIR"]=str(a.output.resolve()/"matplotlib_cache")
    from model_comparison.run import run
    run(Path(json.loads(a.config.read_text())["data_root"]),a.h2,a.safe_inputs,a.output)

if __name__=="__main__":main()
