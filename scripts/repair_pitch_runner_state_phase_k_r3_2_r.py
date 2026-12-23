from pathlib import Path
import sys,json,os
import numpy as np,pandas as pd
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache,save_cache
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');D=R/'05_reconstructed_datasets_v2';SHY=R/'07_shy_reconstruction';M=R/'12_model_reassessment'
KEY=['game_pk','at_bat_number','pitch_number']
def main():
    dest=SHY/'v3';dest.mkdir(exist_ok=True)
    e=pd.read_csv(D/'pitcher_appearance_events.csv.gz',usecols=KEY+['statcast_matched','outs_before','runner_1_before','runner_2_before','runner_3_before'])
    e=e[e.statcast_matched].set_index(KEY)
    changes=[]
    for split in ['train','validation']:
        p,r,n=load_cache(SHY/'v2'/f'{split}_reconstructed.joblib')
        fix=pd.read_csv(SHY/'v2'/f'{split}_pitch_outs_changes.csv')
        ids=pd.MultiIndex.from_frame(fix[KEY]);ridx=pd.MultiIndex.from_frame(r[KEY]);nidx=pd.MultiIndex.from_frame(n[KEY])
        mask=ridx.isin(ids);mask_n=nidx.isin(ids)
        assert mask.sum()==mask_n.sum()==len(fix)
        state=e.reindex(ridx[mask]);state_n=e.reindex(nidx[mask_n])
        for b in [1,2,3]:
            col=f'on_{b}b';before=r.loc[mask,col].to_numpy();new=state[f'runner_{b}_before'].to_numpy()
            changes.append(pd.DataFrame(dict(split=split,game_pk=r.loc[mask,'game_pk'],at_bat_number=r.loc[mask,'at_bat_number'],pitch_number=r.loc[mask,'pitch_number'],column=col,before=before,after=new)))
            r.loc[mask,col]=new
        new_state=state_n[[f'runner_{b}_before' for b in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1).to_numpy()
        changes.append(pd.DataFrame(dict(split=split,game_pk=n.loc[mask_n,'game_pk'],at_bat_number=n.loc[mask_n,'at_bat_number'],pitch_number=n.loc[mask_n,'pitch_number'],column='runner_state',before=n.loc[mask_n,'runner_state'].to_numpy(),after=new_state)))
        n.loc[mask_n,'runner_state']=new_state
        assert np.array_equal(n.loc[mask_n,'outs_before'].to_numpy(),state_n.outs_before.to_numpy())
        save_cache((p,r,n),dest/f'{split}_reconstructed.joblib')
    pd.concat(changes).to_csv(dest/'pitch_runner_state_correction.csv',index=False)
    # Preserve the old version, and reuse non-NOW artifacts only.
    out=M/'v3';out.mkdir(exist_ok=True)
    for name in ['models','predictions','fold_predictions','affected_existing_series']:
        source=M/name;target=out/name;target.mkdir(exist_ok=True)
        for p in source.iterdir():
            if p.is_file() and ('NOW' not in p.name) and (p.name.endswith('.joblib') or p.name.endswith('.sha256') or p.name.endswith('.csv.gz')):
                destpath=target/p.name
                if not destpath.exists():os.link(p,destpath)
    print(pd.concat(changes).to_string(index=False))
if __name__=='__main__':main()
