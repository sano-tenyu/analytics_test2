"""K-R2 sealed inputs, fair estimators, and forward residual correction."""
from pathlib import Path
import hashlib,json,time,warnings,resource
import numpy as np
import pandas as pd
import joblib
from scipy.special import expit,logit
from scipy.optimize import minimize
from sklearn.base import clone
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits
from phase_j.data import load_cache
from phase_k.data import attach_targets,restore_now_metadata
from phase_k.modeling import pipeline as k_pipeline,columns as k_columns
from phase_j.modeling import estimator as j_pipeline
from baseline_models.design import KEY,SETS
from phase_j.design import HISTORY as J_HISTORY
from phase_k.evaluation import scores,paired

KEY3=KEY+['pitch_number']

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def read(p,**kw):return pd.read_csv(p,low_memory=False,float_precision='round_trip',**kw)
def write(d,p):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');d.to_csv(tmp,index=False,float_format='%.17g');tmp.replace(p)
def js(p,value):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,ensure_ascii=False,indent=2,default=lambda v:v.item() if hasattr(v,'item') else str(v)))
def bundle(value,p):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);joblib.dump(value,p,compress=1);p.with_suffix(p.suffix+'.sha256').write_text(sha(p))
def checked(p):
 p=Path(p)
 if sha(p)!=p.with_suffix(p.suffix+'.sha256').read_text().strip():raise ValueError('Changed sealed object')
 return joblib.load(p)
def sign(v,tol=1e-12):return np.where(abs(np.asarray(v))<=tol,0,np.sign(v))

def cols(spec,hist):
 return SETS[spec['s']]+J_HISTORY[hist] if spec['scope']=='J_individual_PA' else k_columns(spec['s'],hist)
def pipeline(spec,hist,family,variant='base'):
 model=j_pipeline(spec['s'],hist,family,spec['kind']) if spec['scope']=='J_individual_PA' else k_pipeline(spec['s'],hist,family,spec['kind'])
 est=model['estimator']
 if variant=='strong':
  if family=='hist':est.set_params(l2_regularization=50.)
  elif spec['kind'] in ['binary','ratio']:est.set_params(C=.1)
  else:est.set_params(alpha=10.)
 elif variant=='shallow':est.set_params(max_leaf_nodes=3)
 return model

def outcome(frame,spec):
 h=int(spec['h']);y=spec['y']
 if spec['scope']=='J_individual_PA':
  label=frame[f'J_Y_{y}_{h}'];den=pd.Series(1.,index=frame.index);target=frame[f'J_target_{h}']
 else:
  den=frame[f'K_{y}_{h}_den'];label=frame[f'K_{y}_{h}_num']/den;target=frame[f'K_{y}_{h}_target']
 good=frame.J_anchor.eq(True)&label.notna()&den.gt(0)
 d=frame.loc[good].copy();d['y_true']=label[good];d['den']=den[good];d['target_at_bat_number']=target[good]
 if 'pitch_number' not in d:d['pitch_number']=0
 if d.duplicated(KEY3).any():raise ValueError('Duplicate cohort')
 return d

def predict(model,d,spec,hist):
 with threadpool_limits(limits=4):
  a=model.predict_proba(d[cols(spec,hist)])[:,1] if spec['kind'] in ['binary','ratio'] else model.predict(d[cols(spec,hist)])
 if not np.isfinite(a).all():raise ValueError('Invalid prediction')
 if spec['kind'] in ['binary','ratio'] and ((a<0).any() or (a>1).any()):raise ValueError('Probability outside [0,1]')
 if spec['kind']=='count' and (a<0).any():raise ValueError('Negative count expectation')
 return a

def pair_frame(d,ps,ph):
 q=d[KEY3+['game_date','y_true','den','target_at_bat_number']].reset_index(drop=True).copy();q['p_s']=ps;q['p_h']=ph;q['M']=q.p_h-q.p_s
 assert np.isfinite(q[['y_true','den','p_s','p_h','M']]).all().all() and q.den.gt(0).all()
 return q

class Data:
 def __init__(self,repo,out):
  self.repo=Path(repo);self.out=Path(out);self.k=(self.repo/'output/phase_k_m_indicator_validation_20261216').resolve();self.j=self.k.parent/'phase_j_temporal_intervention_behavior_20261216';self.kr=self.k.parent/'phase_k_r1_diagnostic_review_20261216'
  self.contract=json.loads((self.out/'analysis_contract.json').read_text());self.specs=self.contract['specifications']
  if sha(self.repo/'docs/phase_k_r2_analysis_plan.md')!=self.contract['plan_sha256']:raise ValueError('Plan changed after freeze')
  self.train,self.rawtrain,self.nowtrain=restore_now_metadata(load_cache(self.k/'train_decorated.joblib'))
  self.valid,self.rawvalid,self.nowvalid=restore_now_metadata(load_cache(self.k/'validation_decorated.joblib'))
  self.folds=[]
  for number in [1,2,3]:
   tx,vx=load_cache(self.j/f'J1/prepared_fold{number}.joblib');assert tx.game_date.max()<vx.game_date.min() and not set(tx.game_pk)&set(vx.game_pk)
   self.folds.append((attach_targets(tx,self.train),attach_targets(vx,self.train)))
  tx,vx=load_cache(self.j/'J1/prepared_final.joblib');self.full=(attach_targets(tx,self.train),attach_targets(vx,self.valid))
  splitpath=self.k.parent/'metric_build_20261127/game_split_2026.csv';sp=read(splitpath,usecols=['game_pk','game_date','dataset_split'])
  train=set(sp.loc[sp.dataset_split.eq('train'),'game_pk']);validation=set(sp.loc[sp.dataset_split.eq('validation'),'game_pk']);test=set(sp.game_pk)-train-validation
  assert len(train)==1705 and len(validation)==364 and len(test)==360
  assert set(self.train.game_pk)==train and set(self.valid.game_pk)==validation and not (train&validation or train&test or validation&test)
  self.allowed=train|validation;self.reg=read(self.k/'K_series_registry.csv')
  js(self.out/'data_split_audit.json',dict(split_path=str(splitpath),sha256=sha(splitpath),train_games=sorted(train),validation_games=sorted(validation),protected_final_game_count=len(test),final_game_Y_parsed=0,final_inference_rows=0,train_dates=[str(self.train.game_date.min()),str(self.train.game_date.max())],validation_dates=[str(self.valid.game_date.min()),str(self.valid.game_date.max())],disjoint=True))
  sources={str(p):sha(p) for p in [self.k/'train_decorated.joblib',self.k/'validation_decorated.joblib',self.j/'J1/prepared_final.joblib',*[self.j/f'J1/prepared_fold{i}.joblib' for i in [1,2,3]],splitpath]}
  js(self.out/'sealed_training_inputs.json',sources)
 def frames(self,spec,fold='full'):
  tx,vx=self.full if fold=='full' else self.folds[int(fold)-1]
  if spec['scope']=='NOW':
   a=self.nowtrain[self.nowtrain.game_pk.isin(tx.game_pk)];b=self.nowvalid if fold=='full' else self.nowtrain[self.nowtrain.game_pk.isin(vx.game_pk)]
  else:a,b=tx,vx
  return outcome(a,spec),outcome(b,spec)
 def reuse_path(self,spec,family,hist,fold):
  y,h,s=spec['y'],int(spec['h']),spec['s']
  if fold=='full':
   m=self.reg[self.reg.y.eq(y)&self.reg.h.astype(str).eq(str(h))&self.reg.s.eq(s)&self.reg.history.eq(spec['history'])&self.reg.scope.eq(spec['scope'])&self.reg.model_family.eq(family)]
   if len(m):return Path(m.iloc[0]['model_s_path' if hist=='none' else 'model_h_path'])
   return None
  if spec['scope']=='J_individual_PA':path=self.j/f'J1/cv/{fold}_{y}_h{h}_{s}_{hist}_{family}.joblib'
  else:path=self.k/('models_cv_now' if spec['scope']=='NOW' else 'models_cv')/f'{fold}_{y}_h{h}_{s}_{hist}_{family}.joblib'
  return path if path.is_file() else None

class Engine:
 def __init__(self,data):self.data=data;self.out=data.out;self.newcount=sum(json.loads(p.read_text()).get('new_fit',False) for p in (self.out/'model_meta').glob('*.json'))
 def fit(self,tr,spec,hist,family,variant,tag,allow_reuse=None):
  path=self.out/'models'/(tag+'.joblib');meta=self.out/'model_meta'/(tag+'.json')
  if meta.exists():
   info=json.loads(meta.read_text());return checked(path) if info['new_fit'] else joblib.load(info['model_path'])
  if self.newcount>=self.data.contract['max_new_estimators']:raise RuntimeError('Predeclared fit budget exceeded')
  start=time.monotonic();new=allow_reuse is None or not allow_reuse.is_file()
  caught=[]
  if not new:model=joblib.load(allow_reuse)
  else:
   model=pipeline(spec,hist,family,variant)
   with warnings.catch_warnings(record=True) as caught,threadpool_limits(limits=4):
    warnings.simplefilter('always')
    if spec['kind']=='ratio':
     x=pd.concat([tr[cols(spec,hist)],tr[cols(spec,hist)]],ignore_index=True);w=np.r_[tr.y_true*tr.den,(1-tr.y_true)*tr.den];yy=np.repeat([1,0],len(tr));model.fit(x,yy,estimator__sample_weight=w)
    else:model.fit(tr[cols(spec,hist)],tr.y_true,estimator__sample_weight=tr.den)
   bundle(model,path);self.newcount+=1
  js(meta,dict(tag=tag,specification=spec['id'],family=family,history=hist,variant=variant,new_fit=new,model_path=str(path if new else allow_reuse),sha256=sha(path if new else allow_reuse),n_train=len(tr),train_games=tr.game_pk.nunique(),train_min=str(tr.game_date.min()),train_max=str(tr.game_date.max()),train_keys_sha=hashlib.sha256(tr[KEY3].to_numpy().tobytes()).hexdigest(),fit_seconds=time.monotonic()-start,warnings=[str(z.message) for z in caught],maxrss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
  return model
 def independent(self,spec,fold,family,variant='base',training_override=None,tag_extra=''):
  tr,va=self.data.frames(spec,fold)
  if training_override is not None:tr=training_override
  ps=[]
  tag=f"{spec['id']}__{fold}__{family}__{variant}{tag_extra}"
  for side,hist in [('s','none'),('h',spec['history'])]:
   reuse=self.data.reuse_path(spec,family,hist,fold) if variant=='base' and training_override is None else None
   model=self.fit(tr,spec,hist,family,variant,tag+'__'+side,reuse);ps.append(predict(model,va,spec,hist))
  return pair_frame(va,*ps)

class OffsetCorrection:
 """Linear regularized offset GLM; shared baseline remains on expectation scale."""
 def __init__(self,pre,kind):self.pre=pre;self.kind=kind
 def fit(self,x,y,w,base):
  z=self.pre.fit_transform(x);z=np.c_[np.ones(len(z)),z];w=np.asarray(w,float);w=w/w.sum();y=np.asarray(y,float)
  if self.kind in ['binary','ratio']:
   if (np.asarray(base)<=0).any() or (np.asarray(base)>=1).any():raise ValueError('Invalid offset probability; no clipping fallback')
   offset=logit(base)
  elif self.kind=='count':
   if (np.asarray(base)<=0).any():raise ValueError('Nonpositive Poisson offset')
   offset=np.log(base)
  else:
   self.reg=Ridge(alpha=1.);self.reg.fit(z,y-base,sample_weight=w*len(w));self.opt_success=True;return self
  def objective(coef):
   eta=offset+z@coef
   if self.kind in ['binary','ratio']:mu=expit(eta);loss=np.logaddexp(0,eta)-y*eta
   else:mu=np.exp(eta);loss=mu-y*eta
   penalty=.001*coef.copy();penalty[0]=0
   return float(w@loss+.5*np.dot(coef,penalty)),z.T@(w*(mu-y))+penalty
  result=minimize(objective,np.zeros(z.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':400,'ftol':1e-12,'gtol':1e-7})
  self.coef=result.x;self.opt_success=bool(result.success);self.message=str(result.message)
  if not result.success:raise RuntimeError('Offset optimizer failed: '+self.message)
  return self
 def predict(self,x,base):
  z=self.pre.transform(x);z=np.c_[np.ones(len(z)),z]
  if self.kind in ['binary','ratio']:p=expit(logit(base)+z@self.coef)
  elif self.kind=='count':p=np.exp(np.log(base)+z@self.coef)
  else:p=base+self.reg.predict(z)
  if not np.isfinite(p).all():raise ValueError('Invalid offset output')
  return p

def fit_correction(engine,spec,train_corr,base_oof,va,base_eval,tag):
 ps=[]
 for side,hist in [('s','none'),('h',spec['history'])]:
  path=engine.out/'models'/(tag+'__'+side+'.joblib');meta=engine.out/'model_meta'/(tag+'__'+side+'.json');start=time.monotonic()
  if meta.exists():model=checked(path)
  else:
   model=OffsetCorrection(clone(pipeline(spec,hist,'linear')['preprocessing']),spec['kind'])
   with threadpool_limits(limits=4):model.fit(train_corr[cols(spec,hist)],train_corr.y_true,train_corr.den,base_oof)
   bundle(model,path);engine.newcount+=1
   js(meta,dict(tag=tag+'__'+side,specification=spec['id'],family='offset_linear',history=hist,new_fit=True,model_path=str(path),sha256=sha(path),n_train=len(train_corr),train_games=train_corr.game_pk.nunique(),train_min=str(train_corr.game_date.min()),train_max=str(train_corr.game_date.max()),fit_seconds=time.monotonic()-start,OOF_residual_only=True,optimizer_success=model.opt_success,maxrss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
  with threadpool_limits(limits=4):ps.append(model.predict(va[cols(spec,hist)],base_eval))
 return pair_frame(va,*ps)
