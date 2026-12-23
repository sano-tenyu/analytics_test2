import hashlib,json,sys
from pathlib import Path
import pandas as pd,numpy as np
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache
from phase_k_r2.core import outcome,predict
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');OUT=R/'12_model_reassessment/v3';A=R/'13_final_audit'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 checks=[]
 def check(name,ok,detail=''):checks.append(dict(check=name,passed=bool(ok),detail=str(detail)))
 allowed=pd.read_csv(R/'02_venue_repair/venue_reconstructed.csv')
 validation=set(allowed.loc[allowed.dataset_split.eq('validation'),'game_pk'])
 for p in list((OUT/'models').glob('*.joblib'))+list((OUT/'affected_existing_series').glob('*.joblib')):
  check('model seal '+p.name,sha(p)==p.with_suffix('.joblib.sha256').read_text().strip())
 for p in list((OUT/'predictions').glob('*.csv.gz'))+list((OUT/'affected_existing_series').glob('*.csv.gz')):
  q=pd.read_csv(p,float_precision='round_trip')
  if not {'p_s','p_h','M','game_pk','at_bat_number','pitch_number'}.issubset(q.columns):continue
  check('pair '+p.name,set(q.game_pk)<=validation and not q.duplicated(['game_pk','at_bat_number','pitch_number']).any() and np.allclose(q.M,q.p_h-q.p_s,atol=1e-12,rtol=0),len(q))
 # Replay two corrected NOW pairs from saved models and final v3 inputs.
 _,_,v=load_cache(R/'07_shy_reconstruction/v3/validation_reconstructed.joblib')
 specs=pd.read_csv('output/phase_k_r2_estimation_review_20261218/representative_specifications.csv')
 for s in specs.loc[specs.scope.eq('NOW')].to_dict('records'):
  d=outcome(v,s)
  for family in ['linear','hist']:
   q=pd.read_csv(OUT/'predictions'/f"{s['id']}__A_{family}.csv.gz",float_precision='round_trip')
   for side,hist in [('s','none'),('h',s['history'])]:
    model=load_cache(OUT/'models'/f"{s['id']}__full__{family}__base__{side}.joblib")
    result=predict(model,d,s,hist)
    check(f"replay {s['id']} {family} {side}",np.allclose(result,q['p_'+side],atol=1e-10,rtol=0),float(np.max(np.abs(result-q['p_'+side]))))
 f=pd.DataFrame(checks);f.to_csv(A/'final_model_checks.csv',index=False)
 check_count=len(f);fails=int((~f.passed).sum())
 (A/'final_model_audit.json').write_text(json.dumps({'checks':check_count,'failures':fails,'final_eval_content_reads':0},indent=2))
 print(check_count,fails)
 assert fails==0
if __name__=='__main__':main()
