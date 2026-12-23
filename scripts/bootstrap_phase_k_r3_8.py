"""End-to-end representative resampling with early-reference rebuilding and OOF offset."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
from scipy.sparse import csr_matrix
from scipy.special import expit,logit
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import run_phase_k_r3_8 as m

def fit_offset(logits,x,y,pen=.1):
    sd=x.std();mu=x.mean()
    if not np.isfinite(sd) or sd<1e-12:return 0.,mu,1.
    z=(x-mu)/sd;beta=0.
    for _ in range(20):
        p=expit(logits+beta*z);grad=np.dot(z,p-y)+pen*beta;hes=np.dot(z*z,p*(1-p))+pen
        change=grad/max(hes,1e-12);beta-=np.clip(change,-2,2)
        if abs(change)<1e-7:break
    return beta,mu,sd

def main(o):
    c=json.loads((o/'analysis_contract.json').read_text());v=pd.read_csv(o/'allowed_games.csv');ids=set(v.game_pk)
    d=joblib.load(o/'prepared_full.joblib');assert set(d.game_pk)<=ids;d=d.sort_values(['game_pk','first_order']).reset_index(drop=True)
    warm=joblib.load(m.P6/'prepared.joblib');assert set(warm.game_pk)==ids;warm=warm[warm.game_date.le(c['reference_through'])&warm.dataset_split.eq('train')].sort_values(['game_pk','first_order']).copy()
    assert warm.game_pk.nunique()==328
    # Refit 24-state RE only on fully observed regulation half innings of the resampled warmup.
    g=warm.groupby('half_id');warm['end_outs']=g.outs_after.transform('last');warm['remaining']=g.runs.transform('sum')-g.runs.cumsum()+warm.runs
    good=warm.inning.le(9)&warm.end_outs.eq(3)&warm.confirmed&warm.outs_before.lt(3)
    states=sorted(warm.loc[good,'state'].unique());assert len(states)==24
    state_index={k:i for i,k in enumerate(states)}
    wh=warm.game_pk.to_numpy();wg=np.unique(wh);rng=np.random.default_rng(m.SEED)
    # Prebuild sparse mapping for same 20 complete-PA histories. A runner-only bundle receives same age.
    ok=d.eligible&d.fixed_20.notna()&d.W_fixed20.notna()&d.R_fixed20.notna()&d.J_Y_score_1.notna()
    rowids=np.flatnonzero(ok);u=d.loc[rowids].copy().reset_index(drop=True)
    rr=[];cc=[];ages=[];gid=d.game_pk.to_numpy();step=d.completed.astype(int).to_numpy();known=d.C.notna().to_numpy()
    for r,j in enumerate(rowids):
        i=j-1;k=0
        while i>=0 and gid[i]==gid[j] and known[i] and k<20:
            rr.append(r);cc.append(i);ages.append(k);k+=step[i];i-=1
        assert k==20
    rr=np.asarray(rr);cc=np.asarray(cc);ages=np.asarray(ages)
    kernels={}
    for k in [5,20]:
        mask=ages<k
        for rho in [.5,.7,.9,1]:
            kernels[k,rho]=csr_matrix((rho**ages[mask],(rr[mask],cc[mask])),shape=(len(u),len(d)))
    warmW=warm.WPA.to_numpy();rawW=d.WPA.to_numpy()*d.home_sign.to_numpy();sign=u.home_sign.to_numpy()
    def reference(w):
        z=warm.loc[good,['state','remaining']].copy();z['w']=w[good.to_numpy()];z['num']=z.remaining*z.w
        tab=z.groupby('state').agg(w=('w','sum'),num=('num','sum'));re=tab.num/tab.w.replace(0,np.nan)
        if not re.notna().all() or len(re)!=24:return None
        warmRE=(warm.runs+warm.after_state.map(re).mask(warm.outs_after.eq(3),0)-warm.state.map(re)).where(warm.confirmed&warm.inning.le(9))
        def weighted_sd(a):
            a=np.asarray(a,float);mask=np.isfinite(a)&(w>0);ww=w[mask];x=a[mask];mean=np.average(x,weights=ww);return np.sqrt(np.average((x-mean)**2,weights=ww))
        sw=weighted_sd(warmW);sr=weighted_sd(warmRE)
        z=warm[warm.completed&warm.WPA.notna()][['li_parent','li_fine','WPA']].copy();z['w']=w[(warm.completed&warm.WPA.notna()).to_numpy()];z['sum']=z.WPA.abs()*z.w;mean=z['sum'].sum()/z.w.sum()
        par=z.groupby('li_parent')[['sum','w']].sum();par=par['sum']/par.w.replace(0,np.nan);fine=z.groupby('li_fine')[['sum','w']].sum()
        n=u.li_fine.map(fine.w).fillna(0);num=u.li_fine.map(fine['sum']).fillna(0);li=(num+30*u.li_parent.map(par).fillna(mean))/(n+30)/mean
        re_u=u.state.map(re).where(u.confirmed&u.inning.le(9))
        re24=(d.runs+d.after_state.map(re).mask(d.outs_after.eq(3),0)-d.state.map(re)).where(d.confirmed&d.inning.le(9)).to_numpy()*d.home_sign.to_numpy()
        # Only referenced indices are known in common cohort, zero outside sparse mapped support is safe.
        assert np.isfinite(re24[cc]).all() and np.isfinite(rawW[cc]).all()
        return re,sw,sr,re_u,li,re24
    dates=sorted(u.loc[u.dataset_split.eq('train'),'game_date'].unique());cuts=np.array_split(dates,5)
    blocks=[u.index[u.dataset_split.eq('train')&u.game_date.isin(np.concatenate(cuts[:3]))].to_numpy(),u.index[u.dataset_split.eq('train')&u.game_date.isin(cuts[3])].to_numpy(),u.index[u.dataset_split.eq('train')&u.game_date.isin(cuts[4])].to_numpy()]
    valid=u.index[u.dataset_split.eq('validation')].to_numpy();out=[]
    def sample(block):
        z=u.loc[block];gr={k:x.index.to_numpy() for k,x in z.groupby('game_pk')};games=list(gr);return np.concatenate([gr[k] for k in rng.choice(games,len(games),replace=True)])
    for rep in range(100):
        drawn=rng.choice(wg,len(wg),replace=True);weight=pd.Series(drawn).value_counts();w=pd.Series(wh).map(weight).fillna(0).to_numpy()
        ref=reference(w)
        if ref is None:
            out.append(dict(rep=rep,status='missing resampled reference state'));continue
        re,sw,sr,reu,li,re24=ref
        u['RE']=reu.to_numpy();u['LI']=li.to_numpy()
        # Zero outside sparse support cannot change any represented row. No missing observation is filled into any history.
        W0=np.nan_to_num(rawW,nan=0)/sw;R0=np.nan_to_num(re24,nan=0)/sr
        features={(k,r):((M@W0)*sign,(M@R0)*sign) for (k,r),M in kernels.items()}
        ia,ib,ic=[sample(x) for x in blocks];ifull=np.concatenate([ia,ib,ic])
        early=u.loc[ia];mid=u.loc[ib];late=u.loc[ic];test=u.loc[valid];full=u.loc[ifull]
        # OOF baseline from early fit; mid chooses regularization, mid residual trains offset; late chooses temporal parameters.
        z=pd.concat([mid,late],ignore_index=True);A,B=m.design(early,z)
        baselines=[]
        for strong in [False,True]:
            pred=m.fit_arrays(A,B,early.J_Y_score_1,'binary','linear',strong);baselines.append((m.loss(mid.J_Y_score_1,pred[:len(mid)],'binary'),strong,pred))
        _,strong,pred=min(baselines,key=lambda x:x[0]);pm=pred[:len(mid)];pl=pred[len(mid):];lm=logit(np.clip(pm,1e-6,1-1e-6));ll=logit(np.clip(pl,1e-6,1-1e-6));yy=mid.J_Y_score_1.to_numpy()
        best=None
        for (k,rho),(W,R) in features.items():
            for alpha in [0,.5,1]:
                x=alpha*W+(1-alpha)*R;beta,mu,sd=fit_offset(lm,x[ib],yy);p1=expit(ll+beta*(x[ic]-mu)/sd);loss=m.loss(late.J_Y_score_1,p1,'binary')
                if best is None or loss<best[0]:best=(loss,k,rho,alpha,beta,mu,sd,x)
        ls,k,rho,alpha,beta,mu,sd,x=best
        A,B=m.design(full,test);base=m.fit_arrays(A,B,full.J_Y_score_1,'binary','linear',strong);p=expit(logit(np.clip(base,1e-6,1-1e-6))+beta*(x[valid]-mu)/sd)
        threshold=np.quantile(np.abs(x[ifull]),.9);bl=m.loss(test.J_Y_score_1,base,'binary');hl=m.loss(test.J_Y_score_1,p,'binary')
        out.append(dict(rep=rep,status='complete',alpha=alpha,rho=rho,k=k,scaleW=sw,scaleR=sr,threshold_q90=threshold,regularization='strong' if strong else 'base',train=len(full),validation=len(test),s_loss=bl,h_loss=hl,difference=hl-bl,relative_improvement=(bl-hl)/bl,mean_abs_M=np.abs(p-base).mean(),inner_loss=ls,offset_coefficient=beta))
        if (rep+1)%5==0:m.save(out,o,'full_pipeline_bootstrap.csv');print('full pipeline bootstrap',rep+1,flush=True)
    m.save(out,o,'full_pipeline_bootstrap.csv')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);main(p.parse_args().output)
