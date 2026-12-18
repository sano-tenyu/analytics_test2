"""Versioned, narrowly scoped patches established by independent official PBP."""
import json
import pandas as pd
from phase_k_r3_2_audit import OUT, read, save

def main():
    evidence=pd.read_csv(OUT/"official_discrepancy_evidence.csv")
    source=read("pitcher_appearance_events")
    comp=read("official_record_mismatches")
    patches=[]
    for game,order,pa,official_index in [(823854,72,16,3),(823263,377,73,10)]:
        row=source.loc[source.game_pk.eq(game)&source.event_order.eq(order)].iloc[0]
        prior=source.loc[source.game_pk.eq(game)&source.event_order.eq(order-1)].iloc[0]
        records=[json.loads(x) for x in evidence.loc[evidence.game_pk.eq(game)&evidence.pa.eq(pa),"details"]]
        pb=next(x for x in records if x["index"]==official_index)
        prior_pb=next(x for x in records if x["index"]==official_index-1)
        before=prior_pb["count"]["outs"]
        assert prior.outs_after==before and row.outs_before==before-1
        assert row.at_bat_number==pa
        if pb["runners"]:
            assert pb["runners"][0]["movement"]["outNumber"]==row.outs_after
        else:
            assert pb["count"]["outs"]==row.outs_after
        appearance=comp.loc[comp.appearance_id.eq(row.appearance_id)&comp.metric.eq("outs")].iloc[0]
        assert appearance.difference==1
        patches.append(dict(game_pk=game,event_id=row.event_id,appearance_id=row.appearance_id,outs_before_original=row.outs_before,outs_before_corrected=before,outs_after=row.outs_after,original_appearance_outs=appearance.reconstructed_value,corrected_appearance_outs=appearance.reconstructed_value-1,official_outs=appearance.official_value,source="official preceding PBP count and runner outNumber"))
    save("outs_verified_event_patch",pd.DataFrame(patches))
    z=evidence.loc[evidence.kind.eq("zero_pitch_boxscore")].iloc[0]
    box=json.loads(z.description)
    assert box["gamesPitched"]==0 and box["gamesPlayed"]==0 and box["battersFaced"]==0 and box["numberOfPitches"]==0
    save("appearance_eligibility_patch",pd.DataFrame([{"appearance_id":"823317/115/607536","gamesPitched":0,"gamesPlayed":0,"entry_status":"no_appearance_official_boxscore","eligible_for_appearance_analysis":False,"reason":"official gamesPitched and gamesPlayed zero; no observed entry"}]))
    print("2 verified out corrections; 1 official nonappearance exclusion")
if __name__=="__main__":main()
