"""K-R3-8: registered full formula comparisons, strict temporal conditioning."""
import argparse,json,subprocess,platform,hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import sklearn
from scipy.stats import norm
from scipy.special import expit,logit
from sklearn.linear_model import LogisticRegression,PoissonRegressor,Ridge
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.metrics import r2_score
from threadpoolctl import threadpool_limits
import run_phase_k_r3_7 as t
import run_phase_k_r3_6 as pre
import run_phase_k_r3_3 as old
from history_models.design import HSETS

BASE=t.BASE;P=BASE/'phase_k_r3_7_temporal_momentum_design_20261224';P6=t.P;R=t.R;KEY=t.KEY;SEED=t.SEED
RHOS=[0,.25,.5,.7,.8,.9,.95,.98,1];ALPHAS=[0,.25,.5,.75,1]
S=t.S+['bat_score_before','fld_score_before','stand_R','throws_R','prior_bf','batter_prior_XBH','pitcher_prior_hit_rate','pitcher_prior_3d_pitches','pitcher_prior_1d_appearances']
H=list(dict.fromkeys([x for x in HSETS['H5'] if not x.startswith(('h_wpa_','h_we_change_','h_re24_'))]))
TARGETS=[('score','J_Y_score_1','binary'),('reach','J_Y_reach_1','binary'),('strikeout','J_Y_strikeout_1','binary'),('batter_action','Y_first_pitch_swing','binary'),('pitcher_action','Y_avg_velocity','continuous'),('runs','J_Y_runs_1','count'),('score_half','Y_current_half_inning_score_flag','binary'),('score_next_attack','Y_next_offensive_inning_score_flag','binary'),('reach_count3','reach_count3','count'),('K_count3','K_count3','count'),('score_any5','score_any5','binary'),('swing_rate','swing_rate','continuous'),('chase_rate','chase_rate','continuous'),('zone_swing_rate','zone_swing_rate','continuous'),('whiff_rate','whiff_rate','continuous'),('strike_rate','strike_rate','continuous'),('FF_share','FF_share','continuous')]
MAIN=[x[0] for x in TARGETS[:5]]
def save(d,o,n):pd.DataFrame(d).to_csv(o/n,index=False)
def rn(x):return format(x,'g')
def loss(y,p,k):
    l=old.losses(np.asarray(y,float),np.asarray(p,float),k)
    return np.sqrt(l.mean()) if k=='continuous' else l.mean()
def boot(y,p0,p1,groups,k,rep=1000):
    y=np.asarray(y,float);x=old.losses(y,p0,k);z=old.losses(y,p1,k);_,ix=np.unique(np.asarray(groups).astype(str),return_inverse=True);n=ix.max()+1
    cnt=np.bincount(ix);a=np.bincount(ix,weights=x);b=np.bincount(ix,weights=z)
    draw=np.random.default_rng(SEED).integers(n,size=(rep,n));den=cnt[draw].sum(1);aa=a[draw].sum(1)/den;bb=b[draw].sum(1)/den
    s=x.mean();h=z.mean()
    if k=='continuous':aa=np.sqrt(aa);bb=np.sqrt(bb);s=np.sqrt(s);h=np.sqrt(h)
    diff=bb-aa;effect=h-s;se=diff.std(ddof=1)
    return dict(s_loss=s,h_loss=h,difference=effect,relative_improvement=-effect/s if s else np.nan,ci_low=np.quantile(diff,.025),ci_high=np.quantile(diff,.975),p_value=2*norm.sf(abs(effect/se)) if se else np.nan,clusters=n,bootstrap=rep,boot_improvement=np.mean(diff<0),boot_worsening=np.mean(diff>0),MDE80=2.802*se,relative_CI_low=np.quantile(diff,.025)/s if s else np.nan,relative_CI_high=np.quantile(diff,.975)/s if s else np.nan)
def plan(o):
    assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_18'
    assert subprocess.run(['git','merge-base','--is-ancestor','development_17','HEAD']).returncode==0
    o.mkdir(parents=True,exist_ok=False)
    v=pd.read_csv(P/'allowed_games.csv');sp=pd.read_csv(BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split'])
    assert sp.game_pk.is_unique and sp.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364,'test':360}
    assert v.game_pk.is_unique and len(v.merge(sp,on=['game_pk','dataset_split']))==2069 and not set(v.game_pk)&set(sp.loc[sp.dataset_split.eq('test'),'game_pk'])
    prev=json.loads((P/'analysis_contract.json').read_text());a=json.loads((P/'final_audit.json').read_text());assert a['final360_content_reads']==0 and a['main_comparisons']==140 and a['independent_audit_failed']==0
    for group in ['protected','upstream']:
        for name,h in prev[group].items():assert old.sha(Path(name))==h
    hashes={str(f):old.sha(f) for f in P.rglob('*') if f.is_file()}
    prior=json.loads((P6/'analysis_contract.json').read_text())
    for name,h in prior['inputs'].items():assert old.sha(Path(name))==h
    c=dict(branch='development_18',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),seed=SEED,split={'train':1705,'validation':364,'protected':360},reference_through=prev['reference_through'],reference='RE/LI initial 328 games, fixed before postreference; fixed reproduction N02 early scales; new alpha/rho CV fold scale from fold training only, applied to calibration-safe event values; no warmup predictors',S=S,H=H,main=MAIN,rhos=RHOS,alphas=ALPHAS,selection='2 expanding folds; equal domain relative loss, stage 1 alpha fixed rho .7, stage 2 rho fixed alpha .5, joint grid 5x5 for score and selected region, continuous score bounded finite 20 PA; all decisions train only',main_family='B00/B01/B03-B08/B16-B19 primary, 5 representative domains, both families, B07 vs B00/B01/B16 vs B01 and single/lag/decomposition contrasts; other outcomes secondary; h1-5 and 6-10 separate; no postvalidation tuning',bootstrap=1000,threshold='train q90 of fixed N06 post-home; off .5; compare fixed q75/q90 and 3 confirmations',effect_bound='no established equivalence margin; report relative loss CI and MDE80; sensitivity 0.1%,0.5%,1% not adopted thresholds',scope='postreference strict origin, core, five known completed PA common; time and residual common subsets; 20 complete same-information sensitivity; outcome-specific denominators',protected=hashes,upstream=prior['inputs'],versions={'python':platform.python_version(),'pandas':pd.__version__,'numpy':np.__version__,'sklearn':sklearn.__version__})
    (o/'analysis_contract.json').write_text(json.dumps(c,indent=2));v.to_csv(o/'allowed_games.csv',index=False);return v,c
def prepare(v,c,o):
    ids=set(v.game_pk);d=joblib.load(P/'prepared_temporal.joblib');assert set(d.game_pk)<=ids and d.game_date.gt(c['reference_through']).all()
    d=d.sort_values(['game_pk','first_order']).reset_index(drop=True)
    # Sealed train and validation PA/pitch sources were verified before reading.
    pa=[];ps=[]
    for split in ['train','validation']:
        a,b,n=joblib.load(R/f'07_shy_reconstruction/v3/{split}_reconstructed.joblib')
        assert set(a.game_pk)==set(v.loc[v.dataset_split.eq(split),'game_pk'])
        assert set(b.game_pk)<=set(a.game_pk) and set(n.game_pk)<=set(a.game_pk)
        cols=KEY+['bat_score_before','fld_score_before','stand','p_throws','Y_current_half_inning_score_flag','Y_next_offensive_inning_score_flag']+H+[f'K_{kind}_1_{x}' for kind in ['swing','chase','zone_swing','whiff','FF_share'] for x in ['num','den']]
        pa.append(a[list(dict.fromkeys(cols))].copy())
        g=b[b.type.isin(['B','S','X'])].copy();g['strike']=g.type.isin(['S','X']).astype(int);g=g.groupby(KEY).strike.agg(['sum','count']).reset_index();g['strike_rate']=g['sum']/g['count'];ps.append(g[KEY+['strike_rate','count']].rename(columns={'count':'strike_den'}))
    a=pd.concat(pa,ignore_index=True);assert not a.duplicated(KEY).any()
    cols=KEY+[x for x in a.columns if x not in d.columns]
    d=d.merge(a[cols],on=KEY,how='left',validate='one_to_one').merge(pd.concat(ps),on=KEY,how='left',validate='one_to_one')
    d['stand_R']=d.stand.eq('R').astype(float).where(d.stand.notna());d['throws_R']=d.p_throws.eq('R').astype(float).where(d.p_throws.notna())
    d['prior_bf']=d.groupby('appearance_id').completed.cumsum()-d.completed.astype(int)
    # Earlier-date skill: use all completed PA in the protected train/validation event universe, no same-day results.
    all0=joblib.load(P6/'prepared.joblib');assert set(all0.game_pk)==ids
    x=all0[all0.completed].copy();x['XBH']=x.pa_result.isin(['double','triple','home_run']).astype(int);x['hit']=x.pa_result.isin(['single','double','triple','home_run']).astype(int)
    for actor,y,name in [('batter_id','XBH','batter_prior_XBH'),('pitcher_id','hit','pitcher_prior_hit_rate')]:
        a=x.groupby([actor,'game_date'])[y].agg(['size','sum']).reset_index().sort_values([actor,'game_date'])
        a['n']=a.groupby(actor)['size'].cumsum()-a['size'];a['prior']=a.groupby(actor)['sum'].cumsum()-a['sum'];a[name]=a.prior/a.n.replace(0,np.nan)
        d=d.merge(a[[actor,'game_date',name]],on=[actor,'game_date'],how='left',validate='many_to_one')
    ph=pd.read_csv(R/'05_reconstructed_datasets_v2/pitcher_appearance_history.csv.gz',usecols=['game_pk','appearance_id','prior_date','prior_3d_pitches','prior_1d_appearances']);assert set(ph.game_pk)<=ids
    ph=ph.rename(columns={'prior_date':'prior_date_check','prior_3d_pitches':'pitcher_prior_3d_pitches','prior_1d_appearances':'pitcher_prior_1d_appearances'})
    d=d.merge(ph,on=['game_pk','appearance_id'],how='left',validate='many_to_one');good=pd.to_datetime(d.prior_date_check,errors='coerce').lt(pd.to_datetime(d.game_date))
    for z in ['pitcher_prior_3d_pitches','pitcher_prior_1d_appearances']:d[z]=d[z].where(good)
    for k in ['swing','chase','zone_swing','whiff','FF_share']:
        n=d[f'K_{k}_1_num'];den=d[f'K_{k}_1_den'];d['FF_share' if k=='FF_share' else k+'_rate']=n/den.where(den.gt(0))
    for k,name in [('reach','reach_count3'),('strikeout','K_count3')]:d[name]=d[[f'J_Y_{k}_{j}' for j in range(1,4)]].sum(axis=1,min_count=3)
    k=[f'J_Y_score_{j}' for j in range(1,6)];d['score_any5']=d[k].max(axis=1).where(d[k].notna().all(axis=1))
    # Common W/R observed segment; calculate fixed-clock paired histories separately then combine.
    out=[]
    for game,x in d.groupby('game_pk',sort=False):
        sign=x.home_sign.to_numpy();step=x.completed.astype(int).to_numpy();w=x.W.to_numpy()*sign;r=x.R.to_numpy()*sign;known=np.isfinite(w)&np.isfinite(r);w=np.where(known,w,np.nan);r=np.where(known,r,np.nan)
        z=pd.DataFrame(index=x.index)
        for rho in RHOS:
            for name,arr in [('W',w),('R',r)]:
                pr,post,b=t.recur(arr,rho,step)
                z[f'{name}_rho{rn(rho)}']=pr*sign
                if rho==.7:z[f'{name}_norm07']=pr*sign/np.r_[np.nan,b[:-1]]
        # Exact paired lag vectors using same 5/20 completed PA buckets and interim runner-only bundles.
        lagsW=np.full((len(x),20),np.nan);lagsR=lagsW.copy()
        for j in range(len(x)):
            if not known[:j].any():continue
            i=j-1;age=0;bs=np.zeros((2,20));seen=np.zeros(20,bool)
            while i>=0 and age<20 and known[i]:
                bs[:,age]+=[w[i]*sign[j],r[i]*sign[j]];seen[age]=True;age+=step[i];i-=1
            lagsW[j,seen]=bs[0,seen];lagsR[j,seen]=bs[1,seen]
        for j in range(20):z[f'WL{j+1}']=lagsW[:,j];z[f'RL{j+1}']=lagsR[:,j]
        for k in [1,3,5,10,20]:
            for name,arr in [('W',lagsW),('R',lagsR)]:z[f'{name}_fixed{k}']=np.sum(arr[:,:k],axis=1)
        z['WPA_only_full']=t.recur(x.W.to_numpy()*sign,1,step)[0]*sign
        z['RE_only_full']=t.recur(x.R.to_numpy()*sign,1,step)[0]*sign
        # Additional LI variants on common paired segment, before target.
        L=x.LI.to_numpy();z['LI_both_linear']=t.recur((w+r)/2*L,.7,step)[0]*sign;z['LI_both_square']=t.recur((w+r)/2*L**2,.7,step)[0]*sign
        out.append(z)
    d=pd.concat([d,pd.concat(out).sort_index()],axis=1)
    d['N06']=.5*(d['W_rho0.7']+d['R_rho0.7']);d['N06_norm']=.5*(d.W_norm07+d.R_norm07);d['N06_ema']=.3*d.N06
    for k in [1,3,5,10,20]:
        for name in ['W','R']:d[f'{name}_fixed{k}']=d[f'{name}_fixed{k}'].where(d[f'fixed_{k}'].notna())
    d['N05']=.5*(d.W_fixed5+d.R_fixed5);d['N01']=d.W_fixed5;d['N02']=d.R_fixed5
    # Rebuild residual strictly from post-reference forward predictions produced in prior audited stage.
    re=pd.read_csv(P/'forward_residual_history.csv.gz');assert set(re.game_pk)<=ids;d=d.merge(re,on=KEY,how='left',validate='one_to_one')
    # Prior H5 excludes historical RE/WPA where fold reference availability cannot be certified.
    assert all(z in d for z in S+H)
    d['eligible']=d.valid_origin&d.completed&d.core_analysis_eligible.eq(True)&d.fixed_5.notna()&d.N05.notna()&d.N06.notna()
    save([dict(split=k,all_rows=len(x),games=x.game_pk.nunique(),completed=int(x.completed.sum()),core=int(x.core_analysis_eligible.eq(True).sum()),valid_origin=int(x.valid_origin.sum()),known_C=int(x.C.notna().sum()),known_five=int(x.N05.notna().sum()),eligible=int(x.eligible.sum()),known_twenty=int(x.W_fixed20.notna().sum()),time_known=int(x['time_5'].notna().sum())) for k,x in d.groupby('dataset_split')],o,'data_audit.csv')
    miss=[]
    for split,x in d.groupby('dataset_split'):
        for col in S+H+[z[1] for z in TARGETS]:
            miss.append(dict(split=split,col=col,n=len(x),missing=x[col].isna().sum(),rate=x[col].isna().mean()))
    save(miss,o,'missingness.csv')
    joblib.dump(d,o/'prepared_full.joblib',compress=1)

def design(tr,va,S0=S):
    # Existing column preprocessing is fit only on current training fold, then shared by comparison.
    prep=old.model(S0,'linear','binary').named_steps['pre']
    a=prep.fit_transform(old.matrices(tr,S0));b=prep.transform(old.matrices(va,S0))
    return np.asarray(a,np.float32),np.asarray(b,np.float32)
def matrix(tr,va,a,b,extra):
    if not extra:return a,b
    x=tr[extra].apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan).to_numpy();y=va[extra].apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan).to_numpy()
    imp=SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True);x=imp.fit_transform(x);y=imp.transform(y);sc=StandardScaler();x=sc.fit_transform(x);y=sc.transform(y)
    return np.column_stack((a,x)).astype(np.float32),np.column_stack((b,y)).astype(np.float32)
def fit_arrays(a,b,y,k,family='linear',strong=False):
    if family=='linear':
        model=LogisticRegression(C=.1 if strong else 1,max_iter=250,random_state=SEED) if k=='binary' else PoissonRegressor(alpha=1 if strong else .1,max_iter=250) if k=='count' else Ridge(alpha=10 if strong else 1)
    else:
        opts=dict(max_iter=80,max_leaf_nodes=7,min_samples_leaf=40,l2_regularization=50 if strong else 10,early_stopping=False,random_state=SEED)
        model=HistGradientBoostingClassifier(**opts) if k=='binary' else HistGradientBoostingRegressor(loss='poisson' if k=='count' else 'squared_error',**opts)
    with threadpool_limits(limits=3):model.fit(a,np.asarray(y,float));return model.predict_proba(b)[:,1] if k=='binary' else model.predict(b)
def predict(tr,va,cols,target,k,family='linear',ab=None,strong=False):
    a,b=design(tr,va) if ab is None else ab;x,y=matrix(tr,va,a,b,cols);return fit_arrays(x,y,tr[target],k,family,strong)
def selected_feature(d,rho,alpha,scaleW=1.,scaleR=1.):
    return alpha*d[f'W_rho{rn(rho)}']*scaleW+(1-alpha)*d[f'R_rho{rn(rho)}']*scaleR
def select(d,o,c):
    # Use fold-specific training-only scale ratios relative to fixed warmup units.
    elig=d[d.eligible].copy();dates=sorted(elig.loc[elig.dataset_split.eq('train'),'game_date'].unique());blocks=np.array_split(dates,5)
    rows=[];scale=[];grids=list(dict.fromkeys([(a,.7) for a in ALPHAS]+[(.5,r) for r in RHOS]+[(a,r) for a in ALPHAS for r in [.25,.5,.7,.9,1]]))
    for domain,target,k in TARGETS[:5]:
        for fold,block in enumerate(blocks[3:],start=3):
            tr=elig[elig.dataset_split.eq('train')&elig.game_date.lt(block[0])&elig[target].notna()].copy();va=elig[elig.game_date.isin(block)&elig[target].notna()].copy()
            sw=1/tr.W.std(ddof=0);sr=1/tr.R.std(ddof=0);scale.append(dict(domain=domain,fold=fold,W_multiplier=sw,R_multiplier=sr,fit_through=tr.game_date.max(),validation_from=va.game_date.min()))
            ab=design(tr,va);base=predict(tr,va,[],target,k,ab=ab);ls=loss(va[target],base,k)
            for alpha,rho in grids:
                tr['candidate']=selected_feature(tr,rho,alpha,sw,sr);va['candidate']=selected_feature(va,rho,alpha,sw,sr)
                pp=predict(tr,va,['candidate'],target,k,ab=ab);z=loss(va[target],pp,k);rows.append(dict(domain=domain,fold=fold,alpha=alpha,rho=rho,loss=z,baseline=ls,relative_loss=z/ls-1,train=len(tr),evaluation=len(va)))
        print('parameter CV',domain,flush=True)
    cv=pd.DataFrame(rows);save(cv,o,'parameter_cv.csv');save(scale,o,'fold_scales.csv')
    g=cv.groupby(['domain','alpha','rho']).relative_loss.mean().reset_index();chosen=g.sort_values(['domain','relative_loss','alpha','rho']).groupby('domain').head(1)
    shared=g.groupby(['alpha','rho']).relative_loss.mean().reset_index().sort_values(['relative_loss','alpha','rho']).iloc[0]
    chosen['shared_alpha']=shared.alpha;chosen['shared_rho']=shared.rho;chosen['shared_relative_loss']=shared.relative_loss
    save(chosen,o,'selected_parameters.csv');return chosen
def model_spec(d,chosen,domain):
    shared=chosen.iloc[0];p=chosen[chosen.domain.eq(domain)]
    a=p.alpha.iloc[0] if len(p) else shared.shared_alpha;r=p.rho.iloc[0] if len(p) else shared.shared_rho
    train=d[d.eligible&d.dataset_split.eq('train')];sw=1/train.W.std(ddof=0);sr=1/train.R.std(ddof=0)
    d['N08_shared']=selected_feature(d,shared.shared_rho,shared.shared_alpha,sw,sr);d['N08_domain']=selected_feature(d,r,a,sw,sr)
    oldrho={'score':.7,'reach':.25,'strikeout':1.,'batter_action':.8,'pitcher_action':.98}.get(domain,.7)
    d['N07_old']=selected_feature(d,oldrho,.5);d['N07_new']=selected_feature(d,r,.5,sw,sr)
    for alpha in ALPHAS:d['alpha_'+rn(alpha)]=selected_feature(d,.7,alpha)
    for k in [1,3,10,20]:d[f'N05_{k}']=.5*(d[f'W_fixed{k}']+d[f'R_fixed{k}'])
    d['N05_mean']=d.N05/5;d['N05_positive']=d.positive5;d['N05_negative']=d.negative5
    d['N19_linear']=d.linear_kernel;d['N19_power']=d.power_kernel;d['N19_gaussian']=d.gaussian_kernel
    models={'B00':[],'B01':H,'B02':['N05_1'],'B03':['N01'],'B04':['N02'],'B05':['rho_1'],'B06':['N05'],'B07':['N06'],'B08':['W_rho0.7','R_rho0.7'],'B09':['LI_08'],'B10':['state_joint','state_C_08'],'B11':['asym_0.5_0.9_pos','asym_0.5_0.9_neg'],'B12':['off_all','def_all'],'B14':['event_08'],'B16':H+['N06'],'B17':[f'{x}L{k}' for x in ['W','R'] for k in range(1,6)],'B18':['W_rho0.7','R_rho0.7','prior_we','prior_re','prior_li'],'B19':['WE_U','RE_sq','LI_sqrt','U_RE']}
    extras={'N04_25':['alpha_0.25'],'N04_75':['alpha_0.75'],'N05_1':['N05_1'],'N05_3':['N05_3'],'N05_10':['N05_10'],'N05_20':['N05_20'],'N05_mean':['N05_mean'],'N05_posneg':['N05_positive','N05_negative'],'N05_abs':['abs5'],'N06_norm':['N06_norm'],'N06_ema':['N06_ema'],'N07_old':['N07_old'],'N07_new':['N07_new'],'N08_shared':['N08_shared'],'N08_domain':['N08_domain'],'N10_Wfast':['W_rho0.5','R_rho0.9'],'N10_Rfast':['W_rho0.9','R_rho0.5'],'N11_W':['WLI_08'],'N11_both':['bothLI_08'],'N11_linear':['LI_both_linear'],'N11_square':['LI_both_square'],'N11_log':['logLI_08'],'N11_clip':['clipLI_08'],'N11_independent':['W_rho0.7','R_rho0.7','prior_li'],'N12':['state_C_08'],'N13_margin':['state_margin'],'N13_LI':['state_LI'],'N13_WE':['state_WE'],'N13_RE':['state_RE'],'N13_joint':['state_joint'],'N14_equal':['asym_0.8_0.8_pos','asym_0.8_0.8_neg'],'N14_reverse':['asym_0.9_0.5_pos','asym_0.9_0.5_neg'],'N14_net':['asym_0.5_0.9_net'],'N15_own':['off_own','def_own'],'N15_transfer':['transfer_off','transfer_def'],'N15_reset':['half_reset'],'N15_partial':['half_partial'],'N17_fixed':['event_fixed'],'N19_linear':['N19_linear'],'N19_power':['N19_power'],'N19_gaussian':['N19_gaussian'],'N01_latest':['W_fixed1'],'N01_cum':['W_rho1'],'N01_exp':['W_rho0.7'],'N02_latest':['R_fixed1'],'N02_cum':['R_rho1'],'N02_exp':['R_rho0.7'],'same5_W_R':['W_fixed5','R_fixed5']}
    return models,extras
def evaluate(d,o,c):
    chosen=pd.read_csv(o/'selected_parameters.csv');r=[];perf=[];pts=[];cohort=[];specs=[];sub=[]
    core=['B00','B01','B03','B04','B05','B06','B07','B08','B16','B17','B18','B19']
    for domain,target,k in TARGETS:
        models,extras=model_spec(d,chosen,domain);variants={**models,**(extras if domain in ['score','reach','strikeout'] else {k0:extras[k0] for k0 in ['N07_new','N08_shared','N08_domain','N10_Wfast','N10_Rfast','N05_posneg']})}
        if domain not in MAIN and domain!='runs':variants={k0:v for k0,v in variants.items() if k0 in ['B00','B01','B03','B04','B06','B07','B08','B16','B17','B18','B19','B09','B10','B11','B12']}
        u=d[d.eligible&d[target].notna()];tr=u[u.dataset_split.eq('train')];va=u[u.dataset_split.eq('validation')]
        if len(tr)<100 or len(va)<100:continue
        cohort.append(dict(domain=domain,target=target,kind=k,train=len(tr),validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique()))
        for fam in ['linear','hist']:
            ab=design(tr,va);vv=variants if fam=='linear' else {name:cols for name,cols in variants.items() if (name in models or name in ['N08_shared','N08_domain']) and (domain in MAIN+['runs'] or name in core)}
            pred={}
            for name,cols in vv.items():
                pp=predict(tr,va,cols,target,k,fam,ab);pred[name]=pp;specs.append(dict(domain=domain,target=target,family=fam,model=name,features='|'.join(cols)))
                met=old.summary_pred(va[target].to_numpy(float),pp,k)
                if k=='continuous':met['R2']=r2_score(va[target],pp)
                if k=='binary':
                    yy=va[target].to_numpy();logits=logit(np.clip(pp,1e-6,1-1e-6))
                    with threadpool_limits(limits=2):cal=LogisticRegression(C=1e6).fit(logits.reshape(-1,1),yy)
                    met['calibration_slope']=cal.coef_[0,0];met['calibration_intercept']=cal.intercept_[0]
                perf.append(dict(domain=domain,target=target,family=fam,model=name,**met))
                if name in models or name in ['N08_shared','N08_domain']:
                    z=va[KEY+['game_date','inning','margin','LI','base','home_batting','official_starter','batting_team_id','pitcher','batter']].copy();z['domain']=domain;z['target']=target;z['family']=fam;z['model']=name;z['Y']=va[target];z['prediction']=pp;pts.append(z)
            for a,b,typ in [('B00',name,'primary' if name in core else 'supplementary') for name in pred if name!='B00']+[(a,b,'primary' if (a,b) in [('B01','B07'),('B01','B16'),('B03','B07'),('B04','B07'),('B06','B07'),('B07','B08'),('B07','B17'),('B19','B07')] else 'ablation') for a,b in [('B01','B07'),('B01','B16'),('B03','B07'),('B04','B07'),('B06','B07'),('B07','B08'),('B07','B17'),('B19','B07'),('B02','B05'),('B05','B06'),('B07','B09'),('B07','B10'),('B07','B11'),('B07','B12'),('B07','B14'),('B08','B18'),('B07','N08_shared'),('B07','N08_domain'),('N14_equal','B11'),('B12','N15_transfer'),('B08','N10_Wfast'),('B08','N10_Rfast'),('B06','same5_W_R')] if a in pred and b in pred]:
                group=typ if domain in MAIN else 'additional_'+typ
                r.append(dict(domain=domain,target=target,kind=k,family=fam,baseline=a,model=b,comparison_family=group,train=len(tr),validation=len(va),**boot(va[target],pred[a],pred[b],va.game_pk,k)))
            if domain in MAIN and fam=='linear':
                # Time and forward residual have their own identical comparison cohorts.
                for name,col in [('B13','time_5'),('B15','residual_history')]:
                    uu=u[u[col].notna()];a=uu[uu.dataset_split.eq('train')];b=uu[uu.dataset_split.eq('validation')]
                    if len(a)<100 or len(b)<100:continue
                    ab0=design(a,b);p0=predict(a,b,[],target,k,ab=ab0);pf=predict(a,b,['N06'],target,k,ab=ab0);p1=predict(a,b,[col],target,k,ab=ab0);p2=predict(a,b,['N06',col],target,k,ab=ab0)
                    for base,model,x,y in [('B00',name,p0,p1),('B07',name,pf,p1),('B07',name+'_mixed',pf,p2)]:r.append(dict(domain=domain,target=target,kind=k,family=fam,baseline=base,model=model,comparison_family='availability_sensitivity',train=len(a),validation=len(b),**boot(b[target],x,y,b.game_pk,k)))
        save(r,o,'partial_comparisons.csv');print('domain',domain,len(tr),len(va),flush=True)
    rr=pd.DataFrame(r);rr['q_value']=rr.groupby('comparison_family').p_value.transform(old.bh);rr['decision']=np.where(rr.q_value.lt(.05)&rr.ci_high.lt(0),'improved',np.where(rr.q_value.lt(.05)&rr.ci_low.gt(0),'worse','unconfirmed'))
    save(rr,o,'prediction_comparisons.csv');save(perf,o,'prediction_performance.csv');save(cohort,o,'prediction_cohorts.csv');save(specs,o,'model_specifications.csv');pd.concat(pts,ignore_index=True).to_csv(o/'paired_predictions.csv.gz',index=False)
def main():
    a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);a.add_argument('--stage',choices=['prepare','resume_prepare','select','evaluate'],required=True);x=a.parse_args()
    if x.stage=='prepare':v,c=plan(x.output);prepare(v,c,x.output)
    elif x.stage=='resume_prepare':
        c=json.loads((x.output/'analysis_contract.json').read_text());v=pd.read_csv(x.output/'allowed_games.csv');assert not (x.output/'prepared_full.joblib').exists();prepare(v,c,x.output)
    else:
        c=json.loads((x.output/'analysis_contract.json').read_text());d=joblib.load(x.output/'prepared_full.joblib');assert set(d.game_pk)<=set(pd.read_csv(x.output/'allowed_games.csv').game_pk)
        if x.stage=='select':select(d,x.output,c)
        else:evaluate(d,x.output,c)
if __name__=='__main__':main()
