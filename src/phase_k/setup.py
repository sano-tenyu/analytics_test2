"""Create a collision-free K destination; read-only Git and protected snapshots."""
import json,subprocess,shutil
from pathlib import Path
from baseline_models.data import digest


def initialize(repo,base,out):
    if out.exists():raise ValueError('Use a new K output directory; existing results are not overwritten')
    if not out.name.startswith('phase_k_m_indicator_validation_') or out.parent.resolve()!=base.resolve():raise ValueError('K output must be a new independent directory under research data root')
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=repo,text=True).strip()
    if branch!='development_8':raise ValueError('development_8 required')
    heads={b:subprocess.check_output(['git','rev-parse',b],cwd=repo,text=True).strip() for b in ['HEAD','main','development_7','development_8']}
    ancestry=subprocess.check_output(['git','log','--format=%H','HEAD'],cwd=repo,text=True).splitlines()
    if heads['development_7'] not in ancestry:raise ValueError('J commit not safely inherited')
    out.mkdir();shutil.copyfile(repo/'docs/phase_k_analysis_plan.md',out/'analysis_plan.md')
    initial=dict(heads=heads,branch=branch,J=str(base/'phase_j_temporal_intervention_behavior_20261216'),I=str(base/'phase_i_existing_model_comparison_20261211'),plan_sha256=digest(out/'analysis_plan.md'))
    (out/'initial_environment.json').write_text(json.dumps(initial,indent=2))
    protected=json.loads((base/'phase_i_existing_model_comparison_20261211/i_preserved_artifacts.json').read_text())
    for name in ['phase_i_existing_model_comparison_20261211','phase_j_temporal_intervention_behavior_20261216']:
        for f in (base/name).rglob('*'):
            if f.is_file():protected[str(f)]=digest(f)
    tracked=subprocess.check_output(['git','ls-files'],cwd=repo,text=True).splitlines()
    prior={f:digest(repo/f) for f in tracked if (repo/f).is_file() and not f.startswith(('src/phase_k/','docs/phase_k_','docs/progress/K_','scripts/run_phase_k','tests/test_phase_k'))}
    (out/'protected_files.json').write_text(json.dumps(protected,indent=2));(out/'prior_code_hashes.json').write_text(json.dumps(prior,indent=2))
