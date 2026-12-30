"""K-N2 development-only empirical pipeline."""
import argparse,json,os
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.linalg import lstsq
from scipy.stats import norm
from threadpoolctl import threadpool_limits
from phase_kn2_input import load,build,KEY
from phase_kn2_models import matrix,forward,targets,histories,metrics,calibration_summary

def csv(out,name,rows):
    pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False,mode='x')

def clustered(score,df):
    terms=[]
    for key in ('game_pk','pitcher_start','batter_start'):
        a=pd.DataFrame(dict(k=df[key].to_numpy(),v=score)).groupby('k').v.sum()
        if len(a)<20:return np.nan
        terms.append(np.sum(a*a)*len(a)/(len(a)-1))
    return np.sqrt(sum(terms))

def estimate(f,score,value,label,extra=None):
    se=clustered(score,f); p=2*norm.sf(abs(value)/se) if se>0 else np.nan
    return dict(spec=label,n=len(f),games=f.game_pk.nunique(),pitchers=f.pitcher_start.nunique(),
                batters=f.batter_start.nunique(),effect_pp=value*100,ci_low_pp=(value-1.96*se)*100,
                ci_high_pp=(value+1.96*se)*100,p=p,**(extra or {}))

def slope(f,arr,h,res,ok,label,limits=None,sink=None):
    exposure=f.U_mean5.to_numpy()
    ok=ok&np.isfinite(res)&np.isfinite(exposure)
    if ok.sum()<200:return dict(spec=label,n=int(ok.sum()),status='hold')
    lo,hi=np.quantile(exposure[ok],[.05,.95]) if limits is None else limits
    ok &= (exposure>=lo)&(exposure<=hi)
    if ok.sum()<200 or hi-lo<.10:return dict(spec=label,n=int(ok.sum()),status='hold')
    with threadpool_limits(limits=1):
        x=exposure[ok]
        c=np.column_stack([arr[ok],np.ones(ok.sum())])
        u=x-np.einsum('ij,j->i',c,lstsq(c,x)[0])
        y=res[ok]-np.einsum('ij,j->i',c,lstsq(c,res[ok])[0])
    denom=np.sum(u*u)
    if denom<=1e-9:return dict(spec=label,n=int(ok.sum()),status='hold')
    beta=np.sum(u*y)/denom
    score=u*(y-u*beta)/denom*.10
    if sink is not None:
        sink.append((ok,score,beta*.10))
    return estimate(f[ok],score,beta*.10,label,dict(h=h,lower_support=lo,upper_support=hi,
        status='exploratory',ess_unweighted=int(ok.sum()),convention='linear association per +.10 U; adjusted residual; prediction trained out of sample'))

def act(f,y,label,group=None):
    ea=f.reach.eq(1)&f.last_reach.eq(1)
    co=(f.reach+f.last_reach).eq(1)
    if group is not None:ea,co=group
    a=f.loc[f.post_ok&(ea|co)&y.notna(),['game_pk','pitcher_start','batter_start','inning','home_bat','gap_post','base_post','outs_after']].copy()
    a['g']=ea[a.index].astype(int);a['y']=y[a.index]
    ks=['inning','home_bat','gap_post','base_post','outs_after']
    table=a.groupby(ks+['g']).size().unstack(fill_value=0).reindex(columns=[0,1],fill_value=0)
    pre=(int(a.g.sum()),int(len(a)-a.g.sum()))
    table=table[table.min(axis=1)>=5].reset_index()
    b=a.merge(table,on=ks,validate='many_to_one')
    w=(b[0]+b[1])/len(b)/np.where(b.g.eq(1),b[1],b[0]) if len(b) else pd.Series(dtype=float)
    if len(b)<100:
        return dict(spec=label,n=len(b),observed_E=pre[0],observed_C=pre[1],status='hold'),None
    contrast=w*np.where(b.g.eq(1),1,-1)
    center=b.groupby(ks+['g']).y.transform('mean')
    ess=lambda x:1/np.sum(x*x)
    entry=estimate(b,(contrast*(b.y-center)).to_numpy(),float((contrast*b.y).sum()),label,
         dict(E=int(b.g.sum()),C=int(b.g.eq(0).sum()),observed_E=pre[0],observed_C=pre[1],
         ess_E=ess(w[b.g.eq(1)]),ess_C=ess(w[b.g.eq(0)]),max_weight=w.max(),
         status='exploratory',cells=len(table)))
    return entry,b

def adjust(rows,mode,planned=None):
    p=[(i,r['p']) for i,r in enumerate(rows) if np.isfinite(r.get('p',np.nan))]
    p.sort(key=lambda a:a[1]);m=max(len(p),planned or 0); values=[]
    for k,(i,v) in enumerate(p):
        values.append(min(1,v*(m-k) if mode=='Holm' else m*v/(k+1)))
    values=np.maximum.accumulate(values) if mode=='Holm' else np.minimum.accumulate(values[::-1])[::-1]
    for (i,_),v in zip(p,values):
        rows[i]['q']=v;rows[i]['correction']=mode;rows[i]['family_size']=m
    return rows

def run(base,out):
    train,inputs=load(base,out)
    f=build(train,inputs,out)
    del inputs
    pre=matrix(f); prex=matrix(f,extended=True)
    post=matrix(f,post=True);postx=matrix(f,post=True,extended=True)
    scores=[]; reliability=[]; folds=[]; individual=f[KEY+['game_date','block']].copy()
    for name in ['reach','strikeout','walk','runs','first_swing','first_ff']:
        y=f[name].to_numpy()
        for model,features in [('M0',np.empty((len(f),0))),('M1',pre),('M2',prex)]:
            pred,raw,a=forward(f,y,features,name=='runs',mini=name=='reach' and model=='M2')
            folds.extend(dict(target=name,model=model,**r) for r in a)
            individual[f'p_{name}_{model}']=pred
            for b in [2,3,4,5,0]:
                keep=np.isfinite(pred)&(f.block.eq(b).to_numpy() if b else f.block.ge(3).to_numpy())
                row=metrics(y[keep],pred[keep],name=='runs')
                if name!='runs':row.update(calibration_summary(y[keep],pred[keep]))
                scores.append(dict(target=name,model=model,block=b,**row))
            if model=='M2' and name!='runs':
                subset=f.block.ge(3)&np.isfinite(pred)
                if name=='reach':
                    f['U']=f.reach-pred
                    f['p_start']=pred
                subset=subset.to_numpy()
                q=pd.DataFrame(dict(p=pred[subset],y=y[subset],block=f.block[subset],role=f.starter[subset],outs=f.outs_before[subset]))
                q['band']=pd.cut(q.p,np.linspace(0,1,11),include_lowest=True)
                for cols,label in [(['band'],'overall'),(['block','band'],'time'),(['role','band'],'role'),(['outs','band'],'outs')]:
                    table=q.groupby(cols,observed=True).agg(n=('y','size'),observed=('y','mean'),predicted=('p','mean')).reset_index()
                    reliability.extend(dict(target=name,group=label,**r) for r in table.to_dict('records'))
    csv(out,'baseline_metrics',scores);csv(out,'reliability',reliability);csv(out,'training_timing',folds)
    for col,keys in [('U',['half_id']),('U_batter',['game_pk','batter_start']),('U_pitcher',['game_pk','pitcher_start']),('U_defense',['game_pk','fielding_team'])]:
        if col!='U':f[col]=f.U*(-1 if col in ('U_pitcher','U_defense') else 1)
        histories(f,keys,col,[1,3,5,10])
    histories(f,['half_id'],'reach',[1,2,5])
    f['last_reach']=f.reach_l1
    f['positive_U5']=f[[f'U_l{k}' for k in range(5)]].clip(lower=0).sum(axis=1,min_count=5)/5
    f['negative_U5']=f[[f'U_l{k}' for k in range(5)]].clip(upper=0).sum(axis=1,min_count=5)/5
    f['U_class']=np.select([f.reach.eq(1)&f.p_start.lt(.25),f.reach.eq(1)&f.p_start.ge(.25),
                           f.reach.eq(0)&f.p_start.gt(.40),f.reach.eq(0)&f.p_start.le(.40)],
                          ['unexpected_success','other_success','unexpected_failure','other_failure'],default='missing')
    ud=f.groupby(['block','U_class']).U.agg(['size','mean','std']).reset_index()
    csv(out,'surprise_distribution',ud)
    csv(out,'history_availability',[dict(feature=c,n=f[c].notna().sum(),eval_n=f.loc[f.block.ge(3),c].notna().sum(),
       mean=f[c].mean(),sd=f[c].std()) for c in f if '_mean' in c and c.startswith(('U','reach'))])
    commonhist=f.U_mean5.notna()&f.reach_mean5.notna()
    y1=targets(f,'reach',1).where(f.post_ok&f.eligible)
    baseline_post={}; future_ys={}; flow=[];temp=[]; assoc=[]; recent=[]
    for h in [1,3,5]:
        y=targets(f,'reach',h).where(f.post_ok&f.eligible)
        future_ys[h]=y
        p,_,a=forward(f,y,postx)
        baseline_post[h]=y.to_numpy()-p
        individual[f'future_reach_h{h}']=y
        individual[f'mu_reach_h{h}']=p
        ok=f.block.ge(3).to_numpy()
        row=slope(f,postx,h,baseline_post[h],ok,f'HST-01-h{h}')
        (assoc if h==1 else temp).append(row)
        for role in (0,1):
            role_mask=ok&f.starter.eq(role)
            if h==1:
                recent.append(slope(f,postx,h,baseline_post[h],role_mask,f'C01-role{role}'))
        if h==1:
            for z in [0,1]:
                recent.append(slope(f,postx,h,baseline_post[h],ok&f.reach.eq(z),f'B0{2-z}-Z{z}'))
        flow.append(dict(h=h,eligible_origins=int((f.eligible&f.post_ok&f.block.ge(3)).sum()),
                         observed=int((y.notna()&f.block.ge(3)).sum()),history_observed=int((y.notna()&commonhist&f.block.ge(3)).sum()),
                         games=f.loc[y.notna()&commonhist&f.block.ge(3),'game_pk'].nunique()))
    common=f.block.ge(3)&pd.concat(future_ys,axis=1).notna().all(axis=1)
    for h in [1,3,5]:
        temp.append(slope(f,postx,h,baseline_post[h],common,f'common-h{h}'))
    temp.append(slope(f,postx,3,(baseline_post[3]+baseline_post[5])/2,common,'common-late-average'))
    temp.append(slope(f,postx,5,baseline_post[5]-baseline_post[1],common,'common-change-h5-minus-h1'))
    csv(out,'observation_flow',flow)
    compare=[]
    variants={'M2':postx,'M3':np.column_stack((postx,f.reach_mean5,f.last_reach,f.reach)),
              'M4':np.column_stack((postx,f.U_mean5,f.positive_U5,f.negative_U5)),
              'M5':np.column_stack((postx,*[f[f'U_l{i}'] for i in range(5)]))}
    base_y=y1.where(commonhist)
    inter=f.block.ge(3)&base_y.notna()
    pm={}
    for name,x in variants.items():
        assert np.isfinite(x[base_y.notna()]).all()
        pred,_,a=forward(f,base_y,x)
        pm[name]=pred;inter&=np.isfinite(pred)
        folds.extend(dict(target='history_next_reach',model=name,**r) for r in a)
    for name,pred in pm.items():
        individual[f'next_matched_{name}']=pred
        for b in [0,3,4,5]:
            chosen=inter if b==0 else inter&f.block.eq(b)
            compare.append(dict(model=name,block=b,scope='matched',**metrics(base_y[chosen].to_numpy(),pred[chosen])))
    p,_,_=forward(f,y1,postx)
    mask=f.block.ge(3)&np.isfinite(p)
    compare.append(dict(model='M2',block=0,scope='all_eligible',**metrics(y1[mask].to_numpy(),p[mask])))
    csv(out,'history_prediction_comparison',compare)
    # Separate action denominators from outcomes.
    behaviors=[]; axis=[]; action_res={}
    for endpoint in ['first_swing','reach','strikeout','walk','runs','swing_rate','chase_rate','first_ff','ff_rate','zone_rate','plate_x_first']:
        source=targets(f,endpoint,1).where(f.block.ge(3)&f.eligible)
        action=act(f,source,'ACT-01-'+endpoint)[0]
        action['units']='pp' if endpoint not in ['runs','plate_x_first'] else ('runs per PA' if endpoint=='runs' else 'feet')
        if endpoint in ['runs','plate_x_first'] and 'effect_pp' in action:
            for a,b in [('effect_pp','effect_other'),('ci_low_pp','ci_low_other'),('ci_high_pp','ci_high_other')]:
                action[b]=action.pop(a)/100
        if endpoint=='first_swing':assoc.append(action)
        else:behaviors.append(action)
        if endpoint in ['first_swing','reach']:
            for suffix,last,current in [('ON',1,0),('NO',0,1)]:
                behaviors.append(act(f,source,'ACT-01-'+endpoint+'-'+suffix,
                    group=(f.reach.eq(1)&f.last_reach.eq(1),f.last_reach.eq(last)&f.reach.eq(current)))[0])
        if endpoint=='first_swing':
            action_y=targets(f,'first_swing',1).where(f.post_ok&f.eligible)
            action_p,_,_=forward(f,action_y,postx)
            action_res[1]=action_y.to_numpy()-action_p
            for h in [3,5]:
                y=targets(f,'first_swing',h).where(f.post_ok&f.eligible)
                p,_,_=forward(f,y,postx)
                action_res[h]=y.to_numpy()-p
    for label,value,keys in [('batter','reach',['game_pk','batter_start']),
          ('opposing_pitcher','reach',['game_pk','pitcher_start']),
          ('offense','reach',['game_pk','batting_team']),('defense','reach',['game_pk','fielding_team'])]:
        for h in [1,3,5]:
            y=targets(f,value,h,keys)
            axis.append(dict(axis=label,h=h,n=int((f.block.ge(3)&f.eligible&y.notna()).sum()),note='follow-up availability; same-game repeated actor, crossing half innings allowed'))
    csv(out,'actor_followup',axis)
    pitcher_results=[]
    orig_u=f.U_mean5.copy()
    f['U_mean5']=f.U_pitcher_mean5
    next_pitcher=targets(f,'pitcher_start',1)
    paired=next_pitcher.eq(f.pitcher_start)&f.clean_actor&f.post_ok&f.eligible
    for end in ['first_ff','ff_rate','zone_rate','plate_x_first','reach','strikeout','walk','runs']:
        d=targets(f,end,1).where(paired)
        valid=d.notna()&f.block.ge(3)
        if end in ['ff_rate','zone_rate','plate_x_first']:
            # Conditional descriptive residual for continuous PA summaries:
            # reference fits only preceding blocks, same S+X matrix.
            p=np.full(len(f),np.nan)
            for block in [3,4,5]:
                tr=d.notna()&f.block.lt(block)
                ev=valid&f.block.eq(block)
                if tr.sum()<100 or ev.sum()==0:continue
                with threadpool_limits(limits=1):
                    b=lstsq(postx[tr],d[tr].to_numpy())[0]
                p[ev]=np.einsum('ij,j->i',postx[ev],b)
        else:
            p,_,_=forward(f,d,postx,poisson=end=='runs')
        entry=slope(f,postx,1,d.to_numpy()-p,valid,f'D02-own-history-{end}')
        entry['units']='pp' if end not in ['runs','plate_x_first'] else ('runs per PA' if end=='runs' else 'feet')
        if end in ['runs','plate_x_first'] and 'effect_pp' in entry:
            for a,b in [('effect_pp','effect_other'),('ci_low_pp','ci_low_other'),('ci_high_pp','ci_high_other')]:
                entry[b]=entry.pop(a)/100
        pitcher_results.append(entry)
    f['U_mean5']=orig_u
    all_assoc=adjust(assoc,'Holm',2)+adjust(behaviors+recent+temp,'BH')
    csv(out,'pitcher_association',adjust(pitcher_results,'BH'))
    csv(out,'association_and_behavior',all_assoc)
    # Discovery: freeze from B3/B4 side only; assess full selected comparison in B5 separately.
    contexts={'two_outs':f.outs_after.eq(2),'runners_on':~f.base_post.isin(['0','0.0']),
      'close_game':f.gap_post.between(-1,1),'late_inning':f.inning.ge(7),'opening_pitcher':f.starter.eq(1)}
    candidates=[]; evaluations=[]; pattern=[]
    early=f.block.isin([3,4]); late=f.block.eq(5)
    for endpoint,residuals in [('reach',baseline_post),('first_swing',action_res)]:
        matrix_r=np.column_stack([residuals[h] for h in [1,3,5]])
        mean=np.where(np.isfinite(matrix_r).all(1),matrix_r.mean(1),np.nan)
        qlo,qhi=np.nanquantile(mean[early],[.1,.9])
        flags={'above':mean>=qhi,'below':mean<=qlo,'reversal':matrix_r[:,0]*matrix_r[:,2]<0,
               'quick_up':matrix_r[:,0]-matrix_r[:,2]>.5,'quick_down':matrix_r[:,2]-matrix_r[:,0]>.5}
        exposure=f.U_mean5
        lim=np.quantile(exposure[early&exposure.notna()],[.05,.95])
        for mode,flag in flags.items():
            eligible=np.isfinite(mean)&early
            for name,window in contexts.items():
                split=eligible&window
                pattern.append(dict(target=endpoint,pattern=mode,context=name,n=int(split.sum()),events=int((split&flag).sum()),outside_n=int((eligible&~window).sum()),outside_events=int((eligible&~window&flag).sum()),source='B3/B4 only'))
        for name,window in contexts.items():
            arms=[slope(f,postx,1,residuals[1],early&v,f'{endpoint}-{name}-{side}',lim) for v,side in [(window,'inside'),(~window,'outside')]]
            if any(a.get('status')!='exploratory' or a['n']<200 for a in arms):continue
            delta=arms[0]['effect_pp']-arms[1]['effect_pp']
            candidates.append(dict(target=endpoint,context=name,inside_n=arms[0]['n'],outside_n=arms[1]['n'],
                discovery_diff_pp=delta,low_U=lim[0],high_U=lim[1]))
    ordered=sorted(candidates,key=lambda a:(-abs(a['discovery_diff_pp']),a['target'],a['context']))
    frozen=ordered[:3]
    csv(out,'discovery_patterns',pattern);csv(out,'discovery_candidates',ordered)
    csv(out,'frozen_conditions',[dict(**r,id=f'DISC-{i+1:02}',clock='h1',source='B3/B4 only') for i,r in enumerate(frozen)])
    for i,r in enumerate(frozen):
        residual=baseline_post[1] if r['target']=='reach' else action_res[1]
        pieces=[]
        for side,condition in [('inside',contexts[r['context']]),('outside',~contexts[r['context']])]:
            a=slope(f,postx,1,residual,late&condition,f'DISC-{i+1:02}-{side}',[r['low_U'],r['high_U']],sink=pieces)
            evaluations.append(dict(**a,target=r['target'],context=r['context'],source='B5 internal, all eligible'))
        if len(pieces)==2:
            values=np.zeros(len(f))
            values[pieces[0][0]]=pieces[0][1]
            values[pieces[1][0]]=-pieces[1][1]
            admitted=pieces[0][0]|pieces[1][0]
            interaction=estimate(f[admitted],values[admitted],pieces[0][2]-pieces[1][2],f'DISC-{i+1:02}-inside_minus_outside')
            evaluations.append(dict(**interaction,target=r['target'],context=r['context'],source='B5 direct contrast, joint cluster scores'))
        else:
            evaluations.append(dict(spec=f'DISC-{i+1:02}-inside_minus_outside',status='hold',target=r['target'],context=r['context'],source='B5 one side below support'))
    csv(out,'internal_evaluation',adjust(evaluations,'BH'))
    bins=f.loc[f.block.ge(3)&f.U_mean5.notna()&np.isfinite(baseline_post[1]),['U_mean5','game_pk']].copy()
    bins['residual']=baseline_post[1][bins.index]
    bins['bucket']=pd.qcut(bins.U_mean5,10,duplicates='drop').astype(str)
    csv(out,'history_shape',bins.groupby('bucket',sort=False).agg(n=('U_mean5','size'),games=('game_pk','nunique'),
         x=('U_mean5','mean'),mean_residual=('residual','mean')).sort_values('x').reset_index())
    csv(out,'joint_direction',[dict(spec='team repeat reach to next PA',action='ACT-01-first_swing',result='ACT-01-reach',
         action_status='see arm-specific support and interval',result_status='separate eligible outcomes')])
    for c in ['U','U_mean5','U_mean1','p_start']:
        individual[c]=f[c]
    individual.to_csv(out/'forward_predictions.csv.gz',index=False,compression='gzip',mode='x')
    csv(out,'training_timing_extended',folds)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    run(a.base,a.out)
