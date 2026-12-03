"""Run Phase F from project-local JSON configuration."""
from pathlib import Path
import argparse,json,sys
parser=argparse.ArgumentParser();parser.add_argument('--config',type=Path,required=True);parser.add_argument('--output',type=Path);parser.add_argument('--resume',action='store_true')
args=parser.parse_args();settings=json.loads(args.config.read_text());data=Path(settings['data_root']).expanduser()
output=args.output or data/'research_pa_2026_build/eda_hypothesis_build_20261204'
if output.resolve()==data.resolve() or not output.name.startswith('eda_hypothesis_build_'):parser.error('Use a dedicated eda_hypothesis_build_ output folder')
local=Path(__file__).resolve().parent
source=local if (local/'analysis.py').exists() else local.parent/'src/exploration'
sys.path.insert(0,str(source))
from analysis import run
run(data,output,resume=args.resume)
