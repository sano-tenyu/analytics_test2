"""Continuous RE24 support and distinct fixed/common/update analyses."""
import numpy as np,pandas as pd,json,joblib
from pathlib import Path
from threadpoolctl import threadpool_limits
import run_phase_k_r3_3 as m
O=m.OUT
def run():
 (O/'continuous_extension_plan.json').write_text(json.dumps({'P11':'supplement continuous DRE overlap (original sign groups unavailable); within same S and run stratum require >=2 distinct DRE values each split and intersect ranges; compare M0/1/2/3; no threshold adaptation','persistence_common':'P01,P04,P05,P06-B,P07 same origin & same observed h1..5 (P07 h1,2,3,5); report individual and any reach through h; fixed linear fits; broader h6-10 already saved','updated':'M at consecutive chronological origins in same game-team or pitcher; descriptive autocorrelation, no duration threshold'},indent=2))
 d=pd.read_csv(O/'cohort_P11.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
 good=[]
 for st,g in d.groupby('stratum'):
    t=g[g.dataset_split.eq('train')];v=g[g.dataset_split.eq('validation')]
    if t.def_RE24.nunique()<2 or v.def_RE24.nunique()<2:continue
    lo=max(t.def_RE24.min(),v.def_RE24.min());hi=min(t.def_RE24.max(),v.def_RE24.max())
    if lo<hi:
     z=g[g.def_RE24.between(lo,hi)]
     if z[z.dataset_split.eq('train')].def_RE24.nunique()>=2 and z[z.dataset_split.eq('validation')].def_RE24.nunique()>=2:good.extend(z.index)
 d['continuous_support']=d.index.isin(good);d.to_csv(O/'P11_continuous_support_cohort.csv.gz',index=False)
 q=d.loc[d.continuous_support&d.score.notna()]
 va=q[q.dataset_split.eq('validation')];tr=q[q.dataset_split.eq('train')]
 stats=[];pred=[];points=[];registry=[]
 if len(va)>=20 and len(tr)>=50:
    result=m.adjustment(va,'def_RE24','score',linear=True)
    if result:stats.append(dict(id='P11_continuous',status='estimated',exposure='def_RE24',Y='score',method='supplement continuous overlap and within-stratum slope',**result))
    sc=m.S
    defs={'M0':sc,'M1':sc+['runs_allowed','zero_runs'],'M2':sc+['def_RE24'],'M3':sc+['runs_allowed','zero_runs','def_RE24']}
    for family in ['linear','hist']:
     ps={}
     for name,cols in defs.items():
      mdl=m.model(cols,family,'binary')
      with threadpool_limits(limits=2):mdl.fit(m.matrices(tr,cols),tr.score);ps[name]=m.predict(mdl,m.matrices(va,cols),'binary')
      file=O/'models'/f'P11_continuous_{family}_{name}.joblib';joblib.dump(mdl,file,compress=1)
      registry.append(dict(id='P11_continuous',family=family,model=name,features='|'.join(cols),train=len(tr),validation=len(va),path=file.name,sha256=m.sha(file)))
     for b,h in [('M0','M1'),('M0','M2'),('M1','M2'),('M1','M3'),('M2','M3'),('M0','M3')]:
      z=m.boot(va.score.to_numpy(float),ps[b],ps[h],va.game_pk.to_numpy(),'binary');pred.append(dict(id='P11_continuous',method=h+'-'+b,family=family,train=len(tr),validation=len(va),**z))
      v=va[['origin_id','game_pk','pitcher','team','origin_order','origin_time']].copy();v['method']=h+'-'+b;v['family']=family;v['Y']=va.score;v['prediction_S']=ps[b];v['prediction_SH']=ps[h];v['M']=ps[h]-ps[b];points.append(v)
 else:stats.append(dict(id='P11_continuous',status='検証不能',reason='continuous overlap too small',n=len(va)))
 pd.DataFrame(stats).to_csv(O/'P11_continuous_adjusted.csv',index=False);pd.DataFrame(pred).to_csv(O/'P11_four_model_continuous.csv',index=False);pd.DataFrame(registry).to_csv(O/'P11_model_registry.csv',index=False)
 if points:pd.concat(points).to_csv(O/'P11_continuous_momentum.csv.gz',index=False)
 print('P11 continuous',len(tr),len(va),flush=True)
 reg=pd.read_csv(O/'model_registry.csv');rows=[];obs=[]
 for id in ['P01','P04','P05','P06-B','P07']:
    specs=reg.loc[reg.id.eq(id)&reg.horizon.eq('main')&reg.method.eq('A')&reg.family.eq('linear')]
    if len(specs)!=2:continue
    c0=specs.loc[specs.side.eq('S'),'features'].iloc[0].split('|');c1=specs.loc[specs.side.eq('SH'),'features'].iloc[0].split('|')
    d=pd.read_csv(O/f'cohort_{id}.csv.gz',low_memory=False,dtype={'base':str});d.base=d.base.str.zfill(3)
    target='first_swing' if id=='P04' else 'future_zero' if id=='P07' else 'reach'
    hs=[1,2,3,5] if id=='P07' else list(range(1,11));cols=[f'{target}_h{h}' for h in hs]
    for endpoint in [5,10] if id!='P07' else [5]:
      use=[f'{target}_h{h}' for h in hs if h<=endpoint]
      common=d.loc[d.in_support&d[use].notna().all(axis=1)].copy()
      for split,g in common.groupby('dataset_split'):obs.append(dict(id=id,scope=f'common_h{endpoint}',split=split,n=len(g)))
      if len(common[common.dataset_split.eq('validation')])<20:continue
      # individual and cumulative any event with fixed initial S,H, not updated along the path.
      for h,y in [(h,f'{target}_h{h}') for h in hs if h<=endpoint]:
       common['cumulative_any']=common[[f'{target}_h{k}' for k in hs if k<=h]].max(axis=1)
       for metric in ['individual','cumulative_any']:
        col=y if metric=='individual' else 'cumulative_any'
        tr=common.loc[common.dataset_split.eq('train')];va=common.loc[common.dataset_split.eq('validation')]
        if len(tr)<50 or tr[col].nunique()<2 or va[col].nunique()<2:continue
        ps=[]
        for cs in [c0,c1]:
         mod=m.model(cs,'linear','binary')
         with threadpool_limits(limits=2):mod.fit(m.matrices(tr,cs),tr[col]);ps.append(m.predict(mod,m.matrices(va,cs),'binary'))
        z=m.boot(va[col].to_numpy(float),*ps,va['pitcher' if id=='P07' else 'game_pk'].to_numpy(),'binary')
        rows.append(dict(id=id,scope=f'common_h{endpoint}',h=h,target=target,estimand=metric,train=len(tr),validation=len(va),mean_M=float(np.mean(ps[1]-ps[0])),mean_abs_M=float(np.abs(ps[1]-ps[0]).mean()),**z))
    print('COMMON',id,flush=True)
 pd.DataFrame(rows).to_csv(O/'common_cohort_persistence.csv',index=False);pd.DataFrame(obs).to_csv(O/'persistence_observation_counts.csv',index=False)
 v=pd.read_csv(O/'momentum_estimates.csv.gz',low_memory=False)
 v=v.loc[v.method.eq('A')&v.family.eq('linear')].copy()
 v['origin_time_parsed']=pd.to_datetime(v.origin_time,utc=True,format='mixed',errors='coerce')
 v=v.sort_values(['id','origin_time_parsed','game_pk','origin_order'])
 out=[]
 for id,g in v.groupby('id'):
    keys=['pitcher'] if id=='P07' else ['game_pk','team']
    g=g.copy();g['previous_M']=g.groupby(keys).M.shift();g['previous_origin']=g.groupby(keys).origin_id.shift()
    k=g.dropna(subset=['previous_M'])
    out.append(dict(id=id,n=len(k),axis='pitcher_appearance' if id=='P07' else 'same_game_team_origin',lag1_pearson=k.M.corr(k.previous_M),lag1_spearman=k.M.corr(k.previous_M,method='spearman'),overlapping_history_possible=id=='P07'))
    g[['id','origin_id','game_pk','pitcher','team','origin_time','M','previous_origin','previous_M']].to_csv(O/f'updated_{id}_trajectory.csv.gz',index=False)
 pd.DataFrame(out).to_csv(O/'updated_momentum_results.csv',index=False)
if __name__=='__main__':run()
