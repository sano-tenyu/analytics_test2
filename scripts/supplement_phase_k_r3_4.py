"""Matched states, fixed horizons, bounded DTW and synthetic detection."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
import joblib
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.decomposition import PCA
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
import run_phase_k_r3_4 as v
import run_phase_k_r3_8 as m
import run_phase_k_r3_3 as old
from persistence_phase_k_r3_8 import assoc

def dtw(a,b,radius=1):
    cost=np.full((len(a)+1,len(b)+1),np.inf);cnt=np.zeros_like(cost);cost[0,0]=0
    for i in range(1,len(a)+1):
        for j in range(max(1,i-radius),min(len(b),i+radius)+1):
            c=[cost[i-1,j],cost[i,j-1],cost[i-1,j-1]];k=int(np.argmin(c))
            cost[i,j]=c[k]+np.linalg.norm(a[i-1]-b[j-1]);cnt[i,j]=[cnt[i-1,j],cnt[i,j-1],cnt[i-1,j-1]][k]+1
    return cost[-1,-1]/cnt[-1,-1] if cnt[-1,-1] else np.nan

def population(o):
    d=joblib.load(o/'prepared_vectors.joblib');ids=set(pd.read_csv(o/'allowed_games.csv').game_pk);assert set(d.game_pk)<=ids
    d['stratum']=d.inning.clip(upper=10).astype(str)+'|'+d.half.astype(str)+'|'+d.margin.clip(-3,3).astype(str)+'|'+d.outs.astype(str)+'|'+d.base.astype(str)
    return d

def horizons(d,o):
    rows=[];ar=[];mrows=[];tr0=d[d.dataset_split.eq('train')];va0=d[d.dataset_split.eq('validation')]
    ss=v.specs(d)
    for domain in ['score','reach','strikeout']:
        for h in range(1,11):
            y=f'J_Y_{domain}_{h}';tr=tr0[tr0[y].notna()];va=va0[va0[y].notna()];ab=m.design(tr,va)
            pp={x:m.predict(tr,va,ss[x],y,'binary',ab=ab) for x in ['BM00','BM01','BM02','BM05','BM09','BM10','BM13','BM14']}
            for a,b in [('BM00','BM05'),('BM00','BM09'),('BM00','BM10'),('BM01','BM13'),('BM02','BM14')]:
                rows.append(dict(domain=domain,h=h,baseline=a,model=b,test_family='h1_5' if h<=5 else 'h6_10',train=len(tr),validation=len(va),observed_fraction=len(va)/len(va0),**m.boot(va[y],pp[a],pp[b],va.game_pk,'binary')))
            # Outcome-model and history-model expectations fitted on training only.
            for f in ['W_rho0.7','R_rho0.7','norm05']:
                z=m.predict(tr,va,[],f,'continuous',ab=ab);a=assoc(va[y],pp['BM00'],va[f],z,va.game_pk,tr[f].std())
                ar.append(dict(domain=domain,h=h,feature=f,n=len(va),adjustment='S',**a))
            a=va[v.KEY].copy();a['domain']=domain;a['h']=h;a['Y']=va[y];a['M_V']=pp['BM05']-pp['BM00'];a['M_V_given_H']=pp['BM13']-pp['BM01'];a['M_V_given_F']=pp['BM14']-pp['BM02'];mrows.append(a)
        print('horizons',domain,flush=True)
    for domain in ['score','reach','strikeout']:
        cols=[f'J_Y_{domain}_{h}' for h in range(1,11)];u=d[d[cols].notna().all(axis=1)];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')];ab=m.design(tr,va)
        for h in [1,3,5,10]:
            y=f'J_Y_{domain}_{h}';a=m.predict(tr,va,[],y,'binary',ab=ab);b=m.predict(tr,va,ss['BM05'],y,'binary',ab=ab)
            rows.append(dict(domain=domain,h=h,baseline='BM00',model='BM05',test_family='common_h10',train=len(tr),validation=len(va),observed_fraction=len(va)/len(va0),**m.boot(va[y],a,b,va.game_pk,'binary')))
    r=pd.DataFrame(rows);r['q_value']=r.groupby('test_family').p_value.transform(old.bh);r['decision']=np.where(r.q_value.lt(.05)&r.ci_high.lt(0),'improved',np.where(r.q_value.lt(.05)&r.ci_low.gt(0),'worse','unconfirmed'))
    v.save(r,o,'persistence.csv');a=pd.DataFrame(ar);a['q_value']=a.groupby('domain').p_value.transform(old.bh);v.save(a,o,'adjusted_association.csv');pd.concat(mrows).to_csv(o/'fixed_origin_M.csv.gz',index=False)

def geometry(d,o):
    y='J_Y_score_1';d=d[d[y].notna()].copy();tr=d[d.dataset_split.eq('train')].copy();va=d[d.dataset_split.eq('validation')].copy()
    # Matched-stratum contrasts using equal strata in both partitions, never exchange real histories.
    tests={'BQ01_direction':('N06',0),'BQ03_W':('W_rho0.7',0),'BQ03_R':('R_rho0.7',0),'BQ04_norm':('norm05',tr.norm05.quantile(.75)),'BQ05_positive':('W_plusdec',tr.W_plusdec.median()),'BQ05_negative':('W_minusdec',tr.W_minusdec.median()),'BQ06_disagree':('quadrant','disagree'),'BQ07_cluster':('cluster',0),'BQ08_defense':('DW_all',0),'BQ10_turn':('turn_reverse',0),'BQ10_path':('path_length',tr.path_length.quantile(.75))}
    rows=[];balance=[]
    for label,(f,cut) in tests.items():
        z=d[d[f].notna()].copy();z['Y']=z[y]
        z['group']=(z.quadrant.isin(['W+R-','W-R+']) if cut=='disagree' else z[f].eq(cut) if f=='cluster' else z[f].gt(cut)).astype(int)
        both=[]
        for split,x in z.groupby('dataset_split'):
            q=x.groupby(['stratum','group']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0);both.append(set(q[q.min(axis=1)>=5].index))
        keep=set.intersection(*both);x=z[z.dataset_split.eq('validation')];q=x[x.stratum.isin(keep)]
        result=old.adjustment(q,'group','Y') if len(q)>=20 else None
        rows.append(dict(id=label,feature=f,threshold=cut,all_validation=len(x),support_n=len(q),strata=len(keep),**(result or {})))
        for f0 in ['WE','RE','LI','pitcher_pitch_count_before','pitcher_prior_K','batter_prior_reach']:
            for name,w in [('before',x),('support',q)]:
                avg=w.groupby('group')[f0].mean();sd=w[f0].std();balance.append(dict(id=label,feature=f0,scope=name,n=len(w),standardized_difference=(avg.get(1,np.nan)-avg.get(0,np.nan))/sd if sd else np.nan))
    a=pd.DataFrame(rows);a['q_value']=old.bh(a.p_value);v.save(a,o,'matched_state_contrasts.csv');v.save(balance,o,'matched_state_balance.csv')
    # Actual paired trajectories, order retained. DTW compares exactly the same candidate pool.
    train_dates=sorted(tr.game_date.unique());cut=train_dates[int(len(train_dates)*.7)];fit=tr[tr.game_date.lt(cut)];cand=tr[tr.game_date.ge(cut)].copy()
    joint=pd.concat([cand,va]);pr=m.predict(fit,joint,[],y,'binary');cand['res']=cand[y].to_numpy()-pr[:len(cand)];va['res']=va[y].to_numpy()-pr[len(cand):]
    rng=np.random.default_rng(m.SEED);rows=[]
    def paths(x):
        cols=[f'{k}L{i}' for i in range(5,0,-1) for k in ['W','R']];return np.cumsum(x[cols].to_numpy().reshape(-1,5,2),axis=1)
    vv=va.sample(n=min(300,len(va)),random_state=m.SEED)
    for st,x in vv.groupby('stratum'):
        c=cand[cand.stratum.eq(st)]
        if len(c)<5:continue
        c=c.sample(n=min(25,len(c)),random_state=m.SEED);p=paths(c)
        for item,w in zip(x.itertuples(),paths(x)):
            Eu=np.linalg.norm(p-w,axis=(1,2));D=np.array([dtw(w,b) for b in p]);sort=np.argsort(Eu)
            for name,i in [('DTW',int(np.argmin(D))),('Euclidean',int(sort[0])),('far_Euclidean',int(sort[-1]))]:
                z=c.iloc[i];rows.append(dict(game_pk=item.game_pk,at_bat_number=item.at_bat_number,neighbor_game=z.game_pk,neighbor_pa=z.at_bat_number,method=name,distance=D[i] if name=='DTW' else Eu[i],origin_residual=item.res,neighbor_residual=z.res,abs_residual_difference=abs(item.res-z.res),stratum=st))
    nn=pd.DataFrame(rows);v.save(nn,o,'DTW_neighbors.csv');v.save(nn.groupby('method').agg(n=('game_pk','size'),mean_abs_residual_difference=('abs_residual_difference','mean')).reset_index(),o,'DTW_summary.csv')
    # Measure rounded collisions and partial redundancy using actual distinct sequences in same S stratum.
    lag=v.specs(d)['BM09'];z=va.copy();z['seq']=pd.util.hash_pandas_object(z[lag].round(6),index=False)
    rows=[]
    for scope,cols in [('scalar',['N06']),('fixed_sum',['N05']),('WR',['W_rho0.7','R_rho0.7']),('positive_negative',v.specs(d)['BM06']),('trajectory',v.specs(d)['BM10']),('ordered',lag),('PCA4',['PC1','PC2','PC3','PC4'])]:
        q=z.copy();q['hash']=pd.util.hash_pandas_object(q[cols].round(3),index=False);g=q.groupby(['stratum','hash']).seq.agg(['size','nunique']);k=g[g['nunique'].gt(1)]
        rows.append(dict(representation=scope,n=len(q),collision_rows=int(k['size'].sum()),fraction=k['size'].sum()/len(q),groups=len(k)))
    v.save(rows,o,'information_loss.csv')
    # Dynamics observed before current outcome, with no backdating or intervention identification.
    d['magnitude_bin']=pd.cut(d.norm05,[-np.inf,tr.norm05.quantile(.5),tr.norm05.quantile(.9),np.inf])
    x=d[d.dataset_split.eq('validation')]
    v.save(x.groupby(['magnitude_bin','quadrant'],observed=True).agg(n=(y,'size'),score=(y,'mean'),path=('path_length','mean'),reverse=('turn_reverse','mean')).reset_index(),o,'condition_dynamics.csv')
    v.save(x.groupby(['half_change','pitcher_change']).agg(n=(y,'size'),mean_score=(y,'mean'),path=('path_length','mean'),turn=('turn_reverse','mean')).reset_index(),o,'boundary_dynamics.csv')
    print('geometry contrasts complete',flush=True)

def synthetic(o):
    rng=np.random.default_rng(m.SEED);rows=[]
    for i in range(1,17):
        for strength in [.35,.8]:
            for rep in range(20):
                n=1200;s=rng.normal(size=n);ability=rng.normal(size=n);fatigue=rng.normal(size=n);w=rng.normal(size=(n,5))+.35*ability[:,None];r=rng.normal(size=(n,5))+.35*fatigue[:,None];c=(w+r)/2
                # Each mechanism has a declared observable probe, with scalar compression as comparison.
                effects=[np.zeros(n),c[:,-1],c.sum(1),c[:,-1]-c[:,0],w.sum(1)-r.sum(1),w.sum(1)-r.sum(1),np.maximum(w,0).sum(1)-.4*np.maximum(-w,0).sum(1),w[:,:2].sum(1),c.sum(1)*(s>0),c[:,-1]**2,(c@(.7**np.arange(4,-1,-1))),c[:,-1]-c[:,-2],np.zeros(n),np.zeros(n),np.zeros(n),np.zeros(n)]
                effect=effects[i-1];s0=np.c_[s,ability,fatigue];base=s+.9*ability*(i==13)+.9*fatigue*(i==14)
                if i==16:w+=rng.choice([-2.,2.],size=n)[:,None]
                y=rng.binomial(1,expit(base+strength*effect))
                features={'S':s0,'scalar':np.c_[s0,c.sum(1)],'vector':np.c_[s0,w,r],'probe':np.c_[s0,effect]}
                if i==15:features['vector']=np.c_[features['vector'],rng.normal(size=(n,40))]
                with threadpool_limits(limits=1):
                    pp={}
                    for lab,x in features.items():
                        est=LogisticRegression(max_iter=150).fit(x[:800],y[:800]);pp[lab]=est.predict_proba(x[800:])[:,1]
                for lab in ['scalar','vector','probe']:
                    b=m.boot(y[800:],pp['S'],pp[lab],np.arange(400)//5,'binary',rep=300)
                    rows.append(dict(case=f'BS{i:02}',strength=strength,rep=rep,model=lab,detected=b['ci_high']<0,**b))
    r=pd.DataFrame(rows);v.save(r,o,'synthetic_repetitions.csv');v.save(r.groupby(['case','strength','model']).agg(reps=('rep','size'),detection=('detected','mean'),loss_delta=('difference','mean')).reset_index(),o,'synthetic_summary.csv')

def stability(d,o):
    # Fixed reference and five-PA clock. Refit preprocessing, PCA, clustering and score models in 100 game resamples.
    rng=np.random.default_rng(m.SEED);d=d[d.J_Y_score_1.notna()].copy();tr=d[d.dataset_split.eq('train')];va=d[d.dataset_split.eq('validation')]
    # Deterministic representative reduced sample, unchanged validation subset for each repetition.
    tr=tr[tr.game_pk.mod(4).eq(0)];va=va[va.game_pk.mod(3).eq(0)]
    groups={g:x.index.to_numpy() for g,x in tr.groupby('game_pk')}; games=list(groups);lag=v.specs(d)['BM09'];sc0=StandardScaler().fit(tr[lag]);pca0=PCA(n_components=4).fit(sc0.transform(tr[lag]));proj=pca0.transform(sc0.transform(tr[lag]));km0=MiniBatchKMeans(n_clusters=4,n_init=3,random_state=m.SEED).fit(proj);label=km0.predict(pca0.transform(sc0.transform(va[lag])))
    rows=[]
    with threadpool_limits(limits=2):
        for i in range(100):
            idx=np.concatenate([groups[g] for g in rng.choice(games,len(games),replace=True)]);x=tr.loc[idx].copy();z=va.copy();sc=StandardScaler().fit(x[lag]);a=sc.transform(x[lag]);b=sc.transform(z[lag]);pca=PCA(n_components=4).fit(a);at=pca.transform(a);bt=pca.transform(b);km=MiniBatchKMeans(n_clusters=4,n_init=2,random_state=m.SEED+i).fit(at)
            for j in range(4):x[f'boot_pc{j}']=at[:,j];z[f'boot_pc{j}']=bt[:,j]
            ab=m.design(x,z);a0=m.predict(x,z,[],'J_Y_score_1','binary',ab=ab);a1=m.predict(x,z,[f'boot_pc{j}' for j in range(4)],'J_Y_score_1','binary',ab=ab)
            delta=m.loss(z.J_Y_score_1,a1,'binary')-m.loss(z.J_Y_score_1,a0,'binary')
            rows.append(dict(rep=i,train=len(x),validation=len(z),delta=delta,ARI=adjusted_rand_score(label,km.predict(bt)),pc1_variance=pca.explained_variance_ratio_[0],mean_abs_M=np.abs(a1-a0).mean()))
            if (i+1)%10==0:v.save(rows,o,'training_bootstrap.csv')
    v.save(rows,o,'training_bootstrap.csv')

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--stage',choices=['horizons','geometry','synthetic','stability'],required=True);a=p.parse_args()
    if a.stage=='synthetic':synthetic(a.output)
    else:globals()[a.stage](population(a.output),a.output)
if __name__=='__main__':main()
