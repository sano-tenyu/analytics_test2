"""Prespecified supplemental cohorts, method B, and model sampling stability."""
from pathlib import Path
import json,sys,warnings
import numpy as np,pandas as pd,joblib
from sklearn.base import clone
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('src').resolve()))
from phase_k_r2.core import OffsetCorrection
import run_phase_k_r3_3 as main
OUT=main.OUT;D=main.D
def save(d,n):pd.DataFrame(d).to_csv(OUT/n,index=False)
def run():
    plan={'P09':'strict post-first-pure-completed-PA state; next five same defense PA, no target PA reuse; min 2/group/stratum both partitions, at least 20/group validation','P10':'B1 stable tied full defensive half; A official BS lead loss in same half ending tied; t next attack first pitch or first distinct later same-team relief entry tied; equal origin definition; retrospective official use only; code S/X strike rate if raw type verified','B':'P01,P04,P05,P06-B,P07 fixed 3 forward blocks train-only shared linear OOF baseline plus offset correction','resampling':'P06-B 100 game cluster training bootstrap linear; fixed validation paired, preserve multiplicity','controls':'synthetic null/positive, no empirical exchange without valid conditional support','secondary':'P01 count, P04 next-half reach/K, P06-C K rate and observed runs; individual and cumulative horizon separated'}
    (OUT/'supplementary_contract.json').write_text(json.dumps(plan,indent=2))
    reg=pd.read_csv(OUT/'model_registry.csv');pairs=[];errors=[];method_results=[]
    for id in ['P01','P04','P05','P06-B','P07']:
        spec=reg.loc[reg.id.eq(id)&reg.method.eq('A')&reg.family.eq('linear')&reg.horizon.eq('main')]
        if len(spec)!=2:errors.append(dict(id=id,reason='main model unavailable'));continue
        y=spec.y.iloc[0];s=spec.loc[spec.side.eq('S'),'features'].iloc[0].split('|');sh=spec.loc[spec.side.eq('SH'),'features'].iloc[0].split('|')
        d=pd.read_csv(OUT/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str,'half':str})
        # Restore fixed-width base states before model input (CSV reader is otherwise numeric).
        d['base']=d.base.str.zfill(3)
        d=d.loc[d.in_support&d[y].notna()]
        tr=d.loc[d.dataset_split.eq('train')];va=d.loc[d.dataset_split.eq('validation')]
        dates=np.sort(tr.game_date.unique());bounds=np.array_split(dates,4);fs=[];pp=[]
        try:
            for f in range(1,4):
                a=tr[tr.game_date.isin(np.concatenate(bounds[:f]))];b=tr[tr.game_date.isin(bounds[f])]
                assert a.game_date.max()<b.game_date.min() and set(a.game_pk).isdisjoint(b.game_pk)
                if a[y].nunique()<2 or b.empty:raise ValueError('fold has no binary variation')
                m=main.model(s,'linear','binary')
                with threadpool_limits(limits=2):m.fit(main.matrices(a,s),a[y]);p=main.predict(m,main.matrices(b,s),'binary')
                fs.append(b);pp.append(p)
            corr=pd.concat(fs);oof=np.concatenate(pp)
            base=joblib.load(OUT/'models'/spec.loc[spec.side.eq('S'),'path'].iloc[0]);base_val=main.predict(base,main.matrices(va,s),'binary');pred=[]
            for side,cols in [('S',s),('SH',sh)]:
                m=OffsetCorrection(clone(main.model(cols,'linear','binary')['pre']),'binary')
                with threadpool_limits(limits=2):m.fit(main.matrices(corr,cols),corr[y].to_numpy(float),np.ones(len(corr)),oof);p=m.predict(main.matrices(va,cols),base_val)
                pred.append(p);joblib.dump(m,OUT/'models'/f'{id}_B_offset_{side}.joblib',compress=1)
            q=va[['origin_id','game_pk','pitcher','dataset_split']].copy();q['id']=id;q['Y']=va[y];q['prediction_S']=pred[0];q['prediction_SH']=pred[1];q['M']=pred[1]-pred[0];pairs.append(q)
            method_results.append(dict(id=id,method='B_offset',y=y,train=len(tr),OOF=len(corr),validation=len(va),**main.boot(va[y].to_numpy(float),*pred,va['pitcher' if id=='P07' else 'game_pk'].to_numpy(),'binary')))
        except Exception as exc:errors.append(dict(id=id,reason=repr(exc)))
        print('B',id,flush=True)
    save(method_results,'method_B_results.csv');save(errors,'method_B_errors.csv')
    if pairs:pd.concat(pairs).to_csv(OUT/'method_B_momentum.csv.gz',index=False)
    # 100 paired game-cluster training bootstraps for representative P06-B.
    spec=reg.loc[reg.id.eq('P06-B')&reg.method.eq('A')&reg.family.eq('linear')&reg.horizon.eq('main')]
    s=spec.loc[spec.side.eq('S'),'features'].iloc[0].split('|');sh=spec.loc[spec.side.eq('SH'),'features'].iloc[0].split('|');y='lead_maintained'
    d=pd.read_csv(OUT/'cohort_P06-B.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
    tr=d.loc[d.in_support&d.dataset_split.eq('train')&d[y].notna()].copy();va=d.loc[d.in_support&d.dataset_split.eq('validation')&d[y].notna()].copy()
    prev=joblib.load(OUT/'models'/spec.loc[spec.side.eq('SH'),'path'].iloc[0]);base=joblib.load(OUT/'models'/spec.loc[spec.side.eq('S'),'path'].iloc[0]);reference=main.predict(prev,main.matrices(va,sh),'binary')-main.predict(base,main.matrices(va,s),'binary')
    games=tr.game_pk.unique();group={k:g.index.to_numpy() for k,g in tr.groupby('game_pk')};rng=np.random.default_rng(main.SEED);boot=[]
    for i in range(100):
        ix=np.concatenate([group[g] for g in rng.choice(games,len(games),replace=True)]);a=tr.loc[ix];ps=[]
        for cols in [s,sh]:
            m=main.model(cols,'linear','binary')
            with threadpool_limits(limits=1),warnings.catch_warnings():
                warnings.simplefilter('ignore');m.fit(main.matrices(a,cols),a[y]);ps.append(main.predict(m,main.matrices(va,cols),'binary'))
        mm=ps[1]-ps[0];actual=va[y].to_numpy(float)
        boot.append(dict(rep=i,train=len(a),validation=len(va),loss_difference=float((main.losses(actual,ps[1],'binary')-main.losses(actual,ps[0],'binary')).mean()),mean_abs_M=float(np.abs(mm).mean()),sign_agreement=float(np.mean(np.sign(mm)==np.sign(reference))),spearman=pd.Series(mm).corr(pd.Series(reference),method='spearman')))
        if i%10==9:save(boot,'training_bootstrap_P06_B.csv');print('BOOT',i+1,flush=True)
    save(boot,'training_bootstrap_P06_B.csv')
    # Known synthetic signal vs null. No MLB permutation imposed.
    controls=[]
    for beta in [0,1]:
        rng=np.random.default_rng(735+beta);x=rng.normal(size=(15000,2));prob=1/(1+np.exp(-(.6*x[:,0]+beta*x[:,1])));yy=rng.binomial(1,prob)
        ps=[]
        from sklearn.linear_model import LogisticRegression
        for n in [1,2]:
            m=LogisticRegression(random_state=main.SEED).fit(x[:10000,:n],yy[:10000]);ps.append(m.predict_proba(x[10000:,:n])[:,1])
        z=main.boot(yy[10000:],*ps,np.arange(5000),'binary');controls.append(dict(kind='null' if beta==0 else 'positive',true_beta=beta,**z))
    save(controls,'control_experiment_results.csv')
if __name__=='__main__':run()
