"""Paired evaluation, honest coverage and structured uncertainty diagnostics."""
from .core import *
from .workflow import get_pair,ppath
from scipy.special import ndtr
from scipy.optimize import minimize
from sklearn.linear_model import Ridge
from exploration.comparison import bh_adjust,cluster_interval
from phase_k.temporal import sign_runs,group_columns

METHODS=['A_linear','A_hist','B_linear','C_linear','C_hist','D_equal']

def validate_pair(a,b):
 d=a.merge(b,on=KEY3,suffixes=('_a','_b'),validate='one_to_one')
 if len(d)!=len(a) or len(d)!=len(b):raise ValueError('Stability population mismatch')
 if not np.array_equal(d.y_true_a,d.y_true_b) or not np.array_equal(d.den_a,d.den_b):raise ValueError('Different outcome or denominator')
 return d

def stability(a,b):
 d=validate_pair(a,b);x=d.M_a.to_numpy();y=d.M_b.to_numpy();n=len(x);k=max(1,int(np.ceil(.1*n)))
 def overlap(xx,yy):
  A=set(xx);B=set(yy);return len(A&B)/len(A|B)
 return dict(n=n,games=d.game_pk.nunique(),sign_agreement=float((sign(x)==sign(y)).mean()),pearson=pd.Series(x).corr(pd.Series(y)),spearman=pd.Series(x).corr(pd.Series(y),method='spearman'),mean_absolute_difference=float(abs(x-y).mean()),rms_difference=float(np.sqrt(np.mean((x-y)**2))),mean_M_a=x.mean(),mean_M_b=y.mean(),variance_a=x.var(ddof=1),variance_b=y.var(ddof=1),mean_abs_a=abs(x).mean(),mean_abs_b=abs(y).mean(),top10_jaccard=overlap(np.argsort(x)[-k:],np.argsort(y)[-k:]),bottom10_jaccard=overlap(np.argsort(x)[:k],np.argsort(y)[:k]),abs_top10_jaccard=overlap(np.argsort(abs(x))[-k:],np.argsort(abs(y))[-k:]))

def symmetric_lookup(table,a,b):
 q=table[(table.reference.eq(a)&table.comparison.eq(b))|(table.reference.eq(b)&table.comparison.eq(a))]
 return None if q.empty else q.iloc[0]

def calibration_stats(q,c,kind):
 p=q[c].to_numpy();y=q.y_true.to_numpy();w=q.den.to_numpy();w=w/w.sum()
 if kind in ['binary','ratio']:
  good=(p>0)&(p<1)
  if not good.all() or np.ptp(p)<1e-10:return dict(calibration_status='計算不能:boundary/constant prediction',intercept=np.nan,slope=np.nan)
  x=logit(p)
  def objective(v):
   eta=v[0]+v[1]*x;err=expit(eta)-y
   return float(w@(np.logaddexp(0,eta)-y*eta)),np.array([w@err,w@(err*x)])
  z=minimize(objective,[0.,1.],jac=True,method='BFGS',options={'gtol':1e-7,'maxiter':300})
  return dict(calibration_status='実施済み' if z.success else '計算不能:optimizer',intercept=z.x[0] if z.success else np.nan,slope=z.x[1] if z.success else np.nan,mean_prediction_error=float(w@(p-y)))
 v=np.average((p-np.average(p,weights=w))**2,weights=w)
 slope=np.average((p-np.average(p,weights=w))*(y-np.average(y,weights=w)),weights=w)/v if v>0 else np.nan
 return dict(calibration_status='実施済み' if v>0 else '計算不能:constant',intercept=np.average(y,weights=w)-slope*np.average(p,weights=w),slope=slope,mean_prediction_error=float(w@(p-y)))

def distribution(q):
 m=q.M.to_numpy();r=dict(n=len(q),games=q.game_pk.nunique(),opportunities=q.den.sum(),mean=m.mean(),variance=m.var(ddof=1),std=m.std(ddof=1),mean_abs=abs(m).mean(),exact_zero=(m==0).mean(),numerical_zero=(abs(m)<=1e-12).mean(),positive=(m>1e-12).mean(),negative=(m< -1e-12).mean())
 for level in [.01,.05,.25,.5,.75,.95,.99]:r['q'+str(int(level*100))]=np.quantile(m,level)
 return r

def paired_interaction(a,b,metric,seed):
 d=validate_pair(a,b);w=d.den_a.to_numpy();y=d.y_true_a.to_numpy();g=d.game_pk.to_numpy();_,ix=np.unique(g,return_inverse=True);n=ix.max()+1
 from phase_k.evaluation import losses
 arrays=[losses(y,d[c],metric) for c in ['p_s_a','p_h_a','p_s_b','p_h_b']];stats=np.stack([np.bincount(ix,weights=w*val,minlength=n) for val in [np.ones(len(w)),*arrays]],axis=1)
 def calc(z):
  values=z[...,1:]/z[...,:1]
  if metric=='rmse':values=np.sqrt(values)
  return (values[...,1]-values[...,0])-(values[...,3]-values[...,2])
 effect=float(calc(stats.sum(axis=0)));draw=np.random.default_rng(seed).integers(n,size=(300,n));dist=calc(stats[draw].sum(axis=1));lo,hi=np.quantile(dist,[.025,.975]);return dict(difference=effect,ci_low=lo,ci_high=hi,comparison='DeltaL(method)-DeltaL(A); descriptive paired bootstrap',p_value=np.nan)

def magnitude_sensitivity(a,b,unit):
 d=validate_pair(a,b);thresholds=[0.,1e-12]+([.001,.005,.01] if unit=='probability' else [.1,.5,1.] if unit=='km/h' else [.001,.01,.05] if unit=='expected_runs' else [.01,.05,.1]);rows=[]
 for t in thresholds:
  keep=d.M_a.abs().gt(t)&d.M_b.abs().gt(t)
  rows.append(dict(threshold=t,n_total=len(d),n_retained=int(keep.sum()),fraction_retained=keep.mean(),sign_agreement_on_retained=float((sign(d.loc[keep,'M_a'])==sign(d.loc[keep,'M_b'])).mean()) if keep.any() else np.nan,interpretation='conditional sensitivity; no claim of improved all-anchor stability'))
 return rows

def negative_controls(out):
 rows=[];coverage=[];rng=np.random.default_rng(20261218)
 for replicate in range(20):
  seed=20261218+replicate
  for beta in [0.,.25]:
   rng=np.random.default_rng(seed);games=np.repeat(np.arange(100),50);S=rng.integers(0,4,len(games));noise=rng.normal(size=len(games));innov=rng.normal(size=len(games));v=pd.Series(innov)
   h3=v.groupby(games).transform(lambda a:a.rolling(3,min_periods=3).mean());h5=v.groupby(games).transform(lambda a:a.rolling(5,min_periods=5).mean());valid=h5.notna().to_numpy();X=np.c_[S,h3,h5][valid];g=games[valid];y=.2*S[valid]+beta*h5.to_numpy()[valid]+noise[valid];train=g<80
   a=Ridge(alpha=1.).fit(X[train,:1],y[train]);b=Ridge(alpha=1.).fit(X[train],y[train]);ps=a.predict(X[~train,:1]);ph=b.predict(X[~train]);M=ph-ps;truth=beta*X[~train,2]
   htest=pd.DataFrame(dict(S=X[~train,0],H3=X[~train,1],H5=X[~train,2],game=g[~train]));permuted=htest[['H3','H5']].copy()
   for _,idx in htest.groupby(['game','S']).groups.items():permuted.loc[idx]=htest.loc[rng.permutation(idx),['H3','H5']].to_numpy()
   changed=(permuted.to_numpy()!=htest[['H3','H5']].to_numpy()).any(axis=1)
   tmp=pd.DataFrame(dict(game=g[~train],M=M));prior=tmp.groupby('game').M.shift();acf=tmp.M.corr(prior)
   rows.append(dict(replicate=replicate,seed=seed,beta=beta,truth='known_null' if beta==0 else 'known_positive',n_train=train.sum(),n_evaluation=(~train).sum(),M_mean_abs=abs(M).mean(),M_vs_true_RMSE=np.sqrt(np.mean((M-truth)**2)),delta_MAE=np.mean(abs(y[~train]-ph))-np.mean(abs(y[~train]-ps)),ACF_lag1=acf,formal_real_game_null=False,models_fitted=2))
   coverage.append(dict(replicate=replicate,beta=beta,eligible_rows=len(htest),changed_H_rows=changed.sum(),changed_fraction=changed.mean(),changed_features='synthetic past H3/H5 vector',retained='S and within-row H3/H5 covariance; whole-game split',destroyed='neighbor rolling overlap after row permutation',impossible_SH_under_independent_DGP=False,missingness_changed=False,exchangeability='row conditional on independent S only; not joint temporal sequence',validity='DGP null/positive valid; permutation not valid temporal null'))
 write(pd.DataFrame(rows),out/'negative_control_results.csv');write(pd.DataFrame(coverage),out/'negative_control_effective_coverage.csv')
 write(pd.DataFrame([dict(control='real_exact_S0_H_swap',status='未成立',reason='K all 16 series actual changed rows=0',formal_null=False),dict(control='known_DGP_null_positive',status='実施済み',reason='independent S, shared rolling past innovation; true M known; simulated continuous outcome only',formal_null='DGP only'),dict(control='synthetic_within_S_vector_swap',status='記述的対照',reason='row S/H compatibility retained; temporal window consistency destroyed',formal_null=False)]),out/'negative_control_designs.csv')

def analyze(repo,out):
 start=time.monotonic();data=Data(repo,out)
 if not (out/'training_execution.json').exists():raise ValueError('Finish frozen training first')
 perf=[];cal=[];dists=[];comp=[];stab=[];window=[];magnitudes=[];inventory=[];oof=[];trainscores=[];predmap={};denominators=[]
 # Repair coverage on a copy of all391, preserving original verdicts.
 old=read(data.kr/'criterion_coverage_391.csv');gates=read(data.kr/'adoption_gate_reconciliation_391.csv');direct=read(data.k/'K_model_state_history_stability.csv');directions=[]
 for row in direct.itertuples():
  forward=symmetric_lookup(direct,row.reference,row.comparison);reverse=symmetric_lookup(direct,row.comparison,row.reference)
  assert np.isclose(forward.sign_agreement,reverse.sign_agreement,equal_nan=True) and np.isclose(forward.spearman,reverse.spearman,equal_nan=True)
  directions.append(dict(reference=row.reference,comparison=row.comparison,n=row.n,symmetric=True,sign_agreement=row.sign_agreement,spearman=row.spearman,source='K_model_state_history_stability.csv; original unchanged'))
 write(pd.DataFrame(directions),out/'directional_comparison_audit.csv')
 def status_model(row):
  if pd.isna(row.model_sign_agreement):return '適用対象外' if '対象外' in str(row.model_comparison) else '未実施'
  return '実施済み・基準通過' if row.model_sign_agreement>=.8 and row.model_spearman>=.5 else '実施済み・基準未達'
 old['K_R2_model_status']=[status_model(row) for row in old.itertuples()];old['K_R2_training_status']=old.training_status.map({'未実施':'未実施','基準内':'実施済み・基準通過','基準未達':'実施済み・基準未達'})
 write(old,out/'old_391_criterion_coverage.csv');write(gates,out/'old_K_adoption_rules_preserved.csv')
 for i,s in enumerate(data.specs):
  pairs={method:get_pair(out,s,'validation',method) for method in METHODS};predmap[s['id']]=pairs
  for method,q in pairs.items():
   assert set(q.game_pk)<=set(data.valid.game_pk) and np.array_equal(q.M.to_numpy(),(q.p_h-q.p_s).to_numpy())
   tags={c:s[c] for c in ['y','h','s','history','scope','domain','unit','primary_metric','role']};tags.update(specification=s['id'],method=method,n=len(q),games=q.game_pk.nunique(),opportunities=q.den.sum(),primary=s['role'].startswith('primary'))
   inventory.append(dict(**tags,path=str(ppath(out,s,'validation',method)),sha256=sha(ppath(out,s,'validation',method)),keys_unique=not q.duplicated(KEY3).any(),final_test_Y_parsed=0))
   metric=s['primary_metric'];rr=paired(q,metric,reps=300,seed=data.contract['seed']);perf.append(dict(**tags,**{k:v for k,v in rr.items() if k!='games'},comparison_family=('primary/' if tags['primary'] else 'sensitivity/')+s['domain']))
   for side,c in [('S','p_s'),('S_H','p_h')]:
    cal.append(dict(**tags,model=side,**scores(q.y_true,q[c],q.den,s['kind']),**calibration_stats(q,c,s['kind'])))
   dists.append(dict(**{k:v for k,v in tags.items() if k not in ['n','games','opportunities']},**distribution(q)))
   if method not in ['A_linear','A_hist']:
    refs=['A_hist' if method=='C_hist' else 'A_linear'] if method!='D_equal' else ['A_linear','A_hist']
    for ref in refs:
     validate_pair(q,pairs[ref]);comparison=q.copy();comparison.p_s=pairs[ref].p_h
     cc=paired(comparison,metric,reps=300,seed=data.contract['seed']);it=paired_interaction(q,pairs[ref],metric,data.contract['seed'])
     comp.append(dict(**tags,reference_method=ref,comparison='H prediction method vs H prediction reference',**{k:v for k,v in cc.items() if k!='games'},incremental_loss_difference=it['difference'],incremental_ci_low=it['ci_low'],incremental_ci_high=it['ci_high'],comparison_family=('method_vs_A/primary/' if tags['primary'] else 'method_vs_A/sensitivity/')+s['domain']))
   for fold in [1,2,3]:
    path=ppath(out,s,f'window{fold}',method)
    if path.exists():window.append(dict(**tags,fold=fold,**{k:v for k,v in stability(q,read(path)).items() if k not in ['n','games']},status='実施済み',source_prediction=str(path)))
   # OOF and in-sample errors are separated and retain temporal population.
   chunks=[]
   for fold in [1,2,3]:
    path=ppath(out,s,f'fold{fold}',method)
    if path.exists():
     dd=read(path);chunks.append(dd)
     for side,c in [('S','p_s'),('S_H','p_h')]:oof.append(dict(specification=s['id'],method=method,fold=fold,side=side,n=len(dd),games=dd.game_pk.nunique(),metric=metric,loss=scores(dd.y_true,dd[c],dd.den,s['kind'])[metric],selection='past folds only for C; prior OOF residuals only for B'))
   tt=get_pair(out,s,'train_in_sample',method)
   for side,c in [('S','p_s'),('S_H','p_h')]:trainscores.append(dict(specification=s['id'],method=method,side=side,n=len(tt),metric=metric,loss=scores(tt.y_true,tt[c],tt.den,s['kind'])[metric],residual_training_input=False))
  for aa,bb in [('A_linear','A_hist'),('C_linear','C_hist'),('A_linear','B_linear'),('A_linear','D_equal'),('A_hist','D_equal')]:
   st=stability(pairs[aa],pairs[bb]);stab.append(dict(specification=s['id'],domain=s['domain'],unit=s['unit'],reference=aa,comparison=bb,**st))
   for row in magnitude_sensitivity(pairs[aa],pairs[bb],s['unit']):magnitudes.append(dict(specification=s['id'],domain=s['domain'],unit=s['unit'],reference=aa,comparison=bb,**row))
  print('EVALUATED',i+1,len(data.specs),s['id'],flush=True)
 pf=pd.DataFrame(perf);cp=pd.DataFrame(comp)
 for table in [pf,cp]:
  table['q_value']=np.nan
  for _,idx in table.groupby('comparison_family').groups.items():
   pv=table.loc[idx,'p_value'];table.loc[idx,'q_value']=np.where(pv.notna(),bh_adjust(pv.fillna(1)),np.nan)
  table['conclusion']=np.where(table.q_value.lt(.05)&table.ci_high.lt(0),'lower_loss',np.where(table.q_value.lt(.05)&table.ci_low.gt(0),'higher_loss','not_confirmed'))
 write(pf,out/'estimation_method_performance.csv');write(cp,out/'paired_loss_comparisons.csv');write(pd.DataFrame(cal),out/'calibration_comparisons.csv');write(pd.DataFrame(dists),out/'M_distribution_comparisons.csv');write(pd.DataFrame(stab),out/'model_stability_comparisons.csv');write(pd.DataFrame(window),out/'training_window_stability.csv');write(pd.DataFrame(magnitudes),out/'M_magnitude_sensitivity.csv');write(pd.DataFrame(inventory),out/'prediction_inventory.csv');write(pd.DataFrame(oof),out/'temporal_oof_performance.csv');write(pd.DataFrame(trainscores),out/'training_in_sample_performance.csv')
 write(pd.DataFrame(stab)[['specification','reference','comparison','n','sign_agreement']],out/'M_sign_agreement.csv');write(pd.DataFrame(stab)[['specification','reference','comparison','n','spearman','pearson']],out/'M_rank_agreement.csv')
 # Paired common OOF cohort, including B warmup omission.
 common_oof=[]
 for s in data.specs:
  for fold in [2,3]:
   for method in METHODS:
    q=get_pair(out,s,f'fold{fold}',method);common_oof.append(dict(specification=s['id'],method=method,fold=fold,n=len(q),**paired(q,s['primary_metric'],reps=300,seed=data.contract['seed'])))
 write(pd.DataFrame(common_oof),out/'temporal_oof_common_cohort.csv')
 # Fixed hyperparameters, whole-game resampling; not precise 95% intervals at 12 replicates.
 uncertainty=[];rankboot=[]
 for s in [x for x in data.specs if x['role'].startswith('primary') and int(x['h'])==1]:
  for method in [x for x in METHODS if x!='B_linear']:
   base=predmap[s['id']][method];arr=[]
   for rep in range(data.contract['training_resamples']):
    q=get_pair(out,s,f'bootstrap{rep}',method);validate_pair(base,q);arr.append(q.M.to_numpy());rankboot.append(dict(specification=s['id'],domain=s['domain'],method=method,replicate=rep,**stability(base,q)))
   arr=np.stack(arr);u=base[KEY3].copy();u['specification']=s['id'];u['method']=method;u['unit']=s['unit'];u['point_M']=base.M;u['mean_M_resamples']=arr.mean(axis=0);u['median_M_resamples']=np.median(arr,axis=0);u['sd_M_resamples']=arr.std(axis=0,ddof=1);u['empirical_q025_not_precision_CI']=np.quantile(arr,.025,axis=0);u['empirical_q975_not_precision_CI']=np.quantile(arr,.975,axis=0);u['positive_fraction']=(arr>1e-12).mean(axis=0);u['negative_fraction']=(arr< -1e-12).mean(axis=0);u['numerical_zero_fraction']=(abs(arr)<=1e-12).mean(axis=0);u['same_sign_as_point']=(sign(arr)==sign(base.M.to_numpy())[None,:]).mean(axis=0);u['replicates']=len(arr);u['scope']='training-game bootstrap; hyperparameter selection fixed; only 12 draws'
   write(u,out/'uncertainty'/f"{s['id']}__{method}.csv");uncertainty.append(dict(specification=s['id'],domain=s['domain'],method=method,n=len(u),replicates=len(arr),median_sd=u.sd_M_resamples.median(),mean_abs_point=abs(base.M).mean(),mean_same_sign_as_point=u.same_sign_as_point.mean(),fraction_positive_in_all=(u.positive_fraction==1).mean(),fraction_negative_in_all=(u.negative_fraction==1).mean(),unit=s['unit'],precise_95_CI=False,model_selection_refitted=False))
 write(pd.DataFrame(uncertainty),out/'training_uncertainty_summary.csv');write(pd.DataFrame(rankboot),out/'training_resample_stability.csv')
 # Temporal axes preserve missing observations rather than shortening lags.
 temporal=[];runrows=[];boundary=[];common=[];subgroups=[];examples=[]
 firstgames=set(data.valid[['game_pk','game_date']].drop_duplicates().sort_values(['game_date','game_pk']).game_pk.head(2))
 for s in data.specs:
  source=data.nowvalid if s['axis']=='pitch' else data.valid[data.valid.is_completed.eq(1)].assign(pitch_number=0)
  axis_cols=KEY3+['batting_team','J_stint','half_inning_index','pitcher_start','batter_start']
  axis=source[axis_cols].sort_values(KEY3).reset_index(drop=True);groups=group_columns(s)
  for method,q in predmap[s['id']].items():
   full=axis.merge(q[KEY3+['M']],on=KEY3,how='left',validate='one_to_one');gg=full.groupby(groups,sort=False)
   for lag in range(1,11):
    prior=gg[['M','half_inning_index','pitcher_start']].shift(lag);good=full.M.notna()&prior.M.notna()
    samehalf=full.half_inning_index.eq(prior.half_inning_index);samepitch=full.pitcher_start.eq(prior.pitcher_start)
    for label,mask in [('all',good),('same_half',good&samehalf),('cross_half',good&~samehalf),('same_pitcher',good&samepitch),('changed_pitcher',good&~samepitch)]:
     x=full.loc[mask,'M'];y=prior.loc[mask,'M'];rho=x.corr(y) if len(x)>2 else np.nan
     temporal.append(dict(specification=s['id'],method=method,axis=s['axis'],lag=lag,boundary=label,n=int(mask.sum()),games=full.loc[mask,'game_pk'].nunique(),rho=rho,CI_status='未実施:descriptive ACF; primary uncertainty is paired loss bootstrap'))
     if lag==1 and len(x):boundary.append(dict(specification=s['id'],method=method,boundary=label,n=len(x),sign_reversal=(sign(x)!=sign(y)).mean(),mean_absolute_change=abs(x.to_numpy()-y.to_numpy()).mean()))
   for row in sign_runs(full,s):runrows.append(dict(specification=s['id'],method=method,**row))
   examples.append(full[full.game_pk.isin(firstgames)].assign(specification=s['id'],method=method,unit=s['unit']))
   # Identity axes are distinct supplementary series, not team horizons.
   for actor in ['pitcher_start','batter_start']:
    prev=full.groupby(['game_pk',actor]).M.shift();keep=full.M.notna()&prev.notna();temporal.append(dict(specification=s['id'],method=method,axis='same_'+actor,lag=1,boundary='all',n=keep.sum(),games=full.loc[keep,'game_pk'].nunique(),rho=full.loc[keep,'M'].corr(prev[keep]),CI_status='未実施:descriptive'))
  # Context/player disagreement is diagnostic only, no new inference or adjustment.
  q=validate_pair(predmap[s['id']]['A_linear'],predmap[s['id']]['A_hist']);_,fr=data.frames(s,'full');meta=fr[KEY3+['pitcher_start','batter_start','batting_team','inning','score_diff','outs_before']];q=q.merge(meta,on=KEY3,validate='one_to_one');q['agreement']=sign(q.M_a)==sign(q.M_b)
  for col in ['pitcher_start','batter_start','batting_team','inning','outs_before']:
   for level,v in q.groupby(col,dropna=False):subgroups.append(dict(specification=s['id'],domain=s['domain'],group=col,level=level,n=len(v),games=v.game_pk.nunique(),sign_agreement=v.agreement.mean(),mean_abs_M_linear=v.M_a.abs().mean(),mean_abs_M_hist=v.M_b.abs().mean(),descriptive=True))
 write(pd.DataFrame(temporal),out/'temporal_stability_comparisons.csv');write(pd.DataFrame(runrows),out/'M_observed_runs.csv');write(pd.DataFrame(boundary),out/'temporal_boundaries.csv');write(pd.concat(examples,ignore_index=True),out/'preselected_game_M_sequences.csv');write(pd.DataFrame(subgroups),out/'context_player_stability.csv')
 for (scope,y,s,H),specs in pd.DataFrame(data.specs).groupby(['scope','y','s','history']):
  if len(specs)<3 or not set([1,3,5])<=set(pd.to_numeric(specs.h)):continue
  selected={int(row.h):row._asdict() for row in specs.itertuples(index=False) if int(row.h) in [1,3,5]}
  for method in METHODS:
   qs={h:predmap[meta['id']][method] for h,meta in selected.items()};sets=[set(map(tuple,d[KEY3].to_numpy())) for d in qs.values()];shared=set.intersection(*sets)
   for h,q in qs.items():
    keep=[tuple(k) in shared for k in q[KEY3].to_numpy()];d=q.loc[keep];common.append(dict(scope=scope,y=y,s=s,history=H,h=h,method=method,n_all=len(q),n_common=len(d),common_fraction=len(d)/len(q),**paired(d,selected[h]['primary_metric'],reps=300,seed=data.contract['seed'])))
 write(pd.DataFrame(common),out/'horizon_common_cohort_comparisons.csv')
 write(read(data.kr/'future_behavior_observation_rates.csv'),out/'observation_process_audit.csv')
 negative_controls(out)
 # Honest status evaluation with old thresholds, no final adoption.
 statuses=[];ss=pd.DataFrame(stab);ww=pd.DataFrame(window);cc=pd.DataFrame(cal)
 for row in pf.itertuples():
  sib=('A_hist' if row.method=='A_linear' else 'A_linear' if row.method=='A_hist' else 'C_hist' if row.method=='C_linear' else 'C_linear' if row.method=='C_hist' else None)
  q=ss[ss.specification.eq(row.specification)];sibling=symmetric_lookup(q,row.method,sib) if sib else None
  modelstatus='適用対象外' if not sib else '未実施' if sibling is None else '計算不能' if not np.isfinite(sibling.spearman) else '実施済み・基準通過' if sibling.sign_agreement>=.8 and sibling.spearman>=.5 else '実施済み・基準未達'
  ws=ww[ww.specification.eq(row.specification)&ww.method.eq(row.method)];trainstatus='未実施' if ws.empty else 'データ不足' if len(ws)<3 else '実施済み・基準通過' if (ws.sign_agreement.ge(.8)&ws.spearman.ge(.5)).all() else '実施済み・基準未達'
  c=cc[cc.specification.eq(row.specification)&cc.method.eq(row.method)].set_index('model');calcols=['ece','brier'] if row.unit=='probability' else ['rmse','mae'];calok=all(c.loc['S_H',v]<=c.loc['S',v] for v in calcols)
  gain=row.conclusion=='lower_loss';stable=modelstatus=='実施済み・基準通過' and trainstatus=='実施済み・基準通過'
  if row.conclusion=='higher_loss':candidate='性能悪化が確認された'
  elif modelstatus in ['適用対象外','未実施','計算不能','監査不合格','データ不足'] or trainstatus in ['データ不足','未実施']:candidate='検証不足で判断できない'
  elif gain and stable:candidate='追加予測価値と安定性の両方に支持がある'
  elif gain:candidate='追加予測価値はあるが安定性が不足している'
  elif stable:candidate='安定性はあるが追加予測価値が不足している'
  else:candidate='追加予測価値と安定性の両方が不足している'
  statuses.append(dict(specification=row.specification,domain=row.domain,method=row.method,n=row.n,unit=row.unit,predictive_status='実施済み・基準通過' if gain else '実施済み・基準未達',model_stability_status=modelstatus,training_stability_status=trainstatus,calibration_status='実施済み・基準通過' if calok else '実施済み・基準未達',resampling_status='実施済み' if row.specification in set(pd.DataFrame(uncertainty).specification) and row.method!='B_linear' else '未実施',sensitivity_reversal_status='未実施:all state variants not refitted',candidate_status=candidate,formal_adoption=False))
 write(pd.DataFrame(statuses),out/'criterion_coverage.csv');write(pd.DataFrame(statuses),out/'candidate_evaluation.csv')
 write(pf.groupby(['domain','primary','method','conclusion']).size().reset_index(name='comparisons'),out/'domain_level_summary.csv');write(pf.groupby(['method','conclusion']).size().reset_index(name='comparisons'),out/'estimation_method_summary.csv')
 write(pd.DataFrame([dict(method='A',estimand='same conditional expectations, independent models',variants='linear,hist',new_features=False),dict(method='B',estimand='same expectations via shared f and symmetric offset corrections; probability/mean scale',variants='linear; hist not implemented',new_features=False),dict(method='C',estimand='same expectations with training-only regularization/complexity selection',variants='linear,hist',new_features=False),dict(method='D',estimand='same expectations via common nonnegative weights summing to 1',variants='equal .5/.5',new_features=False)]),out/'estimation_method_registry.csv')
 js(out/'analysis_execution.json',dict(seconds=time.monotonic()-start,evaluated_pairs=len(pf),resampling_statistical_precision='12 draws only; not precise intervals',final_test_Y_parsed=0))
 print('ANALYSIS_DONE',len(pf),'pairs',flush=True)
