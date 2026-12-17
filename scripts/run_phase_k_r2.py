"""Run isolated K-R2 stages; never writes old phase outputs."""
from pathlib import Path
import sys,argparse,subprocess
REPO=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REPO/'src'))

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--stage',required=True,choices=['train','analyze','report','verify']);ap.add_argument('--output',type=Path,default=REPO/'output/phase_k_r2_estimation_review_20261218');a=ap.parse_args()
 if subprocess.check_output(['git','branch','--show-current'],cwd=REPO,text=True).strip()!='development_10':raise ValueError('development_10 only')
 out=a.output.resolve()
 if 'phase_k_r2_' not in out.name or not (out/'analysis_contract.json').is_file():raise ValueError('Prepare a new K-R2 output first')
 if a.stage=='train':
  from phase_k_r2.workflow import train
  train(REPO,out)
 elif a.stage=='analyze':
  from phase_k_r2.evaluation import analyze
  analyze(REPO,out)
 elif a.stage=='report':
  from phase_k_r2.reporting import report
  report(REPO,out)
 else:
  from phase_k_r2.reporting import verify
  verify(REPO,out)
if __name__=='__main__':main()
