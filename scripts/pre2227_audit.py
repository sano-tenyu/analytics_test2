"""Read design summaries and synthetic replications through a fixed column allowlist."""
from pathlib import Path
from statistics import NormalDist
from math import sqrt,ceil
import hashlib,sys
import pandas as pd
import numpy as np
from scipy.optimize import brentq

OLD=Path('output/phase_k_n0_pre_17_21_20261225')
ND=NormalDist()
SCHEMAS={
 'tables/support.csv':'design group weight n kish_ess n_supported games focal_players strata description n_before_missing',
 'tables/need.csv':'design scenario delta games essE essC',
 'tables/years.csv':'design games mde',
 'tables/legacy.csv':'id n_E n_C baseline previous_full_pp',
 'tables/registry39.csv':'id hypothesis previous event actor unit H comparator population eligibility primary_horizon outcome action estimand study size_plan main_issue limitations shared observed_basis adjustment',
 'tables/links73.csv':'previous_id variant new_id relation record_line',
 'verified/replications.csv.gz':'case outcome method rep h failed truth estimate width any_false persistent',
 'verified/simulation.csv':'case outcome method h reps fail_rate any_false persistent',
 'artifact_manifest.csv':'path sha256 status'}
def read(name,columns=None):
    if name not in SCHEMAS: raise PermissionError(name)
    cols=SCHEMAS[name].split() if columns is None else columns
    if not set(cols)<=set(SCHEMAS[name].split()): raise PermissionError(cols)
    path=OLD/name
    if path.resolve().parent!= (OLD.resolve()/Path(name).parent) or path.is_symlink(): raise PermissionError(path)
    return pd.read_csv(path,usecols=cols,keep_default_na=False,low_memory=False)

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def mde(a,b,p,legacy=False):
    alpha=.05/3
    z=ND.inv_cdf(1-alpha/2)
    def power(delta):
        s=sqrt(2*((p+delta)*(1-p-delta)/a+p*(1-p)/b))
        crit=z*(s if legacy else sqrt(2*p*(1-p)*(1/a+1/b)))
        return ND.cdf((delta-crit)/s)+ND.cdf((-delta-crit)/s)
    def gap(d):return (power(d) if legacy else min(power(d),power(-d)))-.8
    upper=min(p,1-p)-.0001
    return brentq(gap,0,upper)*100 if gap(upper)>0 else np.nan

def factor(a,b,p,d,tests,power,de):
    v0=de*p*(1-p)*(1/a+1/b)
    v1=max(de*((p+s*d)*(1-p-s*d)/a+p*(1-p)/b) for s in (-1,1))
    return ((ND.inv_cdf(1-.025/tests)*sqrt(v0)+ND.inv_cdf(power)*sqrt(v1))/d)**2

def save(out,name,rows):
    pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False,mode='x')

def audit(out):
    out.mkdir()
    oldmanifest=read('artifact_manifest.csv')
    sources=[]
    for r in oldmanifest.itertuples():
        path=Path(r.path)
        if path.parent in [Path('docs'),Path('scripts'),Path('tests')]:
            assert path.name.startswith(('phase_k_n0_pre_17_21','pre1721','test_pre1721'))
        else:
            rel=path.relative_to(OLD)
            assert '..' not in rel.parts and (str(rel) in SCHEMAS or (len(rel.parts)<=2 and rel.parts[0] in
               ['tables','design','INVALID_boolean_summary','verified','aborted_v2.txt','test_log.txt','git_end.txt','test_final.txt']))
            assert path.resolve()==OLD.resolve()/rel
        h=digest(path)
        sources.append(dict(path=path,hash=h,match=h==r.sha256,old_status=r.status,purpose='数値入力可' if str(path.relative_to(OLD)) in SCHEMAS and r.status=='current' else '出典照合のみ') if OLD in path.parents else dict(path=path,hash=h,match=h==r.sha256,old_status=r.status,purpose='出典照合のみ'))
    save(out,'prior_manifest_check',sources)
    assert all(row['match'] for row in sources)
    rep=read('verified/replications.csv.gz')
    assert not rep.duplicated(['case','outcome','method','rep','h']).any()
    allrep=rep.groupby(['case','outcome','method']).rep.nunique()
    assert (allrep==500).all()
    ok=rep[rep.failed==0].copy()
    for c in ['truth','estimate','width']: ok[c]=pd.to_numeric(ok[c])
    ok['reject']=ok.estimate.abs()>ok.width/2
    ok['false']=ok.reject & np.isclose(ok.truth,0,atol=1e-15)
    counts=[]
    orig=read('verified/simulation.csv')
    for (case,method,metric,expected) in [('null','exact','family',24),('immediate','exact','persist',5),('decay','exact','persist',425),('A06','exact','family',49),('rare','exact','family',57),('A06','raw','persist',493)]:
        g=ok[(ok['case']==case)&(ok.method==method)&(ok.outcome=='reach')]
        b=g.pivot(index='rep',columns='h',values='estimate')
        sig=g.pivot(index='rep',columns='h',values='reject')
        flag=g.groupby('rep').false.any() if metric=='family' else sig['1']&sig.late&(b.mul(b['1'],axis=0)>0).all(axis=1)
        expected_fraction=orig[(orig['case']==case)&(orig.method==method)&(orig.h=='1')&(orig.outcome=='reach')]['any_false' if metric=='family' else 'persistent'].item()
        assert flag.sum()==expected and abs(float(expected_fraction)-flag.mean())<1e-9
        counts.append(dict(case=case,method=method,metric=metric,count=flag.sum(),n=len(flag),fraction=flag.mean(),kind='旧合成反復から再計算',source='verified/replications.csv.gz',family='被出塁 h1,3,5,後期平均'))
    save(out,'replication_audit',counts)
    save(out,'failure_audit',rep.groupby(['case','method','outcome','failed']).agg(reps=('rep','nunique'),rows=('rep','size')).reset_index())
    s=read('tables/support.csv')
    design=read('tables/years.csv')
    for col in ['n','kish_ess']:s[col]=pd.to_numeric(s[col],errors='coerce')
    checks=[];plans=[]
    for r in read('tables/legacy.csv').itertuples():
        checks.append(dict(design=r.id+'-legacy',scope='初期',a=r.n_E,b=r.n_C,p=r.baseline,games=1705,computed=mde(r.n_E,r.n_C,r.baseline,True),prior=r.previous_full_pp))
    needs=read('tables/need.csv')
    for code in ['A01-01','A01-03','A05-01','A05-03','A06-01','A06-04']:
        table=s[(s.design==code)&(s.weight=='pooled')].set_index('group')
        a,b=table.loc[['E','C'],'kish_ess']
        p=.35 if code.startswith('A01') else .32
        for games in (1705,2430):
            prev=design[(design.design==code)&(design.games==games)].mde.item()
            checks.append(dict(design=code,scope='pooled',a=a,b=b,p=p,games=games,computed=mde(a*games/1705,b*games/1705,p),prior=float(prev)))
        for label,tests,powr,de,yr,cr in [('base',3,.8,2,1,1),('one',1,.8,2,1,1),('two',2,.8,2,1,1),('90%',3,.9,2,1,1),('dependency',3,.8,3,1,1),('year',3,.8,2,.85,.85),('missingC',3,.8,2,1,.5)]:
            for delta in range(1,6):
                mult=factor(a*yr,b*cr,p,delta/100,tests,powr,de)
                games=ceil(1705*mult)
                if label=='base' and delta!=4:
                    assert games==needs.query("design==@code and scenario=='base' and delta==@delta").games.item()
                for years in range(1,6):
                    capacity=2430*years
                    plans.append(dict(design=code,scenario=label,years=years,capacity=capacity,delta_pp=delta,needed=games,margin=capacity-games,nE=ceil(table.loc['E','n']*yr*mult),nC=ceil(table.loc['C','n']*cr*mult),essE=a*yr*mult,essC=b*cr*mult,width_pp=200*ND.inv_cdf(1-.025/tests)*sqrt(de*p*(1-p)*(1/(a*yr)+1/(b*cr))*1705/capacity),kind='既存支持＋仮定',source='tables/support pooled',power=powr,tests=tests,de=de))
    save(out,'mde_audit',checks)
    assert all(abs(c['computed']-c['prior'])<1e-7 for c in checks)
    save(out,'confirmation',plans)
    unit=s[s.weight=='unweighted'].copy()
    unit['independent_ess']=unit.n # all weights 1
    assert np.allclose(unit.loc[unit.n>0,'n'],unit.loc[unit.n>0,'kish_ess']) and unit.loc[unit.n==0,'kish_ess'].isna().all()
    unit['weighted_status']='pooledはセル別両群件数/重みの二乗和欠如。元のESSを条件とした計画のみ再現'
    save(out,'ess_audit',unit)
    reg=read('tables/registry39.csv')
    assert reg.id.nunique()==len(reg)==39
    spec={'A01':'A01-01','A05':'A05-03','A06':'A06-04','D01':'A01-01'}
    for idx,row in reg.iterrows():
        code=spec.get(row.id)
        reg.loc[idx,'review']=('仕様審査候補' if row.id in ['A05','A06'] else '保留' if row.id in ['A11','C07'] else '探索のみ')
        reg.loc[idx,'size_status']='既存集計に基づく試算' if code else '未算定'
        reg.loc[idx,'restart']=row.size_plan+'。固定した対象・年度で起点分母と支持、機会損失を監査'
        if code:
            selected=next(r for r in plans if r['design']==code and r['scenario']=='base' and r['delta_pp']==3)
            ref=s[(s.design==code)&(s.weight=='pooled')].set_index('group')
            reg.loc[idx,['design','need_games_3pp','ess_E','ess_C','support_E','support_C']]=[code,selected['needed'],*ref.loc[['E','C'],'kish_ess'],*ref.loc[['E','C'],'n_supported']]
    reg['promotion']=reg.id.map({'A05':'両順序・途中走塁アウトと支持確認','A06':'続投者の対象明記・区間較正','B01':'前方較正・確率帯の重なり','C01':'役割別の四群支持','D02':'提供元分類と制度内支持','A11':'当時の選択可能投手集合','C07':'独立確認期間を封印'}).fillna(reg.main_issue)
    reg['defer_if']=reg.limitations
    save(out,'registry39',reg)
    save(out,'variants',s[['id','design','description']].drop_duplicates() if 'id' in s else s[['design','description']].drop_duplicates().assign(parent=lambda d:d.design.str[:3]))
    save(out,'old_new_links',read('tables/links73.csv'))
    save(out,'shared',reg[['id','shared']])
if __name__=='__main__':audit(Path(sys.argv[1]))
