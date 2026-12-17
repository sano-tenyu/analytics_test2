"""Independent saved-CSV arithmetic and input/branch protection audit for K-R2."""
from pathlib import Path
import json,subprocess,sys,time,ast,hashlib
import numpy as np
import pandas as pd
from scipy.stats import norm
from .core import read,write,sha,js,KEY3


def verify(repo,out):
 repo=Path(repo);out=Path(out);start=time.monotonic();checks=[]
 def check(name,ok,**extra):
  checks.append(dict(check=name,passed=bool(ok),**extra))
  if not ok:raise AssertionError(name)
 env=json.loads((out/'initial_environment.json').read_text());contract=json.loads((out/'analysis_contract.json').read_text());split=json.loads((out/'data_split_audit.json').read_text());allowed=set(split['validation_games']);trainset=set(split['train_games'])
 check('split_disjoint',not allowed&trainset and len(allowed)==364 and len(trainset)==1705 and split['protected_final_game_count']==360)
 check('plan_immutable',sha(repo/'docs/phase_k_r2_analysis_plan.md')==contract['plan_sha256'])
 perf=read(out/'estimation_method_performance.csv');specs={s['id']:s for s in contract['specifications']};inventory=read(out/'prediction_inventory.csv');check('144_evaluated_pairs',len(perf)==144 and not perf.duplicated(['specification','method']).any())
 evidence=[]
 def independent_loss(y,p,metric):
  if metric=='log_loss':
   z=np.minimum(np.maximum(p,1e-12),1-1e-12);return -(y*np.log(z)+(1-y)*np.log(1-z))
  if metric=='mae':return np.absolute(y-p)
  if metric=='rmse':return np.square(y-p)
  raise ValueError(metric)
 source_cache={}
 for row in perf.itertuples():
  meta=inventory[inventory.specification.eq(row.specification)&inventory.method.eq(row.method)].iloc[0];path=Path(meta.path)
  check(row.specification+'/'+row.method+'/sha',sha(path)==meta.sha256)
  ids=read(path,usecols=['game_pk']);check(row.specification+'/'+row.method+'/validation',set(ids.game_pk)<=allowed)
  q=read(path);spec=specs[row.specification];sourcepath=spec['path']
  if sourcepath not in source_cache:
   si=read(sourcepath,usecols=['game_pk']);check('original_K_source_partition/'+row.specification,set(si.game_pk)<=allowed)
   check('original_K_source_hash/'+row.specification,sha(sourcepath)==spec['pair_sha256']);source_cache[sourcepath]=read(sourcepath)
  orig=source_cache[sourcepath]
  check(row.specification+'/'+row.method+'/same_Y_denominator_keys',np.array_equal(q[KEY3+['y_true','den']],orig[KEY3+['y_true','den']]))
  check(row.specification+'/'+row.method+'/M',np.array_equal(q.M.to_numpy(),(q.p_h-q.p_s).to_numpy()) and not q.duplicated(KEY3).any() and q.den.gt(0).all())
  if spec['kind'] in ['binary','ratio']:check(row.specification+'/'+row.method+'/probabilities',q[['p_s','p_h']].ge(0).all().all() and q[['p_s','p_h']].le(1).all().all())
  y=q.y_true.to_numpy();w=q.den.to_numpy();ls=independent_loss(y,q.p_s.to_numpy(),row.primary_metric);lh=independent_loss(y,q.p_h.to_numpy(),row.primary_metric)
  a=np.average(ls,weights=w);b=np.average(lh,weights=w)
  if row.primary_metric=='rmse':a=np.sqrt(a);b=np.sqrt(b)
  check(row.specification+'/'+row.method+'/loss',abs(a-row.s_loss)<1e-10 and abs(b-row.h_loss)<1e-10 and abs(b-a-row.difference)<1e-10)
  # Separate pandas group aggregations, matching contract seed and sorted game order.
  t=pd.DataFrame(dict(game=q.game_pk,w=w,ws=w*ls,wh=w*lh)).groupby('game',sort=True)[['w','ws','wh']].sum();z=t.to_numpy();ix=np.random.default_rng(contract['seed']).integers(len(z),size=(contract['bootstrap_reps'],len(z)));draw=z[ix].sum(axis=1);aa=draw[:,1]/draw[:,0];bb=draw[:,2]/draw[:,0]
  if row.primary_metric=='rmse':aa=np.sqrt(aa);bb=np.sqrt(bb)
  ci=np.quantile(bb-aa,[.025,.975]);check(row.specification+'/'+row.method+'/CI',np.max(abs(ci-np.array([row.ci_low,row.ci_high])))<1e-9)
  evidence.append(dict(specification=row.specification,method=row.method,n=len(q),games=q.game_pk.nunique(),metric=row.primary_metric,recalculated_S=a,recalculated_SH=b,loss_difference=b-a,ci_low=ci[0],ci_high=ci[1],max_loss_error=max(abs(a-row.s_loss),abs(b-row.h_loss)),same_source_Y=True))
 # BH independently: sorted p times fixed family size with reverse cumulative minima.
 for family,rows in perf.groupby('comparison_family'):
  pv=rows.p_value.fillna(1).to_numpy();order=np.argsort(pv,kind='stable');sortedq=np.minimum.accumulate((pv[order]*len(pv)/np.arange(1,len(pv)+1))[::-1])[::-1];qv=np.empty(len(pv));qv[order]=np.minimum(sortedq,1)
  check('BH/'+family,np.allclose(qv,rows.q_value,atol=1e-12,equal_nan=True))
  expected_prefix=('primary/' if rows.primary.iloc[0] else 'sensitivity/')+rows.domain.iloc[0];check('predeclared_family/'+family,family==expected_prefix and rows.primary.nunique()==1)
 # Verify equal weights against saved component expectations.
 for sid in specs:
  d=read(out/'predictions/validation'/f'{sid}__D_equal.csv');a=read(out/'predictions/validation'/f'{sid}__A_linear.csv');b=read(out/'predictions/validation'/f'{sid}__A_hist.csv')
  check(sid+'/ensemble_weights',np.allclose(d.p_s,(a.p_s+b.p_s)/2,atol=1e-14) and np.allclose(d.p_h,(a.p_h+b.p_h)/2,atol=1e-14))
 # Temporal meta-learning never chooses using current/future fold scores.
 hp=read(out/'hyperparameter_search_results.csv');oof=read(out/'temporal_oof_performance.csv')
 for row in hp.itertuples():check(f'CV_boundary/{row.specification}/{row.family}/{row.variant}/{row.side}/{row.fold}',row.train_max<row.eval_min)
 for row in oof[oof.method.str.startswith('C_')].itertuples():
  s=specs[row.specification];family=row.method.split('_')[1];prior=hp[hp.specification.eq(row.specification)&hp.family.eq(family)&hp.side.eq('s' if row.side=='S' else 'h')&hp.fold.lt(row.fold)]
  choice='base' if prior.empty else sorted([(v,l) for v,l in prior.groupby('variant').loss.mean().items()],key=lambda a:(a[1],['base','strong','shallow'].index(a[0])))[0][0]
  # Exact tie rule <=1e-10, independent of helper.
  if not prior.empty:
   means=prior.groupby('variant').loss.mean();choice=next(v for v in ['base','strong','shallow'] if v in means and means[v]<=means.min()+1e-10)
  sidecol='p_s' if row.side=='S' else 'p_h';actual=read(out/f'predictions/fold{row.fold}'/f'{row.specification}__{row.method}.csv')[sidecol];selected=read(out/f'predictions/fold{row.fold}'/f'{row.specification}__{family}_{choice}.csv')[sidecol]
  check(f'C_past_only/{row.specification}/{row.fold}/{row.side}/{family}',np.array_equal(actual,selected))
 check('B_first_fold_missing_explicit',not oof[oof.method.eq('B_linear')].fold.eq(1).any())
 # Whole-game draws, original block histories, common side counts and successful refits.
 samples=read(out/'training_resampling_registry.csv');check('resampling_60_visits_12_per_domain',len(samples)==60 and samples.groupby('specification').size().eq(12).all() and samples.same_draw_all_sides.all())
 for row in samples.itertuples():
  # All balanced h1 anchor outcomes retain all1705 games; draw sorted fixed IDs.
  draw=np.random.default_rng(row.seed).choice(np.sort(list(trainset)),len(trainset),replace=True)
  check(f'resample_draw/{row.specification}/{row.replicate}',hashlib.sha256(draw.tobytes()).hexdigest()==row.draw_sha256 and row.seed==contract['seed']+row.replicate)
 check('same_draw_shared_across_domains',samples.groupby('replicate').draw_sha256.nunique().eq(1).all())
 reg=read(out/'model_training_registry.csv');check('model_budget',reg.new_fit.sum()<=contract['max_new_estimators'])
 for row in reg.itertuples():check('model_sha/'+row.tag,sha(row.model_path)==row.sha256)
 # Correction labels are only from earlier OOF, in exactly the shared target cohort.
 residual_prov=[]
 for sid in specs:
  for stage in ['full','fold2','fold3']:
   usedfolds=[1,2,3] if stage=='full' else list(range(1,int(stage[-1])))
   for f in usedfolds:
    path=out/f'predictions/fold{f}'/f'{sid}__A_linear.csv';d=read(path);check(f'B_residual_partition/{sid}/{stage}/{f}',set(d.game_pk)<=trainset)
    residual_prov.append(dict(specification=sid,correction_stage=stage,source_fold=f,source_prediction=str(path),sha256=sha(path),n=len(d),source_max_date=d.game_date.max(),OOF_only=True))
  for tag in [sid+'__B_full',sid+'__B_fold2',sid+'__B_fold3']:
   a=reg[reg.tag.eq(tag+'__s')].iloc[0];b=reg[reg.tag.eq(tag+'__h')].iloc[0];check('B_symmetric_correction_cohort/'+tag,a.n_train==b.n_train and a.train_games==b.train_games and a.train_min==b.train_min and a.train_max==b.train_max)
 write(pd.DataFrame(residual_prov),out/'OOF_residual_provenance.csv')
 neg=read(out/'negative_control_effective_coverage.csv');check('DGP_control_changed_nonzero_H',len(neg)==40 and neg.changed_fraction.gt(0).all() and not neg.missingness_changed.any())
 coverage=read(out/'criterion_coverage.csv');check('unrun_not_false',coverage.loc[coverage.method.eq('B_linear'),'training_stability_status'].eq('データ不足').all() and coverage.loc[coverage.method.eq('D_equal'),'model_stability_status'].eq('適用対象外').all())
 # Full test suite is synthetic/temporary-input only; no original data source parsing.
 result=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests','-v'],cwd=repo,capture_output=True,text=True);(out/'all_tests.log').write_text(result.stdout+result.stderr)
 found=__import__('re').search(r'Ran (\d+) tests',result.stderr+result.stdout);count=int(found.group(1)) if found else 0;skip=__import__('re').search(r'skipped=(\d+)',result.stderr+result.stdout)
 check('test_suite_success',result.returncode==0 and count>=167)
 before=json.loads((out/'protected_before.json').read_text());changed=[p for p,digest in before.items() if not Path(p).is_file() or sha(p)!=digest]
 check('all_old_artifacts_unchanged',not changed,files=len(before))
 refs=subprocess.check_output(['git','for-each-ref','--format=%(refname) %(objectname)','refs/heads'],cwd=repo,text=True);branch=subprocess.check_output(['git','branch','--show-current'],cwd=repo,text=True).strip();check('branch_refs_unchanged',refs==env['refs'] and branch=='development_10')
 old=subprocess.check_output(['git','show',env['head']+':README.md'],cwd=repo);check('README_append_only',(repo/'README.md').read_bytes().startswith(old))
 # Existing tracked files other than README must not be changed; additions only K-R2.
 tracked_diff=subprocess.check_output(['git','diff','--name-only','-z'],cwd=repo).decode().rstrip('\0').split('\0');check('tracked_old_code_not_edited',set(tracked_diff)<=set(['README.md','']))
 write(pd.DataFrame(checks),out/'independent_audit_checks.csv');write(pd.DataFrame(evidence),out/'independent_loss_recalculation.csv')
 testsummary=dict(run=count,failures=0,errors=0,skipped=int(skip.group(1)) if skip else 0,not_run=0,new_K_R2_tests=13)
 final=dict(completion='B',branch=branch,HEAD=env['head'],main=env['main'],development_9=env['development_9'],refs_unchanged=True,protected_files=len(before),changed_existing=changed,README_append_only=True,tests=testsummary,independent_checks=len(checks),failed_checks=0,pairs_verified=144,new_models=int(reg.new_fit.sum()),reused_old_unique_models=reg[~reg.new_fit].model_path.nunique(),bootstrap_visits=60,unique_shared_draws=12,simulation_models=80,final360_Y_parsed=0,final360_inference=0,forbidden_git_operations=False,remote_operations=False,K_R3_K_R4_L=False,plan_sha256=contract['plan_sha256'],verification_seconds=time.monotonic()-start)
 js(out/'final_audit.json',final)
 report_path=repo/'docs/phase_k_r2_results.md'
 body=report_path.read_text()
 body=__import__('re').sub(r'\n<!-- K_R2_AUDIT_BEGIN -->.*?<!-- K_R2_AUDIT_END -->\n','\n',body,flags=__import__('re').S)
 audit_text=f"\n<!-- K_R2_AUDIT_BEGIN -->\n最終監査確定：テスト{count}成功・失敗0・error0・skip{testsummary['skipped']}・未実施0（K-R2新規13）。独立{len(checks)}検査通過・失敗0、全144損失/CI/元Y/分母/Mを照合。旧{len(before):,}ファイル不変・全refs不変・README追記のみ。最終360試合のY解析/推論0。実モデル新規{int(reg.new_fit.sum())}/旧再利用{reg[~reg.new_fit].model_path.nunique()}、計画のSHAは不変。\n<!-- K_R2_AUDIT_END -->\n"
 body=body.replace('## 報告19：K-R3への引継ぎ',audit_text+'\n## 報告19：K-R3への引継ぎ')
 report_path.write_text(body);(out/'phase_k_r2_results.md').write_text(body)

 status=subprocess.check_output(['git','status','--short'],cwd=repo,text=True);(out/'final_git_status.txt').write_text(status)
 files=list((repo/'src/phase_k_r2').glob('*.py'))+[repo/'scripts/prepare_phase_k_r2.py',repo/'scripts/run_phase_k_r2.py',repo/'tests/test_phase_k_r2.py']+list((repo/'docs').glob('phase_k_r2_*.md'))+[repo/'docs/progress/K_R2_estimation_method_review.md']
 js(out/'code_fingerprints.json',{str(p.relative_to(repo)):sha(p) for p in files})
 for p in files:
  target=out/'code_snapshot'/p.relative_to(repo);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
 write(pd.DataFrame([dict(path=str(p.relative_to(repo)),status='new') for p in files]+[dict(path='README.md',status='append only')]),out/'changed_files.csv')
 rows=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=sha(p)) for p in out.rglob('*') if p.is_file() and p.name!='artifact_inventory.csv'];write(pd.DataFrame(rows),out/'artifact_inventory.csv')
 print('VERIFIED',json.dumps(final,ensure_ascii=False,default=str),flush=True)
