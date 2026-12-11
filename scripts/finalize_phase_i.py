"""Finalize Phase I only after independent verification and recorded tests pass."""
import argparse,json,sys,subprocess,shutil,platform,re
from pathlib import Path
import pandas as pd,numpy as np,sklearn,scipy,joblib,threadpoolctl
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from model_comparison.io import read_csv,write_csv
from model_comparison.run import existing_comparisons
from model_comparison.reporting import write_reports
from model_comparison.hypotheses import correspondence
from baseline_models.data import digest


def finalize(root,out):
    repo=Path(__file__).resolve().parents[1]
    if not out.name.startswith("phase_i_existing_model_comparison_"):raise ValueError("Dedicated Phase I output required")
    plan=json.loads((out/"i_plan_frozen.json").read_text());h2=Path(plan["H2"])
    info=json.loads((out/"i_execution_record.json").read_text())
    checks=[]
    def check(name,passed):checks.append(dict(check=name,passed=bool(passed)))
    log=(out/"i_tests.log").read_text();match=re.search(r"Ran (\d+) tests",log)
    if not match or not log.rstrip().endswith("OK"):raise ValueError("Successful test log required")
    count=int(match.group(1))
    initial=read_csv(out/"i_validation_checks.csv");independent=read_csv(out/"i_independent_checks.csv")
    check("pipeline_checks_pass",initial.passed.all());check("independent_checks_pass",independent.passed.all())
    check("all_84_tests_pass",count==84)
    protected=json.loads((out/"i_preserved_artifacts.json").read_text())
    bad=[p for p,v in protected.items() if not Path(p).is_file() or digest(p)!=v]
    check("old_artifacts_still_unchanged",not bad)
    (out/"i_preservation_verification.json").write_text(json.dumps(dict(files=len(protected),changed=bad,passed=not bad),indent=2))
    git=lambda *a:subprocess.check_output(["git",*a],cwd=repo,text=True).strip()
    check("all_branch_refs_unchanged",all(git("rev-parse",b)==v for b,v in plan["initial_heads"].items()))
    check("development_6_only",git("branch","--show-current")=="development_6")
    check("no_staging",not git("diff","--cached","--name-only"))
    readme=(repo/"README.md").read_text();marker="\n\n## " + "\u4f5c\u696dI\uff1a\u65e2\u5b58\u30e2\u30c7\u30eb\u306e\u6b63\u5f0f\u6bd4\u8f03"
    oldreadme=subprocess.check_output(["git","show","HEAD:README.md"],cwd=repo,text=True)
    check("old_README_preserved",readme.split(marker)[0]==oldreadme)
    check("H2_code_preserved",all(digest(repo/p)==v for p,v in plan["H2_code_fingerprints"].items()))
    check("exactly_four_new_models",len(list((out/"models").glob("*.joblib")))==4)
    audit=pd.DataFrame(checks);write_csv(audit,out,"i_final_checks")
    if not audit.passed.all():raise ValueError(audit[~audit.passed].to_string(index=False))
    (out/"i_test_summary.json").write_text(json.dumps(dict(total=count,passed=count,failed=0,skipped=0,existing=62,added=count-62,pipeline_checks=len(initial),independent_checks=len(independent),final_checks=len(audit)),indent=2))
    info.update(final_verified=True,unit_tests=count,independent_checks=len(independent),final_checks=len(audit),
        software={m.__name__:m.__version__ for m in [pd,np,sklearn,scipy,joblib,threadpoolctl]},
        H2_software=json.loads((h2/"h_run_spec.json").read_text())["software"],
        csv_precision="17 significant digits, round_trip parser",precision_repair_refits=0)
    (out/"i_execution_record.json").write_text(json.dumps(info,indent=2))
    # Recreate copied H2 catalogs using the corrected writer; no fitting or selection.
    existing_comparisons(h2,out)
    fdir=h2.parent/"eda_hypothesis_build_20261204"
    write_csv(correspondence(fdir,h2),out,"i_36_hypotheses_correspondence")
    if not (out/"i_fit_code_fingerprints.json").exists():shutil.copyfile(out/"i_code_fingerprints.json",out/"i_fit_code_fingerprints.json")
    write_reports(repo,out,h2,plan,info,read_csv(out/"i_main_comparison.csv"),read_csv(out/"i_state_sensitivity.csv"),read_csv(out/"i_M_distribution.csv"),read_csv(out/"i_M_indicator_correlations.csv"))
    link=repo/"output"/out.name
    if not link.exists() and not link.is_symlink():link.symlink_to(out,target_is_directory=True)
    code=[*(repo/"src/model_comparison").glob("*.py"),*(repo/"scripts").glob("*phase_i*.py"),repo/"tests/test_phase_i.py"]
    fingerprints={str(p.relative_to(repo)):digest(p) for p in code}
    (out/"i_code_fingerprints.json").write_text(json.dumps(fingerprints,indent=2))
    snapshot=out/"code_snapshot";snapshot.mkdir(exist_ok=True)
    for p in code:
        target=snapshot/p.relative_to(repo);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
    files=subprocess.check_output(["git","status","--porcelain","--untracked-files=all"],cwd=repo,text=True).splitlines()
    write_csv(pd.DataFrame(dict(path=[line[3:] for line in files])),out,"i_changed_files")
    pd.DataFrame([dict(path=str(p),bytes=p.stat().st_size) for p in out.rglob("*") if p.is_file()]).to_csv(out/"i_artifact_inventory.csv",index=False)
    print("Phase I finalized",count,"tests",len(independent),"independent checks",len(audit),"final checks")


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);a=ap.parse_args()
    finalize(Path(json.loads(a.config.read_text())["data_root"]),a.output)
