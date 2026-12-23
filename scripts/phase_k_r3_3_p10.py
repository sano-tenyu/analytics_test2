"""Evaluate P10 retrospective tied-risk control where the preregistered support gate passes."""
from pathlib import Path
import sys,json
import numpy as np,pandas as pd,joblib
from scipy.stats import norm
from threadpoolctl import threadpool_limits
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache
import run_phase_k_r3_3 as m
O=m.OUT
def main():
 (O/'P10_evaluation_plan.json').write_text(json.dumps({'A':'binary first pitch swing, frozen B1 risk set, conditional retrospective','B':'appearance equal-weight adjusted strike fraction, pitch-weighted logistic prediction; type S or X among observed physical pitch types B/S/X; research definition, not official strike statistic; missing unknown','adjustment':'same retained state stratum; game cluster; P10-A and B included in primary family; prior BS only retrospectively classified'},indent=2))
 qa=pd.read_csv(O/'P10_A_B1_aligned_cohort.csv.gz',dtype={'base':str},low_memory=False);qa.base=qa.base.str.zfill(3)
 qb=pd.read_csv(O/'P10_B_B1_aligned_cohort.csv.gz',low_memory=False)
 ap=m.read('pitcher_appearance_history')
 qb=qb.merge(ap,on=['appearance_id','game_pk'],validate='one_to_one')
 qb['inning']=qb.entry_inning;qb['half']=qb.entry_half;qb['margin']=qb.entry_margin;qb['outs']=qb.entry_outs;qb['base']=qb[[f'entry_runner_{i}' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1);qb['venue']=qb.venue_id;qb['team']=qb.pitching_team_id;qb['opponent']=qb.opposing_team_id;qb['pitcher']=qb.pitcher_id;qb['batter']=qb.entry_batter_id;qb['WE']=qb.entry_pitcher_side_WE;qb['RE']=qb.entry_attack_RE;qb['LI']=qb.entry_attack_LI
 qb['pitcher_prior_K']=qb.season_strikeOuts/qb.season_battersFaced.replace(0,np.nan);qb['pitcher_prior_BB']=qb.season_baseOnBalls/qb.season_battersFaced.replace(0,np.nan);qb['pitcher_prior_ERA']=qb.season_ERA;qb['pitcher_prior_pitches7']=qb.prior_7d_pitches;qb['pitcher_rest']=qb.days_since_prior;qb['batter_prior_reach']=np.nan;qb['batter_prior_K']=np.nan
 qb['origin_id']=qb.appearance_id;qb['origin_order']=qb.entry_event_order;qb['origin_time']=qb.entry_time
 raw=[]
 for split in ['train','validation']:
    p,r,n=load_cache(m.OLD/'07_shy_reconstruction/v3'/f'{split}_reconstructed.joblib')
    assert r.game_pk.nunique()==(1705 if split=='train' else 364)
    raw.append(r[['game_pk','at_bat_number','pitch_number','type']])
 r=pd.concat(raw)
 pitch=m.read('pitcher_appearance_pitch_map')
 z=pitch.merge(r,on=['game_pk','at_bat_number','pitch_number'],validate='one_to_one')
 z=z.loc[z.type.isin(['S','B','X'])].copy();z['strike']=z.type.isin(['S','X']).astype(int)
 k=z.groupby('appearance_id').strike.agg(['sum','size']).rename(columns={'sum':'strike_num','size':'strike_den'})
 qb=qb.merge(k,on='appearance_id',how='left',validate='one_to_one');qb['strike_rate']=qb.strike_num/qb.strike_den
 qb.to_csv(O/'P10_B_observed_strike_cohort.csv.gz',index=False)
 results=[];preds=[];mp=[];model_records=[];cal=[];st=[]
 for id,d,y in [('P10-A',qa,'first_swing'),('P10-B',qb,'strike_rate')]:
    d=d.loc[d.in_support&d[y].notna()].copy();tr=d.loc[d.dataset_split.eq('train')];va=d.loc[d.dataset_split.eq('validation')]
    if min(va.groupby('group').size())<20:results.append(dict(id=id,status='検証不能',reason='fewer than 20/group'));continue
    a=m.adjustment(va,'BS',y)
    results.append(dict(id=id,status='estimated',exposure='BS',Y=y,method='retrospective B1 standardized difference',**a))
    for family in ['linear','hist']:
     pr=[]
     for side,cols in [('S',m.S),('SH',m.S+['BS'])]:
      mdl=m.model(cols,family,'binary')
      if id=='P10-B':
       # Binomial numerator / denominator with exact weighted likelihood.
       x=m.matrices(tr,cols);xx=pd.concat([x,x],ignore_index=True);yy=np.repeat([1,0],len(tr));w=np.r_[tr.strike_num,tr.strike_den-tr.strike_num]
       with threadpool_limits(limits=2):mdl.fit(xx,yy,estimator__sample_weight=w)
      else:
       with threadpool_limits(limits=2):mdl.fit(m.matrices(tr,cols),tr[y])
      pr.append(m.predict(mdl,m.matrices(va,cols),'binary'))
      path=O/'models'/f'{id}_{family}_{side}.joblib';joblib.dump(mdl,path,compress=1)
      model_records.append(dict(id=id,y=y,horizon='main',method='A_retrospective',family=family,side=side,features='|'.join(cols),train=len(tr),validation=len(va),path=path.name,sha256=m.sha(path)))
     if id=='P10-B':
      # Exact pitch-weighted loss via repeated realized binary outcomes; appearance-origin predictions held fixed.
      num=va.strike_num.astype(int).to_numpy();den=va.strike_den.astype(int).to_numpy()
      yy=np.concatenate([np.r_[np.ones(n),np.zeros(t-n)] for n,t in zip(num,den)])
      aa=np.repeat(pr[0],den);bb=np.repeat(pr[1],den);groups=np.repeat(va.game_pk.to_numpy(),den)
     else:yy=va[y].to_numpy(float);aa,bb=pr;groups=va.game_pk.to_numpy()
     preds.append(dict(id=id,y=y,method='A_retrospective',family=family,kind='binary',horizon='main',train=len(tr),validation=len(va),**m.boot(yy,aa,bb,groups,'binary')))
     for side,pred in [('S',aa),('SH',bb)]:cal.append(dict(id=id,y=y,horizon='main',method='A_retrospective',family=family,side=side,**m.summary_pred(yy,pred,'binary')))
     z=va[['origin_id','game_pk','pitcher','batter','team','origin_order','origin_time','dataset_split']].copy();z['id']=id;z['y_name']=y;z['horizon']='main';z['method']='A_retrospective';z['family']=family;z['Y']=va[y];z['prediction_S']=pr[0];z['prediction_SH']=pr[1];z['M']=pr[1]-pr[0];mp.append(z)
    q=mp[-2].merge(mp[-1],on='origin_id',suffixes=('_linear','_hist'),validate='one_to_one')
    st.append(dict(id=id,n=len(q),sign_agreement=np.mean(np.sign(q.M_linear)==np.sign(q.M_hist)),spearman=q.M_linear.corr(q.M_hist,method='spearman'),mean_abs_M_linear=q.M_linear.abs().mean(),mean_abs_M_hist=q.M_hist.abs().mean()))
    print(id,len(tr),len(va),flush=True)
 pd.DataFrame(results).to_csv(O/'P10_adjusted_results.csv',index=False);pd.DataFrame(preds).to_csv(O/'P10_prediction_results.csv',index=False);pd.DataFrame(model_records).to_csv(O/'P10_model_registry.csv',index=False);pd.DataFrame(cal).to_csv(O/'P10_prediction_performance.csv',index=False);pd.DataFrame(st).to_csv(O/'P10_momentum_stability.csv',index=False)
 if mp:pd.concat(mp).to_csv(O/'P10_momentum_estimates.csv.gz',index=False)
if __name__=='__main__':main()
