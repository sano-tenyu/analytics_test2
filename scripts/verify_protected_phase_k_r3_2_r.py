from pathlib import Path
import hashlib,json,pandas as pd
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');A=R/'13_final_audit'
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 rows=[]
 k=Path('output/phase_k_m_indicator_validation_20261216')
 reg=pd.read_csv(k/'K_series_registry.csv')
 for r in reg.itertuples():
    q=Path(r.path);rows.append({'source':'K saved pair','path':str(q),'expected':r.pair_sha256,'actual':sha(q)})
 # R2 saved validation predictions, exact hash inventory from phase R2.
 d=Path('output/phase_k_r2_estimation_review_20261218')
 p=pd.read_csv(d/'prediction_inventory.csv')
 print('R2 index columns',list(p.columns),flush=True)
 if {'path','sha256'}<=set(p.columns):
    for r in p.itertuples():
        q=Path(r.path)
        if 'validation' in str(q):rows.append({'source':'R2 saved validation pair','path':str(q),'expected':r.sha256,'actual':sha(q)})
 prev=Path('output/phase_k_r3_1_pitcher_appearance_dataset_20261218_r2')
 for path,digest in json.loads((prev/'read_sources.json').read_text()).items():rows.append({'source':'R3-1 sealed input','path':path,'expected':digest,'actual':sha(path)})
 df=pd.DataFrame(rows);df['match']=df.expected.eq(df.actual);df.to_csv(A/'protected_core_model_inputs_and_predictions.csv',index=False)
 print(len(df),int(df.match.sum()),flush=True)
 assert df.match.all()
if __name__=='__main__':main()
