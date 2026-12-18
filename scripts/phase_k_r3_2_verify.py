"""Independent verification of generated audit tables and immutable source data."""
import hashlib
import json
import gzip
import subprocess
from pathlib import Path
import pandas as pd
from phase_k_r3_2_audit import OLD,OUT,sha,git,save
def main():
    assert git("branch","--show-current")=="development_13"
    checks=[]
    manifest=json.loads((OLD/"dataset_manifest.json").read_text())
    for name,digest in manifest.items():
        checks.append((f"protected {name}",sha(OLD/name)==digest))
    venue=pd.read_csv(OUT/"venue_game_id_mapping.csv")
    checks.append(("venue unique game key",venue.game_pk.is_unique))
    checks.append(("venue count known",venue.venue_id.notna().sum()==1591))
    for path in OUT.glob("venue_patch_*.csv.gz"):
        frame=pd.read_csv(path)
        expected=frame.game_pk.map(venue.set_index("game_pk").venue_id)
        before=frame.venue_id_before
        checks.append((path.name, bool(frame.venue_id_after.fillna(-1).eq(before.combine_first(expected).fillna(-1)).all())))
    bf=pd.read_csv(OUT/"pitcher_bf_definition_patch.csv")
    checks.append(("BF count nonnegative",bool(bf.terminal_nonrunner_play_count.dropna().ge(0).all())))
    checks.append(("BF no imputation unknown",bool(bf.loc[bf.original_terminal_play_count.isna(),"terminal_nonrunner_play_count"].isna().all())))
    p06=pd.read_csv(OUT/"p06_proxy_official_crosswalk.csv")
    checks.append(("P06 count",int(p06[["eligible","ineligible"]].sum().sum())==17579))
    checks.append(("P06 unknown entry separately counted", int(p06.loc[p06.entry_save_related_proxy_status.eq("unknown"),["eligible","ineligible"]].sum().sum())==1))
    save("independent_audit_checks",pd.DataFrame(checks,columns=["check","passed"]))
    audit=json.loads((OUT/"final_audit.json").read_text())
    audit.update({"independent_checks":len(checks),"independent_failed":sum(not b for a,b in checks),"status":"C","reason":"full semantic inventory, exact event repair, indicator re-estimation and P01-P12 eligibility not completed"})
    (OUT/"final_audit.json").write_text(json.dumps(audit,indent=2))
    print(audit)
if __name__=="__main__": main()
