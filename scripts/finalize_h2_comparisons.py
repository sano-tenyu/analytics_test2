"""Resume H2 report/comparison finalization without refitting completed models."""
import argparse,json,os,sys
from pathlib import Path
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from history_models.data import HistorySource,prepare_fold
from history_models.run import population
from history_models.repair import finish

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);ap.add_argument("--safe-inputs",required=True,type=Path);a=ap.parse_args()
    os.environ["MLB_SAFE_INPUTS_ROOT"]=str(a.safe_inputs)
    out=a.output
    if not out.name.startswith("history_model_repair_") or not (out/"h2_h4_sensitivity.csv").is_file():raise ValueError("Completed model/sensitivity outputs required")
    s=HistorySource(Path(json.loads(a.config.read_text())["data_root"]));s.validation_open=True
    s.repair_from=Path(json.loads((out/"h2_plan_frozen.json").read_text())["previous"])
    s.repair_actions=pd.read_csv(out/"h2_experiment_impact.csv").to_dict("records")
    s.audits=pd.read_csv(out/"h_validation_checks.csv").to_dict("records")
    train,val=s.inputs("train"),s.inputs("validation");population(s,train,"train");population(s,val,"validation")
    tx,vx,_,_=prepare_fold(train,val)
    finish(s,out,tx,vx,json.loads((out/"h_selection_frozen.json").read_text())["selected"])
    checks=pd.read_csv(out/"h2_validation_checks.csv").drop_duplicates("check",keep="last")
    checks.to_csv(out/"h2_validation_checks.csv",index=False)
    print("H2 finalization",len(checks),"checks, failed",int((~checks.passed).sum()))
