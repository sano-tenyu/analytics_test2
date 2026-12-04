"""Execute Phase G against the existing local path configuration."""
import argparse, json, sys, os, tempfile
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR', tempfile.mkdtemp(prefix='phase_g_mpl_'))
os.environ.setdefault('XDG_CACHE_HOME', tempfile.mkdtemp(prefix='phase_g_cache_'))
parser = argparse.ArgumentParser()
parser.add_argument('--config', type=Path, required=True)
parser.add_argument('--output', type=Path)
parser.add_argument('--resume', action='store_true')
parser.add_argument('--stage', choices=['all', 'cv'], default='all')
args = parser.parse_args()
root = Path(json.loads(args.config.read_text())['data_root']).expanduser()
output = args.output or root / 'research_pa_2026_build/baseline_model_build_20261204'
if not output.name.startswith('baseline_model_build_'):
    parser.error('Dedicated baseline_model_build_ output directory is required')
if (output / 'g_selection_frozen.json').exists() and not args.resume:
    parser.error('Existing frozen G results are protected; use --resume with unchanged inputs/code, or choose a new dated output folder')
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here if (here / 'baseline_models').exists() else here.parent / 'src'))
from baseline_models.run import run
run(root, output, resume=args.resume, stage=args.stage)
