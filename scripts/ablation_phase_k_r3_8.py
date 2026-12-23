"""Fixed-rho ablation isolates LI and state weighting from temporal parameters."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
from scipy.special import expit
import run_phase_k_r3_8 as m
import run_phase_k_r3_7 as t
import run_phase_k_r3_3 as old

def main(o):
 d=joblib.load(o/'prepared_full.joblib');f=[]
 cap=json.loads((m.P6/'feature_parameters.json').read_text())['LI_clip_q99']
 for game,x in d.groupby('game_pk',sort=False):
    s=x.home_sign.to_numpy();step=x.completed.astype(int).to_numpy();w=x.W.to_numpy()*s;r=x.R.to_numpy()*s;L=x.LI.to_numpy();valid=np.isfinite(w)&np.isfinite(r);w=np.where(valid,w,np.nan);r=np.where(valid,r,np.nan)
    alpha=.2+.6*4*x.WE.to_numpy()*(1-x.WE.to_numpy());alphaRE=expit(-x.RE.to_numpy());a=.5*(w+r)
    stateC=np.sqrt(L)*(alpha*w+(1-alpha)*r)
    rho=expit(1+4*x.home_WE_after.shift().to_numpy()*(1-x.home_WE_after.shift().to_numpy())+.25*x.RE_after.shift().to_numpy()+.25*x.LI.shift().to_numpy());rho=np.where(np.isfinite(rho),rho,.7)
    values={'A':(a,.7),'B':(.5*(np.sqrt(L)*w+r),.7),'C':(.5*(w+np.sqrt(L)*r),.7),'D':(np.sqrt(L)*a,.7),'E':(L*a,.7),'F':(np.log1p(L)/np.log(2)*a,.7),'G':(np.sqrt(np.minimum(L,cap))*a,.7),'square':(L**2*a,.7),'state_C':(stateC,.7),'state_rho':(a,rho),'joint':(stateC,rho),'joint_no_WPA':(np.sqrt(L)*(1-alpha)*r,rho),'joint_no_RE24':(np.sqrt(L)*alpha*w,rho),'joint_no_LI':(alpha*w+(1-alpha)*r,rho),'joint_no_WE':(np.sqrt(L)*(alphaRE*w+(1-alphaRE)*r),rho),'joint_no_RE':(stateC,expit(1+4*x.home_WE_after.shift().fillna(.5).to_numpy()*(1-x.home_WE_after.shift().fillna(.5).to_numpy())+.25*x.LI.shift().fillna(1).to_numpy()))}
    z=pd.DataFrame(index=x.index)
    for name,(c,rr) in values.items():z['iso_'+name]=t.recur(c,rr,step)[0]*s
    f.append(z)
 d=pd.concat([d,pd.concat(f).sort_index()],axis=1)
 rows=[]
 for domain,target,k in m.TARGETS[:5]:
    u=d[d.eligible&d[target].notna()&d[['iso_A','iso_B','iso_C','iso_D','iso_E','iso_F','iso_G','iso_state_C','iso_state_rho','iso_joint']].notna().all(axis=1)];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
    ab=m.design(tr,va);names=['A','B','C','D','E','F','G','square','state_C','state_rho','joint','joint_no_WPA','joint_no_RE24','joint_no_LI','joint_no_WE','joint_no_RE']
    pp={name:m.predict(tr,va,['iso_'+name],target,k,ab=ab) for name in names}
    for a,b in [('A',j) for j in names[1:]]+[('joint',j) for j in names if j.startswith('joint_no')]:
       rows.append(dict(domain=domain,baseline=a,model=b,train=len(tr),validation=len(va),**m.boot(va[target],pp[a],pp[b],va.game_pk,k)))
 r=pd.DataFrame(rows);r['q_value']=old.bh(r.p_value);m.save(r,o,'isolated_component_ablation.csv');print('isolated components complete',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
