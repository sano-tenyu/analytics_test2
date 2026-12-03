"""Run E2 stages with portable JSON configuration."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

STAGES = {'fetch': 'fetch_official.py', 'players': 'fetch_players.py',
          'build': 'build_supplement.py', 'rebuild': 'rebuild_history_outcome.py',
          'validate': 'validate_supplement.py', 'finalize': 'finalize_supplement.py'}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', type=Path, required=True)
parser.add_argument('--stage', choices=['all', *STAGES], default='all')
args = parser.parse_args()
settings = json.loads(args.config.read_text())
data = Path(settings['data_root']).expanduser().resolve()
output = Path(settings.get('output', str(data / 'research_pa_2026_build' / 'supplement_build_20261127'))).expanduser().resolve()
protected = ['quality_checked_20261127', 'sequence_build_20261127', 'state_build_20261127',
             'history_build_20261127', 'future_outcome_build_20261127', 'metric_build_20261127']
if output.name in protected or output in [data, data / 'research_pa_2026_build']:
    parser.error('Choose a dedicated supplementation output directory')
scripts = Path(__file__).resolve().parent / 'supplementation'
for stage in STAGES if args.stage == 'all' else [args.stage]:
    subprocess.run([sys.executable, str(scripts / STAGES[stage]), '--data-root', str(data),
                    '--output', str(output)], check=True)
