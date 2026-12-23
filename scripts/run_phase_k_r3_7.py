"""K-R3-7: causal-in-time (strictly prior) temporal play features and preliminary models."""
from pathlib import Path
import argparse,json,subprocess,platform
import numpy as np
import pandas as pd
import joblib
import sklearn
from scipy.special import expit
from scipy.stats import norm
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits
import run_phase_k_r3_6 as prev
import run_phase_k_r3_3 as old

BASE=prev.BASE; P=BASE/'phase_k_r3_6_composite_formula_design_20261224'; R=prev.PREV
KEY=prev.KEY;SEED=prev.SEED; RHOS=[0,.25,.5,.7,.8,.9,.95,.98,1]
S=prev.S+['official_starter','pitcher_prior_K','pitcher_prior_BB','pitcher_prior_ERA','pitcher_prior_pitches7','pitcher_rest','batter_prior_reach','batter_prior_K']
H=prev.H
TARGETS=[('score','J_Y_score_1','binary'),('reach','J_Y_reach_1','binary'),('strikeout','J_Y_strikeout_1','binary'),('batter_action','Y_first_pitch_swing','binary'),('pitcher_action','Y_avg_velocity','continuous'),('runs','J_Y_runs_1','count')]
def save(d,o,n):pd.DataFrame(d).to_csv(o/n,index=False)
def rho_name(r):return 'rho_'+format(r,'g')
def half_life(r):return 0. if r==0 else np.inf if r==1 else np.log(.5)/np.log(r)
def recur(c,rho,step=None,reset=None):
    """Returns pre and post; on unknown value, next observed segment begins at zero."""
    c=np.asarray(c,float);rho=np.broadcast_to(rho,c.shape);step=np.ones(len(c)) if step is None else np.asarray(step);reset=np.zeros(len(c),bool) if reset is None else np.asarray(reset)
    pre=np.full(len(c),np.nan);post=pre.copy();weight=pre.copy();state=0.;b=0.;age=0
    for i,x in enumerate(c):
        if reset[i]:state=0.;b=0.;age=0
        if age:pre[i]=state
        if np.isfinite(x) and np.isfinite(rho[i]):
            state=state*rho[i]**step[i]+x;b=b*rho[i]**step[i]+1;age+=1;post[i]=state;weight[i]=b
        else:state=0.;b=0.;age=0
    return pre,post,weight

def plan(o):
    assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_17'
    assert subprocess.run(['git','merge-base','--is-ancestor','development_16','HEAD']).returncode==0
    o.mkdir(parents=True,exist_ok=False)
    sp=pd.read_csv(BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split']);v=pd.read_csv(P/'allowed_games.csv')
    assert sp.game_pk.is_unique and sp.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364,'test':360}
    assert v.game_pk.is_unique and len(v.merge(sp,on=['game_pk','dataset_split']))==2069 and not set(v.game_pk)&set(sp.loc[sp.dataset_split.eq('test'),'game_pk'])
    last=json.loads((P/'final_audit.json').read_text());assert last['final360_content_reads']==0 and last['primary_count']==110
    previous=json.loads((P/'analysis_contract.json').read_text())
    # Verify sealed upstream inputs and prior output manifests before using play contents.
    for path,h in previous['inputs'].items():assert old.sha(Path(path))==h
    protected=[f for f in P.rglob('*') if f.is_file()]
    hashes={str(f):old.sha(f) for f in protected}
    upstream=[R/'05_reconstructed_datasets_v2'/f'{name}.csv.gz' for name in ['pitcher_appearance_events','pitcher_appearances','pitcher_appearance_history','pitcher_appearance_context','pitcher_appearance_outcomes']]
    manifest=json.loads((prev.PREVIOUS/'data_source_manifest.json').read_text());assert all(manifest[str(x)]==old.sha(x) for x in upstream)
    c=dict(branch='development_17',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),seed=SEED,split={'train':1705,'validation':364,'final_protected':360},reference_through=previous['warmup_through'],reference_policy='fixed first 328 games, after reference date only; no warmup predictive fitting; new residuals forward post-reference only',S=S,H=H,clock='completed PA increments; runner-only bundle contributes signed C with clock increment 0; all-game team perspective; at start of next bundle, no same bundle outcome',missing='unknown C ends observed segment; no zero imputation, strict contiguous 5 prior completed PA common cohort; full-prefix cumulative sensitivity; 20 PA fairness sensitivity',rhos=RHOS,grid='2 expanding train folds, normalized equal-domain loss, fixed parameter candidates; validation never used for selection',primary='five h1 domains, linear/hist B1..B15 vs B0, B6 own availability common cohort; B12 vs B1, B5 vs B4/B14 secondary ablation; count secondary; fixed origin h1..5,6..10 separately',thresholds='training |F| quantiles .75/.90/.95, sd .5/1/1.5/2, fixed 1, IQR; main q90 and off .5*on, 3 consecutive sensitivity',bootstrap=300,versions={'python':platform.python_version(),'pandas':pd.__version__,'numpy':np.__version__,'sklearn':sklearn.__version__},protected=hashes,upstream={str(x):old.sha(x) for x in upstream})
    (o/'analysis_contract.json').write_text(json.dumps(c,indent=2));v.to_csv(o/'allowed_games.csv',index=False)
    return v,c

def synthetic(o):
    values=[1,0,0,-1,1,1,-3,0,0,np.nan,1]
    rows=[]
    for rho in RHOS:
        a,b,w=recur(values,rho)
        for i in range(len(values)):rows.append(dict(rho=rho,t=i,C=values[i],pre=a[i],post=b[i],normalized=b[i]/w[i] if w[i]>0 else np.nan))
    save(rows,o,'synthetic_paths.csv')
    save([dict(rho=r,half_life_updates=half_life(r),EMA_at_one='undefined as averaging limit' if r==1 else 'defined') for r in RHOS],o,'theoretical_half_lives.csv')
    k=np.arange(0,61);save(pd.DataFrame({'h':k,'fixed5':(k<5).astype(float),'linear10':np.maximum(1-k/10,0),'exponential08':.8**k,'power':(1+k/3.0)**-1,'gaussian':np.exp(-k*k/18)}),o,'kernel_impulses.csv')
    # Different orders, same aggregate and current-state proxy.
    a=np.array([-.5,1.5]);b=a[::-1];save([dict(path=x,C1=z[0],C2=z[1],sum=z.sum(),rho08=recur(z,.8)[1][-1],positive=np.maximum(z,0).sum(),negative=np.maximum(-z,0).sum()) for x,z in [('A',a),('B',b)]],o,'synthetic_same_state.csv')
    rng=np.random.default_rng(SEED);rows=[];all_data=[]
    for case in ['null','short','long','asymmetric','state','confounding']:
        n=12000;state=rng.normal(size=n);lag=rng.normal(size=(n,10))+.4*state[:,None]
        xshort=lag@(.25**np.arange(10));xlong=lag@(.9**np.arange(10));pos=np.maximum(lag,0)@(.9**np.arange(10));neg=np.maximum(-lag,0)@(.25**np.arange(10))
        effect={'null':np.zeros(n),'short':xshort,'long':xlong/2,'asymmetric':(pos-neg)/2,'state':np.where(state>0,xlong/2,xshort),'confounding':np.zeros(n)}[case]
        y=rng.binomial(1,expit(state+effect));d=pd.DataFrame({'S':state,'Y':y,'short':xshort,'long':xlong,'positive':pos,'negative':neg,'truth':effect,'case':case});d['state_interaction']=np.where(state>0,xlong/2,xshort);all_data.append(d)
        for cols in [['short'],['long'],['positive','negative'],['state_interaction']]:
            tr=d.iloc[:8000];va=d.iloc[8000:];a0=prev.fit_pred(tr,va,['S'],'Y','binary','linear');p=prev.fit_pred(tr,va,['S']+cols,'Y','binary','linear');rows.append(dict(case=case,model='+'.join(cols),**old.boot(va.Y.to_numpy(),a0,p,np.arange(len(va)),'binary')))
    pd.concat(all_data).to_csv(o/'synthetic_control_data.csv.gz',index=False);save(rows,o,'synthetic_control_results.csv')

def prepare(v,c,o):
    ids=set(v.game_pk);d=joblib.load(P/'prepared.joblib');assert set(d.game_pk)==ids
    d=d.sort_values(['game_pk','first_order']).reset_index(drop=True);assert not d.duplicated(KEY).any()
    event=pd.read_csv(R/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',usecols=['game_pk','at_bat_number','event_order','event_id','event_type','start_time','end_time','is_physical_pitch','pa_terminal','appearance_id','pitcher_id','batter_id','home_WE_before','home_WE_after','home_WPA_pitch','runs_scored','inning_half','pitch_number','play_result','state_replay_confirmed'],low_memory=False);assert set(event.game_pk)==ids
    first=event[['game_pk','event_order','event_type','start_time','pitch_number']].rename(columns={'event_order':'first_order','event_type':'first_type','start_time':'bundle_start','pitch_number':'first_pitch_number'})
    last=event[['game_pk','event_order','end_time']].rename(columns={'event_order':'last_order','end_time':'bundle_end'})
    d=d.merge(first,on=['game_pk','first_order'],validate='one_to_one').merge(last,on=['game_pk','last_order'],validate='one_to_one')
    d['valid_origin']=d.first_type.eq('pitch')&d.first_pitch_number.eq(1)&d.pitcher_id.eq(pd.to_numeric(d.pitcher_start,errors='coerce'))&d.batter_id.eq(pd.to_numeric(d.batter_start,errors='coerce'))
    for col in ['bundle_start','bundle_end']:d[col]=pd.to_datetime(d[col],utc=True,errors='coerce')
    d['gap_seconds']=(d.bundle_start-d.groupby('game_pk').bundle_end.shift()).dt.total_seconds()
    d['duration_seconds']=(d.bundle_end-d.bundle_start).dt.total_seconds()
    d['end_gap_seconds']=(d.bundle_end-d.groupby('game_pk').bundle_end.shift()).dt.total_seconds()
    save([dict(bundles=len(d),start_missing=d.bundle_start.isna().sum(),end_missing=d.bundle_end.isna().sum(),negative_gap=d.gap_seconds.lt(0).sum(),zero_gap=d.gap_seconds.eq(0).sum(),negative_duration=d.duration_seconds.lt(0).sum(),gap_gt_10m=d.gap_seconds.gt(600).sum(),median_gap=d.gap_seconds.median(),median_duration=d.duration_seconds.median(),valid_origin=d.valid_origin.sum())],o,'time_audit.csv')
    # Past appearance statistics as of entry, restricted to earlier dates (same-day prior can be ambiguous).
    ph=pd.read_csv(R/'05_reconstructed_datasets_v2/pitcher_appearance_history.csv.gz',usecols=['game_pk','appearance_id','prior_date','season_strikeOuts','season_baseOnBalls','season_battersFaced','season_ERA','prior_7d_pitches','days_since_prior']);assert set(ph.game_pk)<=ids
    d=d.merge(ph,on=['game_pk','appearance_id'],how='left',validate='many_to_one')
    valid_date=ph.prior_date.notna()
    good=pd.to_datetime(d.prior_date,errors='coerce').lt(pd.to_datetime(d.game_date,errors='coerce'))
    d['pitcher_prior_K']=(d.season_strikeOuts/d.season_battersFaced.replace(0,np.nan)).where(good);d['pitcher_prior_BB']=(d.season_baseOnBalls/d.season_battersFaced.replace(0,np.nan)).where(good);d['pitcher_prior_ERA']=d.season_ERA.where(good);d['pitcher_prior_pitches7']=d.prior_7d_pitches.where(good);d['pitcher_rest']=d.days_since_prior.where(good)
    pa=d[d.completed].copy();pa['reach']=pa.pa_result.isin(old.REACH).astype(float);pa['K']=pa.pa_result.isin(old.K).astype(float)
    by=pa.groupby(['batter_id','game_date']).agg(n=('game_pk','size'),reach=('reach','sum'),K=('K','sum')).reset_index().sort_values(['batter_id','game_date'])
    for f in ['n','reach','K']:by['prior_'+f]=by.groupby('batter_id')[f].cumsum()-by[f]
    by['batter_prior_reach']=by.prior_reach/by.prior_n.replace(0,np.nan);by['batter_prior_K']=by.prior_K/by.prior_n.replace(0,np.nan)
    d=d.merge(by[['batter_id','game_date','batter_prior_reach','batter_prior_K']],on=['batter_id','game_date'],how='left',validate='many_to_one')
    # Only post-reference games use the calibrated C values in models and temporal states.
    norm0=pd.read_csv(P/'normalization_comparison.csv');sw=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('WPA'),'scale'].item();sr=norm0.loc[norm0.method.eq('N02')&norm0.metric.eq('RE24'),'scale'].item()
    warm=d.game_date.le(c['reference_through']);assert abs(d.loc[warm,'WPA'].std(ddof=0)-sw)<1e-10;assert abs(d.loc[warm,'RE24'].std(ddof=0)-sr)<1e-10
    d=d.loc[~warm].reset_index(drop=True)
    d['W']=d.WPA/sw;d['R']=d.RE24/sr;d['C']=.5*(d.W+d.R)
    d['C_home']=d.C*d.home_sign
    d['C_LI']=.5*d.W+.5*d.R*np.sqrt(d.LI);d['C_WLI']=.5*d.W*np.sqrt(d.LI)+.5*d.R;d['C_bothLI']=d.C*np.sqrt(d.LI)
    d['C_logLI']=d.C*np.log1p(d.LI)/np.log(2);limit=json.loads((P/'feature_parameters.json').read_text())['LI_clip_q99'];d['C_clipLI']=d.C*np.sqrt(d.LI.clip(upper=limit))
    U=4*d.WE*(1-d.WE);d['C_state']=np.sqrt(d.LI)*((.2+.6*U)*d.W+(.8-.6*U)*d.R)
    # Reconstruct historical lag blocks at completed-PA clock. Runner-only values enter once, same age.
    out=[]
    for game,x in d.groupby('game_pk',sort=False):
        n=len(x);sign=x.home_sign.to_numpy();C=x.C_home.to_numpy();W=(x.W*x.home_sign).to_numpy();R0=(x.R*x.home_sign).to_numpy();steps=x.completed.astype(int).to_numpy()
        half=x.half_id.to_numpy();app=x.appearance_id.to_numpy();half_reset=np.r_[False,half[1:]!=half[:-1]];app_reset=np.r_[False,(app[1:]!=app[:-1]) & (half[1:]==half[:-1])]
        g=pd.DataFrame(index=x.index);g['prior_complete_pa']=np.r_[0,np.cumsum(steps)[:-1]]
        # Segment ages are counted only in known completed PAs; missing not zero.
        segment=0;age=0;prefix=True;counts=[];coverage=[]
        for j in range(n):
            counts.append(age);coverage.append(prefix)
            if not np.isfinite(C[j]):age=0;prefix=False;segment+=1
            else:age+=steps[j]
        g['segment_pa']=counts;g['complete_prefix']=coverage
        for k in [1,3,5,10,20]:
            vals=np.full(n,np.nan);pos=vals.copy();neg=vals.copy();absval=vals.copy();sd=vals.copy();mn=vals.copy();mx=vals.copy()
            for j in range(n):
                if counts[j]<k:continue
                i=j-1;count=0
                while i>=0 and count<k:count+=steps[i];i-=1
                v=C[i+1:j]*sign[j]
                if len(v) and np.isfinite(v).all():
                    vals[j]=v.sum();pos[j]=np.maximum(v,0).sum();neg[j]=np.maximum(-v,0).sum();absval[j]=np.abs(v).sum();sd[j]=v.std();mn[j]=v.min();mx[j]=v.max()
            g[f'fixed_{k}']=vals
            if k==5:
                for name,value in [('positive5',pos),('negative5',neg),('abs5',absval),('sd5',sd),('min5',mn),('max5',mx)]:g[name]=value
        # Full additive and exponential sums over observed segment, plus normalized effective weights.
        for rho in RHOS:
            pre,post,b=recur(C,rho,steps);g[rho_name(rho)]=pre*sign;g[rho_name(rho)+'_post_home']=post
            if rho in [.5,.8,.9]:
                bw=np.r_[np.nan,b[:-1]];g[f'norm_{rho}']=pre*sign/bw;g[f'ema_{rho}']=pre*sign*(1-rho)
        g['cumulative_full']=g['rho_1'].where(g.complete_prefix)
        for name,arr in [('WIN',W),('RUN',R0),('LI',x.C_LI.to_numpy()*sign),('WLI',x.C_WLI.to_numpy()*sign),('bothLI',x.C_bothLI.to_numpy()*sign),('logLI',x.C_logLI.to_numpy()*sign),('clipLI',x.C_clipLI.to_numpy()*sign),('state_C',x.C_state.to_numpy()*sign)]:
            g[name+'_08']=recur(arr,.8,steps)[0]*sign
        # Fixed snapshot lags: one component for each of last 20 completed PA buckets, inclusive of runner-only values adjacent to each bucket.
        lags=np.full((n,20),np.nan);time=np.full((n,8),np.nan);kernel=np.full((n,3),np.nan)
        ends=x.bundle_end.astype('int64').to_numpy()/1e9;starts=x.bundle_start.astype('int64').to_numpy()/1e9;nat=x.bundle_end.isna().to_numpy();nst=x.bundle_start.isna().to_numpy()
        for j in range(n):
            if not counts[j]:continue
            i=j-1;age0=0;bucket=np.zeros(20);observed=np.zeros(20,bool);inds=[];ages=[]
            while i>=0 and age0<20 and np.isfinite(C[i]):
                bucket[age0]+=C[i]*sign[j];observed[age0]=True;inds.append(i);ages.append(age0);age0+=steps[i];i-=1
            lags[j,observed]=bucket[observed]
            if age0>=5:
                ix=np.asarray(inds);ages0=np.asarray(ages);vv=C[ix]*sign[j]
                kernel[j]=[np.sum(vv*np.maximum(1-ages0/10,0)),np.sum(vv/(1+ages0/3)),np.sum(vv*np.exp(-ages0**2/18))]
                if not nst[j] and not nat[ix].any():
                    dt=starts[j]-ends[ix]
                    if (dt>=0).all() and np.all(np.diff(ends[ix])<=0):
                        time[j]=[np.sum(vv*2**(-dt/(60*t))) for t in [.5,1,3,5,10,20,30,60]]
        for i in range(20):g[f'lag_{i+1}']=lags[:,i]
        for i,t in enumerate([.5,1,3,5,10,20,30,60]):g[f'time_{t}']=time[:,i]
        for i,name in enumerate(['linear_kernel','power_kernel','gaussian_kernel']):g[name]=kernel[:,i]
        g['exp20_08']=np.sum(lags*.8**np.arange(20),axis=1)
        # Positive-negative and offense-defense are team-specific; own-side clocks differ.
        for rp,rn in [(.8,.8),(.5,.9),(.9,.5),(.5,.5),(.9,.9)]:
            for perspective in [1,-1]:
                pos=recur(np.maximum(C*perspective,0),rp,steps)[0];neg=recur(np.maximum(-C*perspective,0),rn,steps)[0]
                where=sign==perspective
                for lab,a0 in [('pos',pos),('neg',neg),('net',pos-neg)]:g.loc[x.index[where],f'asym_{rp}_{rn}_{lab}']=a0[where]
        for perspective in [1,-1]:
            off=sign==perspective;known=np.isfinite(C);vv=C*perspective
            O=np.where(known,np.where(off,vv,0),np.nan);D=np.where(known,np.where(~off,vv,0),np.nan)
            for clock in ['all','own']:
                op=recur(O,.8,steps if clock=='all' else steps*off)[0];dp=recur(D,.8,steps if clock=='all' else steps*(~off))[0]
                g.loc[x.index[off],f'off_{clock}']=op[off];g.loc[x.index[off],f'def_{clock}']=dp[off]
            # Stable symmetric transfer, simultaneous old state update, no double counting.
            z=np.zeros(2);pre=np.full((n,2),np.nan);have=False
            for i in range(n):
                if have:pre[i]=z
                if known[i]:
                    if steps[i]:z=np.array([[.8,.1],[.1,.8]])@z
                    z+=np.array([O[i],D[i]]);have=True
                else:z[:]=0;have=False
            g.loc[x.index[off],'transfer_off']=pre[off,0];g.loc[x.index[off],'transfer_def']=pre[off,1]
        # State for interval is previous event completion, never current result.
        prev_we=x.home_WE_after.shift().to_numpy();prev_re=x.RE_after.shift().to_numpy();prev_li=x.LI.shift().to_numpy();prev_margin=(x.home_after-x.away_after).shift().to_numpy()
        uncertainty=4*prev_we*(1-prev_we)
        for name,rates in [('state_margin',np.where(np.abs(prev_margin)<=2,.9,.5)),('state_LI',np.where(prev_li>=1,.9,.5)),('state_WE',expit(1+uncertainty)),('state_RE',expit(1+np.nan_to_num(prev_re,nan=0))),('state_joint',expit(1+uncertainty+.25*prev_re+.25*prev_li))]:
            rates=np.where(np.isfinite(rates),rates,.8);g[name]=recur(C,rates,steps)[0]*sign
        rates=np.where(half_reset,.4,.8);g['half_partial']=recur(C,rates,steps)[0]*sign
        g['half_reset']=recur(C,.8,steps,half_reset)[0]*sign;g['pitcher_reset']=recur(C,.8,steps,app_reset)[0]*sign
        rates=np.where(half_reset,.4,np.where(app_reset,.4,.8));g['boundary_partial']=recur(C,rates,steps)[0]*sign
        types=x.pa_result.fillna('').to_numpy();runs=x.runs.to_numpy();event_flag=np.isin(types,['single','double','triple','home_run','walk','hit_by_pitch','strikeout','strikeout_double_play','grounded_into_double_play','field_error'])|(runs>0)
        event_v=np.where(event_flag,C,0.);g['event_08']=recur(event_v,.8,steps)[0]*sign
        g['event_fixed']=recur(np.where(event_flag,np.sign(C),0.),.8,steps)[0]*sign
        g['event_flag']=event_flag;g['half_change']=half_reset;g['pitcher_change']=app_reset
        out.append(g)
    f=pd.concat(out).sort_index();d=pd.concat([d,f],axis=1)
    # Preserve state on non-event side; individual batter and pitcher histories are within game only.
    d['batter_prev_C']=d.groupby(['game_pk','batter_id']).C.shift()
    d['pitcher_prev_C']=-d.groupby('appearance_id').C.shift()
    d['pitcher_prior3_C']=-sum(d.groupby('appearance_id').C.shift(k) for k in [1,2,3])
    d['own_batter_reach_prev']=d.pa_result.isin(old.REACH).astype(float).where(d.completed).groupby([d.game_pk,d.batter_id]).shift()
    d['prior_we']=sum((d.WE-.5).mul(d.home_sign).groupby(d.game_pk).shift(k) for k in range(1,6))*d.home_sign/5
    d['prior_re']=sum(d.RE.groupby(d.game_pk).shift(k) for k in range(1,6))/5;d['prior_li']=sum(d.LI.groupby(d.game_pk).shift(k) for k in range(1,6))/5
    save([dict(split=k,bundles=len(x),games=x.game_pk.nunique(),complete_pa=x.completed.sum(),unknown_C=x.C.isna().sum(),prefix_known=x.complete_prefix.sum(),common5=x.fixed_5.notna().sum(),common20=x.fixed_20.notna().sum(),time5=x['time_5'].notna().sum(),first_origin=x.valid_origin.sum()) for k,x in d.groupby('dataset_split')],o,'temporal_coverage.csv')
    joblib.dump(d,o/'prepared_temporal.joblib',compress=1)
    d[KEY+['game_date','dataset_split','first_order','last_order','half_id','appearance_id','home_sign','bundle_start','bundle_end','C','W','R','gap_seconds','duration_seconds','completed','valid_origin']+list(f.columns)].to_csv(o/'temporal_features.csv.gz',index=False)
    return d

def fit(d,o,c):
    # No pre-reference rows in model training; forward OOF reach residual starts after first post-reference block.
    d=d.copy()
    dates=sorted(d.loc[d.dataset_split.eq('train'),'game_date'].unique());blocks=np.array_split(dates,5)
    valid=d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)
    d['residual']=np.nan
    for block in [*blocks[1:],sorted(d.loc[d.dataset_split.eq('validation'),'game_date'].unique())]:
        tr=d[valid&d.dataset_split.eq('train')&d.game_date.lt(block[0])&d.J_Y_reach_1.notna()];va=d[valid&d.game_date.isin(block)&d.J_Y_reach_1.notna()]
        pp=prev.fit_pred(tr,va,S,'J_Y_reach_1','binary','linear');d.loc[va.index,'residual']=va.J_Y_reach_1-pp
    d['residual_history']=sum((d.residual*d.home_sign).groupby(d.game_pk).shift(k) for k in range(1,6))*d.home_sign
    common=valid&d.fixed_5.notna()&d['rho_0.8'].notna()
    elig=d[common].copy()
    # Fixed train CV, each fold strictly later than fit; baseline-relative normalized loss per domain for common rho.
    cv=[]
    for name,target,kind in TARGETS[:5]:
        for fold,block in enumerate(blocks[3:],start=3):
            tr=elig[elig.dataset_split.eq('train')&elig.game_date.lt(block[0])&elig[target].notna()];va=elig[elig.game_date.isin(block)&elig[target].notna()]
            b=prev.fit_pred(tr,va,S,target,kind,'linear');base=prev.loss(va[target],b,kind)
            for rho in RHOS:
                col=rho_name(rho);p=prev.fit_pred(tr,va,S+[col],target,kind,'linear');loss=prev.loss(va[target],p,kind);cv.append(dict(domain=name,fold=fold,rho=rho,train=len(tr),evaluation=len(va),loss=loss,baseline=base,relative_loss=loss/base-1))
    cv=pd.DataFrame(cv);save(cv,o,'rho_train_cv.csv')
    chosen=cv.groupby(['domain','rho']).relative_loss.mean().reset_index().sort_values(['domain','relative_loss','rho']).groupby('domain').head(1)
    shared=cv.groupby('rho').relative_loss.mean().idxmin();save(chosen.assign(shared_rho=shared,half_life=chosen.rho.map(half_life)),o,'selected_decay.csv')
    models={'B0':[],'B1':H,'B2':['fixed_1'],'B3':['rho_1'],'B4':['fixed_5'],'B5':[rho_name(shared)],'B7':['asym_0.5_0.9_pos','asym_0.5_0.9_neg'],'B8':['WIN_08','RUN_08'],'B9':['off_all','def_all'],'B10':['state_margin'],'B11':['event_08'],'B12':H+[rho_name(shared)],'B13':['WE_U','RE_sq','LI_sqrt','U_RE'],'B14':[f'lag_{k}' for k in range(1,6)],'B15':['WIN_08','RUN_08','prior_we','prior_re','prior_li']}
    # Extra comparisons at the same observation origins; B6 is separately evaluated on valid-time cohort.
    extras={'rho_fixed08':['rho_0.8'],'rho_norm08':['norm_0.8'],'rho_ema08':['ema_0.8'],'fixed3':['fixed_3'],'fixed10':['fixed_10'],'fixed20':['fixed_20'],'linear_kernel':['linear_kernel'],'power_kernel':['power_kernel'],'gaussian_kernel':['gaussian_kernel'],'T05_equal':['asym_0.8_0.8_pos','asym_0.8_0.8_neg'],'T05_reverse':['asym_0.9_0.5_pos','asym_0.9_0.5_neg'],'T05_net':['asym_0.5_0.9_net'],'T06_W':['WIN_08'],'T06_R':['RUN_08'],'T07_own':['off_own','def_own'],'T07_transfer':['transfer_off','transfer_def'],'T08_LI':['state_LI'],'T08_WE':['state_WE'],'T08_RE':['state_RE'],'T08_joint':['state_joint'],'T08_stateC':['state_C_08'],'half_reset':['half_reset'],'half_partial':['half_partial'],'pitcher_reset':['pitcher_reset'],'boundary_partial':['boundary_partial'],'F04_REweighted':['LI_08'],'F04_Wweighted':['WLI_08'],'F04_both':['bothLI_08'],'F04_log':['logLI_08'],'F04_clip':['clipLI_08'],'event_fixed':['event_fixed'],'batter_personal':['batter_prev_C','own_batter_reach_prev'],'pitcher_personal':['pitcher_prev_C','pitcher_prior3_C']}
    # Store all specifications before validation predictions.
    specs=[dict(id=k,cols='|'.join(v),family='primary') for k,v in models.items()]+[dict(id=k,cols='|'.join(v),family='sensitivity') for k,v in extras.items()];save(specs,o,'model_specifications.csv')
    res=[];perf=[];points=[];obs=[];assoc=[]
    def paired(domain,target,kind,family,tr,va,pred,pairs,group):
        yy=va[target].to_numpy(float)
        for a,b in pairs:
            z=old.boot(yy,pred[a],pred[b],va.game_pk.to_numpy(),kind);res.append(dict(domain=domain,target=target,kind=kind,family=family,baseline=a,model=b,comparison_family=group,train=len(tr),validation=len(va),**z))
    for domain,target,kind in TARGETS:
        use=elig[elig[target].notna()];tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')]
        obs.append(dict(domain=domain,target=target,train=len(tr),validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique()))
        for family in ['linear','hist']:
            pred={}
            variants=dict(models)
            if domain=='score' and family=='linear':variants.update(extras)
            if domain in set(chosen.domain):variants['domain_rho']=[rho_name(chosen.loc[chosen.domain.eq(domain),'rho'].item())]
            for id,cols in variants.items():
                pred[id]=prev.fit_pred(tr,va,list(dict.fromkeys(S+cols)),target,kind,family)
                met=old.summary_pred(va[target].to_numpy(float),pred[id],kind)
                if kind=='continuous':met['R2']=r2_score(va[target],pred[id])
                if kind=='binary':
                    q=pd.DataFrame({'Y':va[target].to_numpy(),'p':pred[id]});gp=q.groupby(pd.cut(q.p,np.linspace(0,1,11),include_lowest=True),observed=True);met['ECE']=sum(len(z)*abs(z.Y.mean()-z.p.mean()) for _,z in gp)/len(q)
                perf.append(dict(domain=domain,target=target,family=family,model=id,**met))
                if id in models:
                    z=va[KEY].copy();z['domain']=domain;z['target']=target;z['family']=family;z['model']=id;z['Y']=va[target];z['prediction']=pred[id];z['M_new']=pred[id]-pred['B0'];z['M_incremental']=pred[id]-pred['B1'] if id=='B12' else np.nan;points.append(z)
            group='count_primary' if domain=='runs' else 'primary'
            paired(domain,target,kind,family,tr,va,pred,[('B0',id) for id in models if id!='B0'],group)
            paired(domain,target,kind,family,tr,va,pred,[('B0',id) for id in variants if id not in models],'sensitivity' if domain!='runs' else 'count_sensitivity')
            pairs=[('B2','B3'),('B3','B4'),('B4','B5'),('B4','B14'),('B5','B7'),('B5','B8'),('B5','B9'),('B5','B10'),('B5','B11'),('B1','B12'),('B13','B5'),('B8','B15'),('B5','B14'),('rho_fixed08','T05_equal'),('T05_equal','B7'),('T05_equal','T05_reverse'),('B9','T07_own'),('B9','T07_transfer'),('rho_fixed08','F04_REweighted'),('rho_fixed08','T08_stateC'),('rho_fixed08','T08_joint'),('B11','event_fixed'),('rho_fixed08','half_reset'),('rho_fixed08','pitcher_reset'),('rho_fixed08','boundary_partial')]
            paired(domain,target,kind,family,tr,va,pred,[(a,b) for a,b in pairs if a in pred and b in pred],'count_ablation' if domain=='runs' else 'ablation')
        # Real-time on exact common time cohort; compare against count history and S on same rows.
        u=use[use['time_5'].notna()];t=u[u.dataset_split.eq('train')];v=u[u.dataset_split.eq('validation')]
        if len(t)>=100 and len(v)>=100:
            pp={id:prev.fit_pred(t,v,S+cols,target,kind,'linear') for id,cols in {'B0':[],'B5':[rho_name(shared)],'B6':['time_5']}.items()}
            paired(domain,target,kind,'linear',t,v,pp,[('B0','B6'),('B5','B6')],'time_common')
        print('domain',domain,len(tr),len(va),flush=True);save(res,o,'partial_comparisons.csv')
    # Fixed-origin individual targets, cumulative any/run count separate, h10 common support sensitivity.
    fcol=rho_name(shared);pred_h=[]
    # Train F-residual expectation once (same S), test adjustment on identical cohort.
    d['F_for_adjustment']=d[fcol];fit0=elig[elig.dataset_split.eq('train')];test0=elig[elig.dataset_split.eq('validation')]
    f_expected=prev.fit_pred(fit0,test0,S,fcol,'continuous','linear');resF=pd.Series(test0[fcol].to_numpy()-f_expected,index=test0.index)
    for h in range(1,11):
        for domain in ['score','reach','strikeout']:
            target=f'J_Y_{domain}_{h}';u=elig[elig[target].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
            for family in ['linear']:
                pp={id:prev.fit_pred(tr,va,S+cols,target,'binary',family) for id,cols in {'B0':[],'B1':H,'B4':['fixed_5'],'B5':[fcol],'B8':['WIN_08','RUN_08'],'B12':H+[fcol]}.items()}
                group='h1_5' if h<=5 else 'h6_10';paired(domain,target,'binary',family,tr,va,pp,[('B0','B4'),('B0','B5'),('B0','B8'),('B1','B12')],group)
                # Partially residualized association in probability units per training SD, game cluster sandwich.
                y=va[target].to_numpy()-pp['B0'];x=resF.loc[va.index].to_numpy()/fit0[fcol].std(ddof=0);den=(x*x).sum();beta=float(np.dot(x,y)/den) if den>0 else np.nan
                influence=x*(y-beta*x)/den;cl=pd.Series(influence).groupby(va.game_pk.to_numpy()).sum();se=np.sqrt((cl*cl).sum()*len(cl)/max(len(cl)-1,1))
                assoc.append(dict(domain=domain,h=h,beta=beta,ci_low=beta-1.96*se,ci_high=beta+1.96*se,p_value=2*norm.sf(abs(beta/se)) if se else np.nan,n=len(va),games=len(cl),observed_fraction=len(va)/len(test0)))
                q=va[KEY].copy();q['domain']=domain;q['h']=h;q['Y']=va[target];q['p_S']=pp['B0'];q['p_SH']=pp['B1'];q['p_SF']=pp['B5'];q['p_SHF']=pp['B12'];q['M_old']=pp['B1']-pp['B0'];q['M_new']=pp['B5']-pp['B0'];q['M_incremental']=pp['B12']-pp['B1'];pred_h.append(q)
    for k in [3,5,10]:
        for domain in ['score','reach']:
            cols=[f'J_Y_{domain}_{j}' for j in range(1,k+1)];name=f'cum_{domain}_{k}';u=elig.copy();u[name]=u[cols].max(axis=1).where(u[cols].notna().all(axis=1));u=u[u[name].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
            pp={id:prev.fit_pred(tr,va,S+cc,name,'binary','linear') for id,cc in {'B0':[],'B5':[fcol]}.items()};paired(domain,name,'binary','linear',tr,va,pp,[('B0','B5')],'cumulative')
    for domain in ['score','reach','strikeout']:
        u=elig[elig[[f'J_Y_{domain}_{k}' for k in range(1,11)]].notna().all(axis=1)]
        for h in [1,3,5,10]:
            target=f'J_Y_{domain}_{h}';tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
            pp={id:prev.fit_pred(tr,va,S+cc,target,'binary','linear') for id,cc in {'B0':[],'B5':[fcol]}.items()};paired(domain,target,'binary','linear',tr,va,pp,[('B0','B5')],'h10_common')
    # Same 20 complete PA coverage, 20 independent lags vs truncated exponential and true prefix.
    for name,target,kind in TARGETS[:3]:
        u=elig[elig.fixed_20.notna()&elig.exp20_08.notna()&elig[target].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        pp={id:prev.fit_pred(tr,va,S+cc,target,kind,'linear') for id,cc in {'B0':[],'fixed20':['fixed_20'],'exp20':['exp20_08'],'lags20':[f'lag_{k}' for k in range(1,21)]}.items()};paired(name,target,kind,'linear',tr,va,pp,[('B0','fixed20'),('B0','exp20'),('B0','lags20'),('exp20','lags20')],'same20')
    r=pd.DataFrame(res);r['q_value']=r.groupby('comparison_family').p_value.transform(old.bh);r['decision']=np.where(r.q_value.lt(.05)&r.ci_high.lt(0),'improved',np.where(r.q_value.lt(.05)&r.ci_low.gt(0),'worse','unconfirmed'));save(r,o,'prediction_comparisons.csv');save(r[r.comparison_family.str.contains('ablation')],o,'ablation.csv');save(perf,o,'prediction_performance.csv');save(obs,o,'prediction_cohorts.csv')
    a=pd.DataFrame(assoc);a['q_value']=a.groupby('domain').p_value.transform(old.bh);save(a,o,'statistical_persistence.csv')
    pd.concat(points).to_csv(o/'paired_predictions.csv.gz',index=False);pd.concat(pred_h).to_csv(o/'fixed_origin_predictions.csv.gz',index=False)
    d[KEY+['residual_history']].to_csv(o/'forward_residual_history.csv.gz',index=False)
def main():
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);a.add_argument('--stage',choices=['prepare','resume_prepare','fit'],required=True);x=a.parse_args()
    if x.stage=='prepare':v,c=plan(x.output);synthetic(x.output);prepare(v,c,x.output)
    elif x.stage=='resume_prepare':
        c=json.loads((x.output/'analysis_contract.json').read_text());v=pd.read_csv(x.output/'allowed_games.csv');assert not (x.output/'prepared_temporal.joblib').exists();prepare(v,c,x.output)
    else:
        c=json.loads((x.output/'analysis_contract.json').read_text());d=joblib.load(x.output/'prepared_temporal.joblib');assert set(d.game_pk)<=set(pd.read_csv(x.output/'allowed_games.csv').game_pk);fit(d,x.output,c)
if __name__=='__main__':main()
