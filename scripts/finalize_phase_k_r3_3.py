"""Finalize frozen comparison families, figures, and auditable result registry."""
from pathlib import Path
import json,subprocess,re,hashlib
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import run_phase_k_r3_3 as m
O=m.OUT
def save(d,n):pd.DataFrame(d).to_csv(O/n,index=False)
def table(d):return '\n'.join(['| '+' | '.join(map(str,d.columns))+' |','| '+' | '.join(['---']*len(d.columns))+' |']+['| '+' | '.join(str(x).replace('|',' / ') for x in row)+' |' for row in d.itertuples(index=False,name=None)])
def md(path,content):Path(path).write_text(content+'\n')
def main():
 primary_ids=['P01','P02','P03','P04','P05','P06-B','P07','P08','P09','P10-A','P10-B','P11','P12']
 r=pd.read_csv(O/'hypothesis_adjusted_results.csv')
 p10=pd.read_csv(O/'P10_adjusted_results.csv');r=r.loc[~r.id.isin(p10.id)]
 r=pd.concat([r,p10],ignore_index=True)
 r['family']=np.where(r.id.isin(primary_ids),'primary_13','P06_secondary')
 r['q_value']=r.groupby('family').p_value.transform(m.bh)
 r['classification']=np.where(r.status.ne('estimated'),'検証不能',np.where(r.q_value.lt(.05),np.where(r.id.eq('P01')&r.effect.lt(0),'逆方向の関連','探索的支持'),'支持未確認'))
 r['group_order']=r.id.map({id:k for k,id in enumerate([*primary_ids,'P06-A','P06-C'])});r=r.sort_values('group_order').drop(columns='group_order')
 save(r,'hypothesis_final_status.csv');save(r[['id','family','p_value','q_value','classification']],'hypothesis_multiple_testing.csv')
 supp=pd.read_csv(O/'P11_continuous_adjusted.csv');supp['q_value']=m.bh(supp.p_value) if 'p_value' in supp else np.nan;save(supp,'P11_continuous_final.csv')
 pr=pd.read_csv(O/'prediction_loss_comparison.csv');b=pd.read_csv(O/'method_B_results.csv');b['family']='offset';b['horizon']='main';b['kind']='binary'
 p10p=pd.read_csv(O/'P10_prediction_results.csv');p11=pd.read_csv(O/'P11_four_model_continuous.csv');p11['horizon']='main_supplement';p11['y']='score';p11['kind']='binary'
 dom=pd.read_csv(O/'domain_secondary_model_results.csv');dom['horizon']='domain_supplement';dom['family']='secondary'
 pr=pd.concat([pr,b,p10p,p11,dom],ignore_index=True)
 pr['comparison_family']=np.where(pr.horizon.str.startswith('h'),'fixed_individual',np.where(pr.horizon.eq('main')&pr.id.isin(primary_ids)&pr.method.isin(['A','A_retrospective'])&pr.family.eq('linear'),'primary_model',np.where(pr.horizon.eq('main'),'method_sensitivity',pr.horizon)))
 pr['q_value']=pr.groupby('comparison_family').p_value.transform(m.bh)
 pr['decision']=np.where(pr.q_value.lt(.05)&pr.ci_high.lt(0),'improved',np.where(pr.q_value.lt(.05)&pr.ci_low.gt(0),'worse','unconfirmed'))
 save(pr,'prediction_loss_comparison_final.csv')
 h=pd.read_csv(O/'fixed_origin_detailed_results.csv');h['q_value']=h.groupby('estimand').p_value.transform(m.bh);h['decision']=np.where(h.q_value.lt(.05)&h.ci_high.lt(0),'improved',np.where(h.q_value.lt(.05)&h.ci_low.gt(0),'worse','unconfirmed'));save(h,'horizon_specific_results.csv')
 c=pd.read_csv(O/'common_cohort_persistence.csv');c['q_value']=c.groupby('estimand').p_value.transform(m.bh);save(c,'common_cohort_persistence_final.csv')
 # Merge point estimates with retrospective and offset IDs; keep estimands separate.
 points=[pd.read_csv(O/'momentum_estimates.csv.gz',low_memory=False)]
 for file in ['P10_momentum_estimates.csv.gz','method_B_momentum.csv.gz','P11_continuous_momentum.csv.gz']:
  if (O/file).exists():
   x=pd.read_csv(O/file,low_memory=False)
   if file.startswith('P11'):x['id']='P11_continuous';x['y_name']='score'
   if file.startswith('method_B'):x['method']='B_offset';x['family']='offset';x['y_name']=x.id.map({'P01':'score','P04':'first_swing','P05':'reach','P06-B':'lead_maintained','P07':'zero'})
   x['horizon']='main';points.append(x)
 p=pd.concat(points,ignore_index=True)
 # D equal-weight M points from already paired A predictions.
 aa=p.loc[p.method.eq('A')&p.family.eq('linear')].copy();bb=p.loc[p.method.eq('A')&p.family.eq('hist'),['id','origin_id','prediction_S','prediction_SH']];z=aa.merge(bb,on=['id','origin_id'],suffixes=('','_hist'),validate='one_to_one')
 z['prediction_S']=(z.prediction_S+z.prediction_S_hist)/2;z['prediction_SH']=(z.prediction_SH+z.prediction_SH_hist)/2;z['M']=z.prediction_SH-z.prediction_S;z['method']='D_equal';z['family']='ensemble';p=pd.concat([p,z.drop(columns=['prediction_S_hist','prediction_SH_hist'])],ignore_index=True)
 p.to_csv(O/'momentum_estimates_final.csv.gz',index=False)
 dist=p.groupby(['id','method','family']).M.agg(n='size',mean='mean',median='median',sd='std',minimum='min',maximum='max',q025=lambda x:x.quantile(.025),q975=lambda x:x.quantile(.975),mean_abs=lambda x:x.abs().mean(),positive=lambda x:x.gt(0).mean(),negative=lambda x:x.lt(0).mean()).reset_index();save(dist,'momentum_distribution_final.csv')
 st=pd.concat([pd.read_csv(O/'momentum_model_stability.csv'),pd.read_csv(O/'P10_momentum_stability.csv')]);st['existing_gate']=np.where(st.sign_agreement.ge(.8)&st.spearman.ge(.5),'pass','not_passed');save(st,'momentum_model_stability_final.csv')
 # Model registry including new P10/P11 artifacts; sealed hashes for nonregistry supplemental models.
 models=[]
 for file in (O/'models').glob('*.joblib'):models.append(dict(path=file.name,sha256=m.sha(file)))
 save(models,'model_artifact_manifest.csv')
 cal=pd.concat([pd.read_csv(O/'prediction_performance.csv'),pd.read_csv(O/'P10_prediction_performance.csv')],ignore_index=True);save(cal,'prediction_performance_final.csv')
 # Calibration bins for each saved primary point series; unweighted unit-level unless P10-B ratio.
 calrows=[]
 for keys,d in p.groupby(['id','method','family','y_name']):
  if keys[-1]=='runs':continue
  if not d.Y.between(0,1).all():continue
  for side in ['prediction_S','prediction_SH']:
   g=d.assign(bin=(d[side].clip(0,1)*10).astype(int).clip(upper=9)).groupby('bin')
   for bn,z0 in g:calrows.append(dict(id=keys[0],method=keys[1],family=keys[2],Y=keys[3],model=side,bin=bn,n=len(z0),predicted=z0[side].mean(),observed=z0.Y.mean()))
 save(calrows,'prediction_calibration.csv')
 # Missingness/feature dependency, explicit cohorts and exclusion counts.
 misses=[];counts=[]
 reg=pd.read_csv(O/'model_registry.csv')
 for path in sorted(O.glob('cohort_*.csv.gz')):
  id=path.name.removeprefix('cohort_').removesuffix('.csv.gz');d=pd.read_csv(path,low_memory=False)
  y=m.SPECS[id][2];cols=set(m.S+m.SPECS[id][4]+[y])
  for row in reg.loc[reg.id.eq(id),'features']:cols.update(row.split('|'))
  for split,x in d.groupby('dataset_split'):
   counts.append(dict(id=id,split=split,eligible=len(x),Y_observed=int(x[y].notna().sum()),Y_missing=int(x[y].isna().sum()),common_support_observed=int((x.in_support&x[y].notna()).sum()),support_excluded=int((~x.in_support&x[y].notna()).sum())))
   for col in sorted(cols&set(x.columns)):misses.append(dict(id=id,split=split,column=col,n=len(x),missing=int(x[col].isna().sum()),missing_rate=x[col].isna().mean()))
 save(counts,'cohort_counts.csv');save(misses,'missingness_audit.csv')
 features=[]
 for id,(unit,ex,y,elig,hc) in m.SPECS.items():
  for c0 in m.S:features.append((id,c0,'S','known at origin or strictly previous dates'))
  for c0 in hc:features.append((id,c0,'H','completed before origin'))
  features.append((id,y,'Y','observed after origin'))
 save(pd.DataFrame(features,columns=['id','variable','role','availability']),'feature_registry.csv')
 p6=pd.read_csv(O/'cohort_P06-B.csv.gz',low_memory=False)
 save(p6.groupby(['dataset_split','attack_category']).agg(n=('origin_id','size'),maintained=('lead_maintained','sum'),support=('in_support','sum')).reset_index(),'p06_offense_history_groups.csv')
 save(p6.groupby(['dataset_split','intervening_status']).size().reset_index(name='n'),'p06_intervening_defense_audit.csv')
 save(pr.loc[pr.id.str.startswith('P06')&pr.horizon.eq('main')],'p06_four_model_comparison.csv')
 # Independent historical model conclusion comparator, no old data rerun.
 old=pd.read_csv(m.OLD/'12_model_reassessment/v3/R2_original_families_reassessment.csv')
 q=old.loc[old.stage.eq('after')&old.primary].groupby(['domain','conclusion']).size().reset_index(name='n');save(q,'previous_R2_primary_results.csv')
 domain=pd.DataFrame([('score','P01/P02/P03/P06/P07/P08/P11/P12','evaluated with stated conditions'),('reach','P05','evaluated'),('strikeout','P05/P06-B secondary','evaluated'),('batter behavior','P04/P10-A','evaluated; P10 retrospective'),('pitcher behavior','P10-B and secondary','limited retrospective support'),('decision','eligible choice set unavailable','descriptive only')],columns=['domain','analysis','status']);save(domain,'domain_summary.csv')
 # Graphs from actual estimates.
 figdir=O/'figures';figdir.mkdir(exist_ok=True)
 def plot_effect():
  q=r.loc[r.status.eq('estimated')&r.family.eq('primary_13')].copy();q=q.iloc[::-1]
  fig,ax=plt.subplots(figsize=(9,5));ax.errorbar(q.effect,range(len(q)),xerr=[q.effect-q.ci_low,q.ci_high-q.effect],fmt='o',color='#12617d',capsize=3);ax.axvline(0,color='0.5');ax.set_yticks(range(len(q)),q.id);ax.set_xlabel('Adjusted difference (probability / LI slope / rate)');ax.set_title('Primary exploratory association, 95% cluster intervals');fig.tight_layout();fig.savefig(figdir/'primary_association.png',dpi=160);plt.close(fig)
 plot_effect()
 q=pr.loc[pr.comparison_family.eq('primary_model')].copy()
 fig,ax=plt.subplots(figsize=(9,5));ax.errorbar(q.difference,range(len(q)),xerr=[q.difference-q.ci_low,q.ci_high-q.difference],fmt='o',color='#9b4938',capsize=3);ax.axvline(0,color='0.5');ax.set_yticks(range(len(q)),q.id);ax.set_xlabel('Loss(S+H) - Loss(S)');ax.set_title('Held-out paired loss, 300 cluster bootstrap');fig.tight_layout();fig.savefig(figdir/'primary_prediction_loss.png',dpi=160);plt.close(fig)
 fig,ax=plt.subplots(figsize=(8,4))
 for id in ['P01','P04','P05','P06-B','P07']:
  g=h.loc[h.id.eq(id)&h.estimand.eq('individual_existing')].sort_values('h')
  ax.plot(g.h,g.difference,marker='o',label=id)
 ax.axhline(0,color='0.5');ax.set_xlabel('Fixed origin horizon');ax.set_ylabel('Paired loss difference');ax.legend();fig.tight_layout();fig.savefig(figdir/'fixed_origin_horizon.png',dpi=160);plt.close(fig)
 x=pd.read_csv(O/'training_bootstrap_P06_B.csv');fig,ax=plt.subplots(figsize=(8,4));ax.hist(x.loss_difference,bins=15,color='#176f6b');ax.axvline(0,color='0.4');ax.set_xlabel('Loss difference on validation');ax.set_ylabel('Training game bootstrap repetitions');fig.tight_layout();fig.savefig(figdir/'P06_training_bootstrap.png',dpi=160);plt.close(fig)
 print(r[['id','effect','q_value','classification']].to_string(index=False))
 print('primary prediction',q[['id','difference','q_value','decision']].to_string(index=False))
if __name__=='__main__':main()
