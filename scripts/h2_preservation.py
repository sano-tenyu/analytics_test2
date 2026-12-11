"""Snapshot/verify existing F/G/H artifacts without changing them."""
import argparse,json,hashlib
from pathlib import Path

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--config",required=True,type=Path);ap.add_argument("--output",required=True,type=Path);ap.add_argument("--verify",action="store_true");a=ap.parse_args()
    b=Path(json.loads(a.config.read_text())["data_root"])/"research_pa_2026_build"
    target=a.output/"h2_preserved_artifacts.json"
    if a.verify:
        records=json.loads(target.read_text());bad=[p for p,h in records.items() if not Path(p).is_file() or digest(Path(p))!=h]
        (a.output/"h2_preservation_verification.json").write_text(json.dumps(dict(files=len(records),changed=bad,passed=not bad),indent=2))
        print("Preserved artifacts",len(records),"changed",len(bad))
        if bad:raise ValueError(bad)
    else:
        if target.exists():raise ValueError("Existing snapshot protected")
        paths=[p for n in ["eda_hypothesis_build_20261204","baseline_model_build_20261204","history_model_build_20261204"] for p in (b/n).rglob("*") if p.is_file()]
        records={str(p):digest(p) for p in paths}
        target.write_text(json.dumps(records,indent=2));print("Snapshot",len(records),"existing artifacts")
