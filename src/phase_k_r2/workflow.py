"""Forward CV then frozen validation evaluation; all writes confined to new K-R2."""
import json,time
from pathlib import Path
import numpy as np
import pandas as pd
from .core import *

def ppath(out,spec,stage,method):return out/'predictions'/stage/(spec['id']+'__'+method+'.csv')
def output_pair(out,spec,stage,method,d):write(d,ppath(out,spec,stage,method))
def get_pair(out,spec,stage,method):return read(ppath(out,spec,stage,method))
def ensemble(a,b):
 if not np.array_equal(a[KEY3+['y_true','den']],b[KEY3+['y_true','den']]):raise ValueError('Unpaired ensemble')
 q=a.copy();q.p_s=(a.p_s+b.p_s)/2;q.p_h=(a.p_h+b.p_h)/2;q.M=q.p_h-q.p_s;return q

def prior_correction(data,spec,folds):
 frames=[];base=[]
 for f in folds:
  _,va=data.frames(spec,f);q=get_pair(data.out,spec,f'fold{f}','A_linear')
  assert np.array_equal(q[KEY3+['y_true','den']].to_numpy(),va[KEY3+['y_true','den']].to_numpy())
  frames.append(va);base.append(q.p_s.to_numpy())
 return pd.concat(frames,ignore_index=True),np.concatenate(base)

def choose(cv,spec,family,side,prior_folds):
 q=cv[(cv.specification==spec['id'])&(cv.family==family)&(cv.side==side)&cv.fold.isin(prior_folds)]
 if q.empty:return 'base'
 means=q.groupby('variant').loss.mean();minimum=means.min();order=['base','strong','shallow']
 return next(v for v in order if v in means and means[v]<=minimum+1e-10)

def train(repo,out):
 start=time.monotonic();data=Data(repo,out);engine=Engine(data);cv=[];selection={}
 # No new validation prediction is generated until the entire search has frozen.
 for i,s in enumerate(data.specs):
  for fold in [1,2,3]:
   tr,va=data.frames(s,fold)
   for family in ['linear','hist']:
    for variant in (['base','strong'] if family=='linear' else ['base','strong','shallow']):
     q=engine.independent(s,fold,family,variant);output_pair(out,s,f'fold{fold}',f'{family}_{variant}',q)
     if variant=='base':output_pair(out,s,f'fold{fold}','A_'+family,q)
     for side,c in [('s','p_s'),('h','p_h')]:
      metric=s['primary_metric'];score=scores(q.y_true,q[c],q.den,s['kind'])[metric]
      cv.append(dict(specification=s['id'],domain=s['domain'],family=family,variant=variant,side=side,fold=fold,metric=metric,loss=score,n=len(q),games=q.game_pk.nunique(),train_max=str(tr.game_date.max()),eval_min=str(va.game_date.min())))
    # Past folds only choose the outer OOF variant: no future tuning in OOF.
    cands=pd.DataFrame(cv);vs=choose(cands,s,family,'s',list(range(1,fold)));vh=choose(cands,s,family,'h',list(range(1,fold)))
    qa=get_pair(out,s,f'fold{fold}',family+'_'+vs);qb=get_pair(out,s,f'fold{fold}',family+'_'+vh);qc=qa.copy();qc.p_h=qb.p_h;qc.M=qc.p_h-qc.p_s;output_pair(out,s,f'fold{fold}','C_'+family,qc)
   output_pair(out,s,f'fold{fold}','D_equal',ensemble(get_pair(out,s,f'fold{fold}','A_linear'),get_pair(out,s,f'fold{fold}','A_hist')))
   if fold>1:
    corr,b=prior_correction(data,s,list(range(1,fold)));base=get_pair(out,s,f'fold{fold}','A_linear');q=fit_correction(engine,s,corr,b,va,base.p_s.to_numpy(),s['id']+f'__B_fold{fold}');output_pair(out,s,f'fold{fold}','B_linear',q)
   write(pd.DataFrame(cv),out/'hyperparameter_search_results.csv')
  selection[s['id']]={family:{side:choose(pd.DataFrame(cv),s,family,side,[1,2,3]) for side in ['s','h']} for family in ['linear','hist']}
  print('CV_COMPLETE',i+1,len(data.specs),s['id'],'new models',engine.newcount,flush=True)
 js(out/'frozen_hyperparameters.json',dict(selection=selection,plan_sha256=data.contract['plan_sha256'],validation_used=False))
 # Validation and training-period sensitivity, after all selections freeze.
 for i,s in enumerate(data.specs):
  tr,va=data.frames(s,'full')
  for family in ['linear','hist']:
   q=engine.independent(s,'full',family);output_pair(out,s,'validation','A_'+family,q)
   # Match existing archived expectations on identical validation keys.
   old=data.reg[data.reg.y.eq(s['y'])&data.reg.h.astype(str).eq(str(s['h']))&data.reg.s.eq(s['s'])&data.reg.history.eq(s['history'])&data.reg.scope.eq(s['scope'])&data.reg.model_family.eq(family)]
   if len(old):
    mm=old.iloc[0];assert sha(mm.path)==mm.pair_sha256
    ids=read(mm.path,usecols=['game_pk']);assert set(ids.game_pk)<=set(va.game_pk)
    preserved=read(mm.path);assert np.array_equal(q[KEY3+['y_true','den']],preserved[KEY3+['y_true','den']]);assert max(np.max(abs(q.p_s-preserved.p_s)),np.max(abs(q.p_h-preserved.p_h)))<1e-9
   fitted={}
   for side,hist in [('s','none'),('h',s['history'])]:
    variant=selection[s['id']][family][side];model=engine.fit(tr,s,hist,family,variant,s['id']+'__full__'+family+'__'+variant+'__'+side,data.reuse_path(s,family,hist,'full') if variant=='base' else None);fitted[side]=model
   output_pair(out,s,'validation','C_'+family,pair_frame(va,predict(fitted['s'],va,s,'none'),predict(fitted['h'],va,s,s['history'])))
   # Training in-sample errors are reported separately, never used as residual labels.
   for method in ['A','C']:
    sidepred=[]
    for side,hist in [('s','none'),('h',s['history'])]:
     variant='base' if method=='A' else selection[s['id']][family][side];model=engine.fit(tr,s,hist,family,variant,s['id']+'__full__'+family+'__'+variant+'__'+side,data.reuse_path(s,family,hist,'full') if variant=='base' else None);sidepred.append(predict(model,tr,s,hist))
    output_pair(out,s,'train_in_sample',method+'_'+family,pair_frame(tr,*sidepred))
  output_pair(out,s,'validation','D_equal',ensemble(get_pair(out,s,'validation','A_linear'),get_pair(out,s,'validation','A_hist')))
  output_pair(out,s,'train_in_sample','D_equal',ensemble(get_pair(out,s,'train_in_sample','A_linear'),get_pair(out,s,'train_in_sample','A_hist')))
  corr,b=prior_correction(data,s,[1,2,3]);base=get_pair(out,s,'validation','A_linear');q=fit_correction(engine,s,corr,b,va,base.p_s.to_numpy(),s['id']+'__B_full');output_pair(out,s,'validation','B_linear',q)
  # Same fitted correction models evaluated in-sample: diagnostic, never training residuals.
  qt=fit_correction(engine,s,corr,b,tr,get_pair(out,s,'train_in_sample','A_linear').p_s.to_numpy(),s['id']+'__B_full');output_pair(out,s,'train_in_sample','B_linear',qt)
  for fold in [1,2,3]:
   tx,_=data.frames(s,fold)
   for family in ['linear','hist']:
    preds={}
    for variant in ['base',selection[s['id']][family]['s'],selection[s['id']][family]['h']]:
     for side,hist in [('s','none'),('h',s['history'])]:
      tag=s['id']+f'__{fold}__'+family+'__'+variant+'__'+side;model=engine.fit(tx,s,hist,family,variant,tag,data.reuse_path(s,family,hist,fold) if variant=='base' else None);preds[(variant,side)]=predict(model,va,s,hist)
    output_pair(out,s,f'window{fold}','A_'+family,pair_frame(va,preds[('base','s')],preds[('base','h')]))
    # Window-specific hyperparameters selected only by earlier fold scores.
    cs=choose(pd.DataFrame(cv),s,family,'s',list(range(1,fold)));ch=choose(pd.DataFrame(cv),s,family,'h',list(range(1,fold)))
    cps=[]
    for v,side,hist in [(cs,'s','none'),(ch,'h',s['history'])]:
     model=engine.fit(tx,s,hist,family,v,s['id']+f'__{fold}__'+family+'__'+v+'__'+side,data.reuse_path(s,family,hist,fold) if v=='base' else None);cps.append(predict(model,va,s,hist))
    output_pair(out,s,f'window{fold}','C_'+family,pair_frame(va,*cps))
   output_pair(out,s,f'window{fold}','D_equal',ensemble(get_pair(out,s,f'window{fold}','A_linear'),get_pair(out,s,f'window{fold}','A_hist')))
   if fold>1:
    corr,b=prior_correction(data,s,list(range(1,fold)));q=fit_correction(engine,s,corr,b,va,get_pair(out,s,f'window{fold}','A_linear').p_s.to_numpy(),s['id']+f'__B_fold{fold}');output_pair(out,s,f'window{fold}','B_linear',q)
  print('VALIDATION_COMPLETE',i+1,len(data.specs),s['id'],flush=True)
 # Prespecified paired game-resampling, same draw for every side/family/method.
 seeds=[]
 for s in [x for x in data.specs if x['role'].startswith('primary') and int(x['h'])==1]:
  tr,va=data.frames(s,'full');games=np.sort(tr.game_pk.unique());ids=tr.game_pk.to_numpy()
  for rep in range(data.contract['training_resamples']):
   seed=data.contract['seed']+rep;draw=np.random.default_rng(seed).choice(games,len(games),replace=True);counts=pd.Series(draw).value_counts();copies=tr.game_pk.map(counts).fillna(0).astype(int);boot=tr.loc[tr.index.repeat(copies)].copy()
   for family in ['linear','hist']:
    for method in ['A','C']:
     preds=[]
     for side,hist in [('s','none'),('h',s['history'])]:
      variant='base' if method=='A' else selection[s['id']][family][side];tag=s['id']+f'__bootstrap{rep}__'+family+'__'+variant+'__'+side;model=engine.fit(boot,s,hist,family,variant,tag);preds.append(predict(model,va,s,hist))
     output_pair(out,s,f'bootstrap{rep}',method+'_'+family,pair_frame(va,*preds))
   output_pair(out,s,f'bootstrap{rep}','D_equal',ensemble(get_pair(out,s,f'bootstrap{rep}','A_linear'),get_pair(out,s,f'bootstrap{rep}','A_hist')))
   seeds.append(dict(specification=s['id'],domain=s['domain'],replicate=rep,seed=seed,drawn_games=len(draw),unique_games=len(set(draw)),n_training_rows=len(boot),same_draw_all_sides=True,draw_sha256=hashlib.sha256(draw.tobytes()).hexdigest(),preprocessing_refitted=True,status='success'))
   write(pd.DataFrame(seeds),out/'training_resampling_registry.csv')
  print('BOOTSTRAP_COMPLETE',s['id'],data.contract['training_resamples'],flush=True)
 models=[json.loads(p.read_text()) for p in (out/'model_meta').glob('*.json')];write(pd.DataFrame(models),out/'model_training_registry.csv')
 js(out/'training_execution.json',dict(wall_seconds=time.monotonic()-start,new_models=int(pd.DataFrame(models).new_fit.sum()),reused_unique_models=pd.DataFrame(models).loc[lambda d:~d.new_fit,'model_path'].nunique(),contract_sha256=sha(out/'analysis_contract.json'),validation_selection=False))
 print('TRAINING_DONE',time.monotonic()-start,flush=True)
