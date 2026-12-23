"""K-R3-6: composite play values and forward-only preliminary prediction."""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys, platform
import numpy as np
import pandas as pd
import joblib
import sklearn
from scipy.special import expit
from sklearn.metrics import log_loss, r2_score
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import run_phase_k_r3_3 as old
sys.path.insert(0, str(Path('src').resolve()))
from history_models.design import HSETS

BASE = old.BASE
PREV = old.OLD
PREVIOUS = BASE/'phase_k_r3_3_pitcher_hypothesis_analysis_20261223_r3'
SEED = 20261204
S = ['inning','half','margin','outs','base','venue','pitcher','batter','WE','RE','LI','pitcher_pitch_count_before','home_batting']
H = [c for c in HSETS['H1'] if not c.startswith(('h_wpa_', 'h_we_change_', 'h_re24_'))]
KEY = ['game_pk','at_bat_number']
FORMULAS = ['F01','F02','F03-A','F03-B','F03-C','F03-D','F03-E','F04-A','F04-B','F04-C','F04-D','F04-E','F05-A','F05-B','F05-B2','F05-C','F05-WE','F05-RE','F07','F08','F06-r05','F06-r08','F06-r1','F04-floor','F04-clip','LI-independent','LI-interactions','N01','N03','N04','N05','N06']+[f'W06-{g}' for g in [0,.25,.5,1,1.5,2]]+['W05']
TARGETS = [('score','J_Y_score_1','binary'),('reach','J_Y_reach_1','binary'),('strikeout','J_Y_strikeout_1','binary'),('batter_action','Y_first_pitch_swing','binary'),('pitcher_action','Y_avg_velocity','continuous'),('runs','J_Y_runs_1','count')]
BMODELS = ['B0','B1','B2','B3','B4','B5','B6','B7','B8','B9','B10','B11']
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(d,o,n):
    pd.DataFrame(d).to_csv(o/n,index=False)
def assert_scope(d,ids):
    assert set(d.game_pk.unique())<=ids
    return d
def plan(o):
    assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='development_16'
    assert subprocess.run(['git','merge-base','--is-ancestor','development_15','HEAD']).returncode==0
    o.mkdir(parents=True,exist_ok=False)
    s=pd.read_csv(BASE/'metric_build_20261127/game_split_2026.csv',usecols=['game_pk','dataset_split'])
    assert s.game_pk.is_unique and s.dataset_split.value_counts().to_dict()=={'train':1705,'validation':364,'test':360}
    v=pd.read_csv(PREV/'02_venue_repair/venue_reconstructed.csv',usecols=['game_pk','dataset_split','game_date'])
    assert set(v.game_pk)==set(s.loc[s.dataset_split.ne('test'),'game_pk'])
    assert v[['game_pk','dataset_split']].merge(s, on=['game_pk','dataset_split']).shape[0]==2069
    inputs=[PREV/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',PREV/'05_reconstructed_datasets_v2/pitcher_appearances.csv.gz',PREV/'06_metric_recalculation/v2/event_metrics_recalculated.csv.gz',*[PREV/f'07_shy_reconstruction/v3/{s}_reconstructed.joblib' for s in ['train','validation']]]
    prior=json.loads((PREVIOUS/'data_source_manifest.json').read_text())
    hashes={str(f):sha(f) for f in inputs}
    assert all(prior.get(k)==v for k,v in hashes.items())
    assert json.loads((PREVIOUS/'final_audit.json').read_text())['final360_content_reads']==0
    dates=sorted(v.loc[v.dataset_split.eq('train'),'game_date'].unique())
    warmup=dates[int(len(dates)*.2)-1]
    contract=dict(branch='development_16',head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),seed=SEED,warmup_through=warmup,split={'train':1705,'validation':364,'test_protected':360},reference='first 20% training dates only; immutable for all subsequent folds and validation; warmup excluded from predictive fit',unit='official at-bat event bundle, including runner-only bundles; all game previous bundles in fixed team perspective; origin before current bundle; complete 5 preceding bundles primary',S=S,H=H,formulas=FORMULAS,targets=TARGETS,primary='B1..B11 versus B0 for five main domains, linear and hist separately; B9 vs B1, B4 vs singles, B5 vs B4, B6 vs B5, B7/B8 vs B4, grouped BH; all other variants exploratory',history='5 bundles sum, 1/3/10 sensitivity; fixed rho .5,.8,1; no validation tuning',weights='score-domain forward train grid alpha 0,.25,.5,.75,1; sigmoid fixed bounded theta grid, fit by forward loss; fixed weight .5 baseline',bootstrap=300,versions={'python':platform.python_version(),'pandas':pd.__version__,'numpy':np.__version__,'sklearn':sklearn.__version__},inputs=hashes)
    (o/'analysis_contract.json').write_text(json.dumps(contract,indent=2,ensure_ascii=False))
    v.to_csv(o/'allowed_games.csv',index=False)
    return v,contract
def normalize(x,ref,method):
    mean=ref.mean(); sd=ref.std(ddof=0)
    scales={'N01':1.,'N02':sd,'N03':sd,'N04':np.sqrt(np.mean(ref**2)),'N05':ref.abs().max(),'N06':(ref.quantile(.75)-ref.quantile(.25))/1.349}
    scale=scales[method]
    if not np.isfinite(scale) or scale<1e-12: scale=sd if np.isfinite(sd) and sd>=1e-12 else np.nan
    return (x-(mean if method=='N03' else 0))/scale,scale
def li_weight(li,gamma):
    return np.ones_like(li,dtype=float) if gamma==0 else np.power(li,gamma)
def composite(w,r,alpha=.5,li=None,gamma=0,target='both'):
    g=1 if li is None else li_weight(li,gamma)
    return alpha*w*(g if target in ('both','W') else 1)+(1-alpha)*r*(g if target in ('both','R') else 1)
def synthetic(o):
    cases=pd.DataFrame([('success',.05,.5,1,.5,.4),('failure',-.05,-.5,1,.5,.4),('high success',.05,.5,4,.5,.4),('high fail',-.05,-.5,4,.5,.4),('low success',.05,.5,.1,.5,.4),('low fail',-.05,-.5,.1,.5,.4),('W dominant',.2,.1,2,.5,.4),('R dominant',.01,2,1,.5,.4),('opposite',.05,-.5,1,.5,.4),('zero',0,0,1,.5,.4),('WE0',.05,.5,1,0,.4),('WE1',.05,.5,1,1,.4),('LI0',.05,.5,0,.5,.4),('extreme',.05,.5,20,.5,.4),('missing',np.nan,.5,np.nan,.5,.4)],columns=['case','WPA','RE24','LI','WE','RE'])
    w=cases.WPA/.05;r=cases.RE24/.5;L=cases.LI;U=4*cases.WE*(1-cases.WE)
    cases['F03']=composite(w,r);cases['F04']=composite(w,r,li=L,gamma=.5);cases['F05']=composite(w,r,U);cases['W']=w;cases['R']=r
    ok=w.notna()&r.notna()
    assert np.allclose(composite(w[ok],r[ok],1),w[ok]);assert np.allclose(composite(w[ok],r[ok],0),r[ok]);assert np.allclose(composite(w[ok],r[ok],li=L[ok],gamma=0),cases.F03[ok])
    assert cases.loc[cases.case.eq('zero'),'F03'].item()==0 and np.allclose(cases.F03,.5*w+.5*r,equal_nan=True)
    assert np.allclose(composite(-w,-r),-cases.F03,equal_nan=True)
    assert (cases.loc[(w>0)&(r>0),'F04']>=0).all()
    assert (cases.loc[(w<0)&(r<0),'F04']<=0).all()
    save(cases,o,'synthetic_cases.csv')
    seq=pd.DataFrame({'case':['A','B'],'first':[-.05,.15],'second':[.15,-.05]});seq['sum']=seq['first']+seq.second;seq['positive']=seq[['first','second']].clip(lower=0).sum(axis=1);seq['negative']=-seq[['first','second']].clip(upper=0).sum(axis=1);seq['rho05']=seq['first']*.5+seq.second;save(seq,o,'synthetic_path.csv')
    rng=np.random.default_rng(SEED);rows=[];data=[]
    for beta in [0,1]:
        s=rng.normal(size=12000);h=.7*s+rng.normal(size=len(s));y=rng.binomial(1,expit(s+beta*h))
        x=np.c_[s,h];a=LogisticRegression().fit(x[:8000,:1],y[:8000]);b=LogisticRegression().fit(x[:8000],y[:8000]);z=old.boot(y[8000:],a.predict_proba(x[8000:,:1])[:,1],b.predict_proba(x[8000:])[:,1],np.arange(4000),'binary');rows.append(dict(beta=beta,**z));data.append(pd.DataFrame({'beta':beta,'S':s,'H':h,'Y':y}))
    save(rows,o,'synthetic_control.csv');pd.concat(data).to_csv(o/'synthetic_control_data.csv.gz',index=False)

def prepare(v,contract,o):
    ids=set(v.game_pk);warm=contract['warmup_through']
    e=assert_scope(pd.read_csv(PREV/'05_reconstructed_datasets_v2/pitcher_appearance_events.csv.gz',low_memory=False),ids)
    m=assert_scope(pd.read_csv(PREV/'06_metric_recalculation/v2/event_metrics_recalculated.csv.gz',usecols=['game_pk','event_id','WPA_independent','WPA_difference','event_RE_before','event_RE_after','event_RE24']),ids)
    a=assert_scope(pd.read_csv(PREV/'05_reconstructed_datasets_v2/pitcher_appearances.csv.gz',usecols=['game_pk','appearance_id','official_starter']),ids)
    assert e.event_id.is_unique and not e.duplicated(['game_pk','event_order']).any()
    e=e.merge(v,on='game_pk',validate='many_to_one').merge(m,on=['game_pk','event_id'],validate='one_to_one').merge(a,on=['game_pk','appearance_id'],how='left',validate='many_to_one').sort_values(['game_pk','event_order'])
    # Retain all official events, including runner-only and unconfirmed actions.
    e['state_change']=e.outs_before.ne(e.outs_after)|e.runs_scored.ne(0)
    for i in [1,2,3]:e['state_change']|=e[f'runner_{i}_before'].fillna(-1).ne(e[f'runner_{i}_after'].fillna(-1))
    relevant=e.is_physical_pitch|e.play_terminal|e.state_change
    q=e.loc[relevant].copy()
    q['base']=q[[f'runner_{i}_before' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
    q['after_base']=q[[f'runner_{i}_after' for i in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
    q['state']=q.outs_before.astype(str)+'_'+q.base
    q['after_state']=q.outs_after.astype(str)+'_'+q.after_base
    q['home_sign']=np.where(q.inning_half.eq('bottom'),1,-1)
    q['margin']=q.home_sign*(q.home_before-q.away_before)
    # Scoring includes runner-only events. Use exact first and last row, not first nonmissing.
    first=q.drop_duplicates(KEY).set_index(KEY);last=q.drop_duplicates(KEY,keep='last').set_index(KEY)
    grp=q.groupby(KEY,sort=False)
    u=first[['game_date','dataset_split','inning','half_id','inning_half','home_sign','margin','outs_before','base','state','home_WE_before','home_before','away_before','event_order','pitcher_id','batter_id','venue_id','official_starter','appearance_id','batting_team_id']].copy()
    u=u.rename(columns={'event_order':'first_order'})
    for col in ['home_WE_after','outs_after','after_state','event_order','home_after','away_after','pa_result','play_result']:u[col]=last[col]
    u=u.rename(columns={'event_order':'last_order'})
    u['runs']=grp.runs_scored.sum(min_count=1);u['confirmed']=grp.state_replay_confirmed.all();u['completed']=grp.pa_terminal.any();u['events']=grp.size()
    u['WPA']=u.home_sign*(u.home_WE_after-u.home_WE_before)
    u['WE']=np.where(u.home_sign.eq(1),u.home_WE_before,1-u.home_WE_before)
    u['WPA_sum']=grp.WPA_independent.sum(min_count=1)*u.home_sign
    u['WPA_observed_events']=grp.WPA_independent.count()
    # Fixed early reference: outcomes from completed regulation halves only.
    q['half_end_outs']=q.groupby('half_id').outs_after.transform('last')
    q['half_runs']=q.groupby('half_id').runs_scored.transform('sum')
    q['remaining']=q.half_runs-q.groupby('half_id').runs_scored.cumsum()+q.runs_scored
    fit=q[q.game_date.le(warm)&q.dataset_split.eq('train')&q.inning.le(9)&q.half_end_outs.eq(3)&q.state_replay_confirmed&q.outs_before.lt(3)]
    # Estimate from bundle first event only to avoid pitch-weighted RE.
    fit=fit.drop_duplicates(KEY)
    ret=fit.groupby('state').remaining.agg(['size','mean'])
    ret.to_csv(o/'RE_reference.csv')
    u['RE']=u.state.map(ret['mean']).where(u.confirmed&u.inning.le(9))
    u['RE_after']=u.after_state.map(ret['mean']).mask(u.outs_after.eq(3),0).where(u.confirmed&u.inning.le(9))
    u['RE24']=u.runs+u.RE_after-u.RE
    u['li_parent']=u.inning.clip(upper=10).astype(str)+'|'+u.margin.clip(-5,5).astype(str)+'|'+u.outs_before.astype(str)
    u['li_fine']=u.li_parent+'|'+u.base
    ref=u[u.game_date.le(warm)&u.dataset_split.eq('train')&u.completed&u.WPA.notna()]
    parent=ref.WPA.abs().groupby(ref.li_parent).mean();fine=ref.WPA.abs().groupby(ref.li_fine).agg(['size','mean']);overall=ref.WPA.abs().mean()
    n=u.li_fine.map(fine['size']).fillna(0);u['LI']=(n*u.li_fine.map(fine['mean']).fillna(0)+30*u.li_parent.map(parent).fillna(overall))/(n+30)/overall
    fine.to_csv(o/'LI_reference_fine.csv');parent.to_csv(o/'LI_reference_parent.csv');(o/'LI_reference_overall.json').write_text(json.dumps({'mean_absolute_WPA':overall}))
    q['RE_before_reference']=q.state.map(ret['mean']).where(q.state_replay_confirmed&q.inning.le(9))
    q['RE_after_reference']=q.after_state.map(ret['mean']).mask(q.outs_after.eq(3),0).where(q.state_replay_confirmed&q.inning.le(9))
    q['RE24_reference']=q.runs_scored+q.RE_after_reference-q.RE_before_reference
    q[['game_pk','event_id','event_order','at_bat_number','half_id','appearance_id','event_type','play_result','pa_terminal','state_change','home_sign','runs_scored','state_replay_confirmed','home_WE_before','home_WE_after','WPA_independent','RE_before_reference','RE_after_reference','RE24_reference']].to_csv(o/'official_event_values.csv.gz',index=False)
    # Exact telescoping on contiguous complete observations, separately for game and half.
    audits=[]
    for unit,groups in [('half',q.groupby('half_id',sort=False)),('game',q.groupby('game_pk',sort=False))]:
        for k,d in groups:
            w=d.WPA_independent; wb=d.home_WE_before;wa=d.home_WE_after
            cont=w.notna().all() and np.allclose(wb.iloc[1:],wa.iloc[:-1],atol=1e-10)
            rec=d.RE24_reference; rb=d.RE_before_reference;ra=d.RE_after_reference
            rcont=unit=='half' and rec.notna().all() and np.allclose(rb.iloc[1:],ra.iloc[:-1],atol=1e-10)
            audits.append((unit,k,len(d),cont,w.sum()- (wa.iloc[-1]-wb.iloc[0]) if cont else np.nan,rcont,rec.sum()-(ra.iloc[-1]-rb.iloc[0]+d.runs_scored.sum()) if rcont else np.nan))
    save(pd.DataFrame(audits,columns=['unit','id','events','WPA_contiguous','WPA_error','RE_contiguous','RE_error']),o,'telescope_audit.csv')
    save([dict(events=len(e),relevant_events=len(q),nonPA_bundles=int((~u.completed).sum()),completed=int(u.completed.sum()),unmatched=int((e.is_physical_pitch&~e.statcast_matched).sum()),unconfirmed=int((~e.state_replay_confirmed).sum()),bundles=len(u),WPA_known=int(u.WPA.notna().sum()),RE24_known=int(u.RE24.notna().sum()),LI_known=int(u.LI.notna().sum()))],o,'data_audit.csv')
    # Existing sealed PA targets and history; no prior RE/LI history imported.
    chunks=[]
    for split in ['train','validation']:
        pa,pitch,now=joblib.load(PREV/f'07_shy_reconstruction/v3/{split}_reconstructed.joblib')
        assert_scope(pa,set(v.loc[v.dataset_split.eq(split),'game_pk']));assert_scope(pitch,set(v.loc[v.dataset_split.eq(split),'game_pk']));assert_scope(now,set(v.loc[v.dataset_split.eq(split),'game_pk']))
        cols=KEY+['core_analysis_eligible','is_completed','pitcher_start','batter_start','pitcher_pitch_count_before','Y_current_pa_reached','Y_first_pitch_swing','Y_avg_velocity']+H+[f'J_Y_{y}_{h}' for y in ['score','reach','strikeout','runs'] for h in range(1,11)]
        chunks.append(pa[list(dict.fromkeys(cols))].copy())
    p=pd.concat(chunks,ignore_index=True)
    u=u.reset_index().sort_values(['game_pk','first_order']).merge(p,on=KEY,how='left',validate='one_to_one')
    u['half']=u.inning_half;u['outs']=u.outs_before;u['venue']=u.venue_id;u['pitcher']=u.pitcher_id;u['batter']=u.batter_id;u['home_batting']=u.home_sign.eq(1).astype(int)
    u.to_csv(o/'play_bundle_values.csv.gz',index=False)
    return u

def features(u,o,contract):
    fit=u.game_date.le(contract['warmup_through'])&u.dataset_split.eq('train')
    a=u.WPA;b=u.RE24;L=u.LI;U=4*u.WE*(1-u.WE)
    params=[];sc={}
    for n in ['N01','N02','N03','N04','N05','N06']:
        for col,x in [('WPA',a),('RE24',b)]:
            y,s=normalize(x,x[fit].dropna(),n);sc[n,col]=y
            params.append(dict(method=n,metric=col,scale=s,mean=x[fit].mean(),sign_changed=int((np.sign(x)!=np.sign(y))[x.notna()&y.notna()].sum()),zero_changed=int((x.eq(0)&y.ne(0)).sum()),std=y.std(),q99=y.abs().quantile(.99)))
    save(params,o,'normalization_comparison.csv')
    w,r=sc['N02','WPA'],sc['N02','RE24']; cap=L[fit].quantile(.99); highRE=u.RE[fit].quantile(.75)
    alpha=np.select([u.WE.lt(.1)|u.WE.gt(.9),u.inning.ge(7)&u.WE.between(.35,.65),u.RE.ge(highRE)],[.2,.8,.3],default=.5)
    alpha=pd.Series(alpha,index=u.index).where(u.WE.notna()&u.RE.notna())
    f={'F01':w,'F02':r,'F03-A':w,'F03-B':.75*w+.25*r,'F03-C':.5*(w+r),'F03-D':.25*w+.75*r,'F03-E':r}
    f.update({'F04-A':f['F03-C'],'F04-B':composite(w,r,li=L,gamma=.5,target='W'),'F04-C':composite(w,r,li=L,gamma=.5,target='R'),'F04-D':composite(w,r,li=L,gamma=.5),'F04-E':.5*w*np.sqrt(L)+.5*r*L,'F04-floor':f['F03-C']*(.5+.5*np.sqrt(L)),'F04-clip':f['F03-C']*np.sqrt(L.clip(upper=cap)),'F05-A':composite(w,r,alpha,li=L,gamma=.5),'F05-B':composite(w,r,U,li=L,gamma=.5),'F05-B2':composite(w,r,.2+.6*U,li=L,gamma=.5),'F05-WE':composite(w,r,.2+.6*U,li=L,gamma=.5),'F05-RE':composite(w,r,expit(-u.RE),li=L,gamma=.5),'F05-C':composite(w,r,expit(U-u.RE),li=L,gamma=.5),'W05':f['F03-C']*np.log1p(L)/np.log(2)})
    for gamma in [0,.25,.5,1,1.5,2]:f[f'W06-{gamma}']=f['F03-C']*li_weight(L,gamma)
    for n in ['N01','N03','N04','N05','N06']:f[n]=.5*(sc[n,'WPA']+sc[n,'RE24'])
    # Historical values are expressed in current batting team's perspective; sign changes across half innings.
    def hist(x,k=5,rho=1,directional=True):
        val=x*u.home_sign if directional else x
        res=sum(val.groupby(u.game_pk).shift(j)*rho**(j-1) for j in range(1,k+1))
        return res*u.home_sign if directional else res
    h={}
    for id,x in f.items():h[id]=hist(x)
    for k in [1,3,10]:h[f'F03-C-k{k}']=hist(f['F03-C'],k)
    for rho in [.5,.8,1]:h[f'F06-r{str(rho).replace(".","") if rho!=1 else "1"}']=hist(f['F03-C'],5,rho)
    h['F07-W']=hist(w);h['F07-R']=hist(r);h['LI_hist']=hist(L,directional=False)/5
    h['WE_hist']=hist(u.WE-.5)/5;h['RE_hist']=hist(u.RE,directional=False)/5
    h['WLI']=hist(w*np.sqrt(L));h['RLI']=hist(r*np.sqrt(L))
    # Split positive and negative relative to the target team's perspective.
    seq=pd.concat([(f['F03-C']*u.home_sign).groupby(u.game_pk).shift(j)*u.home_sign for j in range(1,6)],axis=1)
    h['F08_pos']=seq.clip(lower=0).sum(axis=1,min_count=5);h['F08_neg']=-seq.clip(upper=0).sum(axis=1,min_count=5)
    h['F08_abs']=seq.abs().sum(axis=1,min_count=5);h['F08_sd']=seq.std(axis=1).where(seq.notna().all(axis=1));h['F08_max']=seq.max(axis=1).where(seq.notna().all(axis=1));h['F08_min']=seq.min(axis=1).where(seq.notna().all(axis=1))
    h['WE_U']=U;h['RE_sq']=u.RE**2;h['LI_sqrt']=np.sqrt(L);h['U_RE']=U*u.RE
    # Refit alpha candidate from predeclared sigmoid grid on train only; feature candidates saved here.
    for t0,t1,t2 in [(0,0,0),(0,1,0),(0,0,-1),(0,1,-1),(-1,2,-.5),(1,-1,-1)]:
        id=f'sig_{t0}_{t1}_{t2}';f[id]=composite(w,r,expit(t0+t1*U+t2*u.RE),li=L,gamma=.5);h[id]=hist(f[id])
    # Exact prior half: signed sum by completed observed half; no skip over missing.
    hh=pd.DataFrame({'half':u.half_id,'game':u.game_pk,'sign':u.home_sign,'c':f['F03-C']*u.home_sign})
    hh=hh.groupby(['game','half'],sort=False).agg(n=('c','size'),nobs=('c','count'),c=('c','sum')).reset_index();hh['c']=hh.c.where(hh.n.eq(hh.nobs));hh['prev']=hh.groupby('game').c.shift();h['previous_half']=u.half_id.map(hh.set_index('half').prev)*u.home_sign
    # Prior relief appearance same defense team, available after exit only; descriptive candidate.
    ap=pd.DataFrame({'game':u.game_pk,'appearance':u.appearance_id,'sign':u.home_sign,'c':f['F03-C']}).groupby(['game','appearance'],sort=False).agg(n=('c','size'),nobs=('c','count'),c=('c','sum'),sign=('sign','first')).reset_index();ap['c']=ap.c.where(ap.n.eq(ap.nobs));ap['previous']=ap.groupby(['game','sign']).c.shift();h['previous_appearance']=u.appearance_id.map(ap.set_index('appearance').previous)
    # Formula distributions, pairwise dependence, and representative event values.
    d=pd.DataFrame(f);d=pd.concat([u[KEY+['dataset_split','game_date','inning','half_id','home_sign','margin','WE','RE','LI','WPA','RE24','home_WE_before','home_WE_after','RE_after','pa_result','play_result','appearance_id']],d],axis=1);d.to_csv(o/'bundle_formula_values.csv.gz',index=False)
    stats=[]
    for split,x in d.groupby('dataset_split'):
        for col in ['WE','RE','LI','WPA','RE24']+list(f):
            z=x[col];stats.append(dict(split=split,variable=col,n=len(z),missing=int(z.isna().sum()),mean=z.mean(),sd=z.std(),min=z.min(),q01=z.quantile(.01),median=z.median(),q99=z.quantile(.99),max=z.max()))
    save(stats,o,'metric_distributions.csv')
    corr=[];metric=['WE','WPA','RE','RE24','LI'];tmp=u.copy();tmp['abs_WPA']=tmp.WPA.abs();tmp['abs_RE24']=tmp.RE24.abs();metric+=['abs_WPA','abs_RE24'];tmp['phase']=pd.cut(tmp.inning,[0,3,6,9,99]);tmp['margin_band']=pd.cut(tmp.margin,[-100,-4,-1,0,3,100]);tmp['perspective']=tmp.home_sign
    for col in ['dataset_split','phase','margin_band','outs','base','official_starter','perspective']:
        for key,x in tmp.groupby(col,observed=True):
            for method in ['pearson','spearman']:
                a0=x[metric].corr(method=method).stack().reset_index();a0.columns=['left','right','corr'];a0['group']=col;a0['level']=str(key);a0['method']=method;a0['n']=len(x);corr.append(a0)
    save(pd.concat(corr),o,'metric_correlations.csv')
    save(pd.DataFrame({'sign_WPA':np.sign(w),'sign_RE24':np.sign(r),'near_zero':f['F03-C'].abs().lt(.05)}).value_counts(dropna=False).reset_index(name='n'),o,'cancellation.csv')
    # Representative cases chosen solely by event type and state; earliest ordered match.
    cases={'early_HR':u.pa_result.eq('home_run')&u.inning.le(3),'late_goahead_HR':u.pa_result.eq('home_run')&u.inning.ge(7)&u.margin.le(0)&(u.margin+u.runs).gt(0),'blowout_HR':u.pa_result.eq('home_run')&u.margin.ge(5),'walk':u.pa_result.eq('walk'),'hit':u.pa_result.eq('single'),'K':u.pa_result.eq('strikeout'),'DP':u.pa_result.eq('grounded_into_double_play'),'error':u.pa_result.eq('field_error'),'RISP_K':u.pa_result.eq('strikeout')&u.base.str[1:].ne('00'),'escape':u.outs_after.eq(3)&u.base.str[1:].ne('00')&u.runs.eq(0),'lead_lost':u.margin.lt(0)&(u.margin+u.runs).ge(0),'relief':u.official_starter.eq(0)&~u.appearance_id.duplicated()}
    ex=[]
    for k,mask in cases.items():
        z=d[mask&d.F03_C.notna()] if 'F03_C' in d else d[mask&d['F03-C'].notna()];ex.append(z.head(1).assign(case=k))
    save(pd.concat(ex),o,'representative_plays.csv')
    (o/'feature_parameters.json').write_text(json.dumps({'LI_clip_q99':cap,'high_RE_q75':highRE,'normalization_reference':'warmup only'}))
    return pd.concat([u,pd.DataFrame(h)],axis=1)

def model_frame(d,cols):
    return old.matrices(d,cols)
def fit_pred(tr,va,cols,target,kind,family):
    model=old.model(cols,family,kind)
    with threadpool_limits(limits=3):
        model.fit(model_frame(tr,cols),tr[target].astype(float));p=old.predict(model,model_frame(va,cols),kind)
    return p
def loss(y,p,kind):
    a=old.losses(np.asarray(y,float),p,kind);return np.sqrt(a.mean()) if kind=='continuous' else a.mean()

def evaluate(d,o,contract):
    # Enrich existing safe S with same early reference; encode home as numeric.
    d=d.copy();d['base']=d.base.astype(str);d['home_batting']=d.home_batting.astype(int)
    first_event=pd.read_csv(o/'official_event_values.csv.gz',usecols=KEY+['event_type','event_order']).drop_duplicates(KEY)
    first_event=first_event.rename(columns={'event_type':'first_type','event_order':'first_event_order'})
    d=d.merge(first_event,on=KEY,how='left',validate='one_to_one')
    assert d.first_order.eq(d.first_event_order).all()
    d['valid_origin']=d.first_type.eq('pitch') & d.pitcher_id.eq(pd.to_numeric(d.pitcher_start,errors="coerce")) & d.batter_id.eq(pd.to_numeric(d.batter_start,errors="coerce"))
    d['residual']=np.nan
    # Strict forward reach residual (warmup used solely for fit; training blocks are by date).
    train_dates=sorted(d.loc[d.dataset_split.eq('train'),'game_date'].unique())
    later=[x for x in train_dates if x>contract['warmup_through']]
    blocks=np.array_split(later,4)
    target='J_Y_reach_1'
    for block in [*blocks,sorted(d.loc[d.dataset_split.eq('validation'),'game_date'].unique())]:
        tr=d[d.dataset_split.eq('train')&d.game_date.lt(block[0])&d[target].notna()&d.completed&d.valid_origin]
        va=d[d.game_date.isin(block)&d[target].notna()&d.completed&d.valid_origin]
        d.loc[va.index,'residual']=va[target]-fit_pred(tr,va,S,target,'binary','linear')
    d['residual_history']=sum((d.residual*d.home_sign).groupby(d.game_pk).shift(j) for j in range(1,6))*d.home_sign
    # one fixed model frame per target; B10 residual availability is required in all comparisons.
    xs={'B0':[],'B1':H,'B2':['F01'],'B3':['F02'],'B4':['F03-C'],'B5':['F04-C'],'B6':['F05-A'],'B7':['F07-W','F07-R'],'B8':['F07-W','F07-R','WE_hist','RE_hist','LI_hist'],'B9':H+['F03-C'],'B10':['residual_history'],'B11':['WE_U','RE_sq','LI_sqrt','U_RE']}
    for id in ['F03-B','F03-D','F04-B','F04-D','F04-E','F04-floor','F04-clip','F05-B','F05-B2','F05-C','F05-WE','F05-RE','F06-r05','F06-r08','F06-r1','N01','N03','N04','N05','N06','W05','F03-C-k1','F03-C-k3','F03-C-k10']+[f'W06-{g}' for g in [0,.25,.5,1,1.5,2]]:xs[id]=[id]
    xs['F08']=['F08_pos','F08_neg'];xs['LI-independent']=['F07-W','F07-R','LI_hist'];xs['LI-interactions']=['F07-W','F07-R','LI_hist','WLI','RLI']
    xs['F12']=['F03-C','residual_history']
    grid=['B2','F03-B','B4','F03-D','B3'];sig=[x for x in d if x.startswith('sig_')]
    # fixed weights selected using two expanding train-only folds, common population.
    common=d.completed&d.valid_origin&d.core_analysis_eligible.eq(True)&d.game_date.gt(contract['warmup_through'])&d[['F01','F02','F05-A','residual_history']].notna().all(axis=1)
    elig=d.loc[common].copy()
    weights=[]
    for domain,target,kind in TARGETS[:5]:
        for id in grid+sig:
            cols=xs.get(id,[id]);scores=[]
            for block in blocks[2:]:
                tr=elig[elig.dataset_split.eq('train')&elig.game_date.lt(block[0])&elig[target].notna()]
                va=elig[elig.game_date.isin(block)&elig[target].notna()]
                if len(tr)<100 or len(va)<100:continue
                z=fit_pred(tr,va,S+cols,target,kind,'linear');scores.append(loss(va[target],z,kind))
            weights.append(dict(domain=domain,id=id,folds=len(scores),mean_loss=np.mean(scores) if scores else np.nan))
    weights=pd.DataFrame(weights);save(weights,o,'estimated_weights.csv')
    results=[];perf=[];points=[];counts=[];models=[]
    for domain,target,kind in TARGETS:
        use=elig[elig[target].notna()];tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')]
        if len(tr)<100 or len(va)<100:continue
        selected=weights[weights.domain.eq(domain)]
        variants=dict(xs) if domain=='score' else {k:v for k,v in xs.items() if k in BMODELS+['F12','F08']}
        if len(selected):
            wname=selected[selected.id.isin(grid)].sort_values('mean_loss').iloc[0].id
            sname=selected[selected.id.isin(sig)].sort_values('mean_loss').iloc[0].id
            variants['F03-F']=xs[wname];variants['F05-est']= [sname]
        counts.append(dict(domain=domain,target=target,train=len(tr),validation=len(va),train_games=tr.game_pk.nunique(),validation_games=va.game_pk.nunique()))
        for family in ['linear','hist']:
            chosen=variants if family=='linear' else {k:v for k,v in variants.items() if k in BMODELS}
            pred={}
            for id,extra in chosen.items():
                pred[id]=fit_pred(tr,va,list(dict.fromkeys(S+extra)),target,kind,family)
                z=old.summary_pred(va[target].to_numpy(float),pred[id],kind);z['R2']=r2_score(va[target],pred[id]) if kind=='continuous' else np.nan
                if kind=='binary':
                    bins=pd.DataFrame({'p':pred[id],'y':va[target].to_numpy()});g=bins.groupby(pd.cut(bins.p,np.linspace(0,1,11),include_lowest=True),observed=True);z['ECE']=sum(len(x)*abs(x.p.mean()-x.y.mean()) for _,x in g)/len(bins)
                perf.append(dict(domain=domain,target=target,model=id,family=family,**z))
                if id in BMODELS:
                    pt=va[KEY].copy();pt['domain']=domain;pt['family']=family;pt['model']=id;pt['Y']=va[target];pt['prediction']=pred[id];pt['M_new']=pred[id]-pred['B0'];pt['M_incremental']=pred[id]-pred['B1'] if id=='B9' else np.nan;points.append(pt)
            comparisons=[('B0',id,'primary' if id in BMODELS else 'sensitivity') for id in pred if id!='B0']
            comparisons += [(x,y,'ablation') for x,y in [('B2','B3'),('B2','B4'),('B3','B4'),('B4','B5'),('B5','B6'),('B4','B7'),('B4','B8'),('B1','B4'),('B1','B9'),('B4','F03-F'),('B6','F05-est'),('B6','F05-WE'),('B6','F05-RE'),('B6','F04-D'),('B4','F12')] if x in pred and y in pred]
            for x,y,group in comparisons:
                z=old.boot(va[target].to_numpy(float),pred[x],pred[y],va.game_pk.to_numpy(),kind)
                results.append(dict(domain=domain,target=target,family=family,baseline=x,model=y,comparison_family=group,train=len(tr),validation=len(va),**z))
        print('domain completed',domain,len(tr),len(va),flush=True)
        save(results,o,'prediction_comparisons_partial.csv')
    # Fixed-origin h3/h5 and h6..10 are separately labelled; current S and same history retained.
    for h0 in [3,5,6,7,8,9,10]:
        for domain in ['score','reach','strikeout']:
            target=f'J_Y_{domain}_{h0}';use=elig[elig[target].notna()];tr=use[use.dataset_split.eq('train')];va=use[use.dataset_split.eq('validation')]
            for id in ['B0','B4','B7']:
                pp=fit_pred(tr,va,S+xs[id],target,'binary','linear')
                if id=='B0':baseline=pp;continue
                z=old.boot(va[target].to_numpy(float),baseline,pp,va.game_pk.to_numpy(),'binary');results.append(dict(domain=domain,target=target,family='linear',baseline='B0',model=id,comparison_family='horizon',train=len(tr),validation=len(va),**z))
    r=pd.DataFrame(results);r['q_value']=r.groupby('comparison_family').p_value.transform(old.bh);r['decision']=np.where(r.q_value.lt(.05)&r.ci_high.lt(0),'improved',np.where(r.q_value.lt(.05)&r.ci_low.gt(0),'worse','unconfirmed'))
    save(r,o,'prediction_comparisons.csv');save(r[r.comparison_family.eq('ablation')],o,'ablation.csv');save(perf,o,'prediction_performance.csv');save(counts,o,'prediction_cohorts.csv');pd.concat(points,ignore_index=True).to_csv(o/'paired_predictions.csv.gz',index=False)
    d[KEY+['dataset_split','game_date','first_order','last_order','half_id','appearance_id']+S+H+[c for c in d if c in FORMULAS or c.startswith(('F','sig_')) or c in ['residual_history','WE_hist','RE_hist','LI_hist','previous_half','previous_appearance']]+[f'J_Y_{y}_{k}' for y in ['score','reach','strikeout','runs'] for k in range(1,11)]].loc[:,lambda x:~x.columns.duplicated()].to_csv(o/'history_features.csv.gz',index=False)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);parser.add_argument('--stage',choices=['prepare','evaluate'],required=True);args=parser.parse_args();o=args.output
    if args.stage=='prepare':
        v,contract=plan(o);synthetic(o);u=prepare(v,contract,o);d=features(u,o,contract);joblib.dump(d,o/'prepared.joblib',compress=1)
    else:
        contract=json.loads((o/'analysis_contract.json').read_text());d=joblib.load(o/'prepared.joblib');assert_scope(d,set(pd.read_csv(o/'allowed_games.csv').game_pk));evaluate(d,o,contract)
if __name__=='__main__':main()
