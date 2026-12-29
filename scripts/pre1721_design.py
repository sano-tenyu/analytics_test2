"""Design aggregates only. Run from project root."""
from pathlib import Path
import sys, ast, math, hashlib, io
from statistics import NormalDist
import pandas as pd
import numpy as np

P=Path('output/phase_k_n0_pre_11_16_20261225')
I=Path('output/phase_k_review_integration_20261225')
B=Path('output/phase_k_n0_pre_20261225')
allowed={P:'artifact_manifest redesigned_common_support_audit effective_sample_size_audit existing_power_calculation_audit hypothesis_feasibility_reassessment multiyear_sample_size_scenarios required_games_by_hypothesis yearly_rule_changes',
 I:'integrated_analysis_specifications integrated_hypothesis_master existing_new_hypothesis_mapping_integrated integrated_audit_issues',
 B:'covariate_balance_audit censoring_audit'}
sources={}
def read(folder,name):
    if name not in allowed.get(folder,'').split(): raise PermissionError(name)
    path=folder/(name+'.csv')
    if path.is_symlink() or path.resolve().parent.name!=folder.name: raise PermissionError(path)
    blob=path.read_bytes()
    sources[str(path)]=hashlib.sha256(blob).hexdigest()
    return pd.read_csv(io.BytesIO(blob))

def formulas():
    env=dict(np=np,math=math,NormalDist=NormalDist,NORMAL=NormalDist())
    for file,names in [('feasibility',['power_probability']),('11_16_audit',['bisect_target','planned_power','directional','required_factor'])]:
        path=Path('scripts/phase_k_n0_pre_'+file+'.py')
        src=path.read_bytes()
        sources[str(path)]=hashlib.sha256(src).hexdigest()
        for f in ast.parse(src).body:
            if isinstance(f,ast.FunctionDef) and f.name in names:
                exec(compile(ast.Module([f],[]),str(path),'exec'),env)
    return env

def run(out):
    out.mkdir()
    def save(df,name,kind='設計集計再掲'):
        df.assign(origin_type=kind).to_csv(out/(name+'.csv'),index=False)
    refs=list(Path('docs').glob('phase_k_review*.md'))+[p for p in Path('docs').glob('phase_k_n0_pre*.md') if '17_21' not in p.name]
    refs+=list(Path('docs').glob('phase_k_r3_[4578]_results.md'))+[Path('reports/K-Review-Audit-2_report.md')]
    refs+=[p for p in Path('docs').glob('phase_*_results.md') if p.stem in ['phase_g_results','phase_h_results','phase_i_results','phase_j_results','phase_k_results']]
    for r in read(P,'artifact_manifest').itertuples():
        path=(P if r.scope=='external' else Path('.'))/r.path
        assert path.parent in [P,Path('docs'),Path('scripts'),Path('tests')] and not path.is_symlink()
        assert path.suffix in ['.md','.py','.csv'] and '..' not in path.parts
        assert hashlib.sha256(path.read_bytes()).hexdigest()==r.sha256,path
        sources[str(path)]=r.sha256
    for path in refs:
        sources[str(path)]=hashlib.sha256(path.read_bytes()).hexdigest()
    f=formulas()
    support=read(P,'redesigned_common_support_audit')
    ess=read(P,'effective_sample_size_audit')
    diag=support.merge(ess,on=['id','design','group'])
    diag['excluded']=diag.n_before_missing-diag.n_supported
    diag['ess_fraction']=diag.kish_ess/diag.n_supported
    diag['class']=np.where(diag.design.isin(['A01-09','A05-07','A06-08','A06-09','A06-02']),'3 別仕様','2 支持域内')
    save(diag,'support')
    for name in allowed[B].split(): save(read(B,name),name)
    save(read(P,'yearly_rule_changes'),'rules')
    save(read(I,'integrated_audit_issues'),'audit_history')
    masters=read(I,'integrated_hypothesis_master')
    assert len(masters)==115 and masters[masters.record=='既存'].id.nunique()==73
    save(read(I,'existing_new_hypothesis_mapping_integrated'),'links73')
    reg=read(I,'integrated_analysis_specifications').merge(read(P,'hypothesis_feasibility_reassessment'),on='id',validate='1:1')
    assert set(reg.id)=={c+('%02d'%i) for c,n in zip('ABCD',[12,9,8,10]) for i in range(1,n+1)}
    reg['shared']=reg.id.replace({'D01':'A01'})+'-primary'
    reg['study']=reg.id.map({'A05':'候補03','A06':'候補04','A01':'補助03','D01':'共享A01','B01':'較正後','C01':'層支持後','D02':'分類監査後','A11':'選択肢資料待ち','C07':'未使用期待ち'}).fillna('探索保留')
    def plan(i):
        if i in ('C05','C06','C07'): return '逆算頻度→別期間全起点率差pp；選択規則と再現頻度を生成し確認力を反復'
        if i in ('B09',): return '対応損失差；試合別差の分散から試合再抽出'
        if i in ['B05','B06','A12'] or i.startswith('C'): return '交互作用pp；各層×群ESSと共分散から対比分散を合算'
        if i.startswith('B'): return 'U幅0.10の率差pp；残差化U分散・密度と曲線を模擬'
        if i in ('D05','D06','D07','D08','D09','D10'): return '行動・結果別pp；対応共分散・脱落と同時区間を模擬'
        return '対象機会率差pp；支持後両群ESS、仮定率・依存・年度収率で再計算'
    reg['size_plan']=reg.id.map(plan)
    reg['precision_status']=np.where(reg.id.isin(['A01','A05','A06']),'years参照・仮定','未算定（D01初球のみA01共有）')
    save(reg,'registry39','設計＋旧集計')
    legacy=read(P,'existing_power_calculation_audit')
    legacy['new']=[100*f['bisect_target'](lambda x:f['power_probability'](r.n_E,r.n_C,r.baseline,x,r.alpha,r.design_effect),.35,.8) for r in legacy.itertuples()]
    assert np.allclose(legacy.new,legacy.previous_full_pp)
    save(legacy,'legacy','原式再計算')
    old=read(P,'multiyear_sample_size_scenarios')
    need=read(P,'required_games_by_hypothesis')
    rows=[]; years=[]
    for design,g in diag[diag.weight=='pooled'].groupby('design'):
        e,c=g.set_index('group').loc[['E','C']].itertuples()
        if design=='A06-02' or not min(e.n_supported,c.n_supported): continue
        p=.35 if design.startswith('A01') else .32
        for label,k,power,de,ye,yc in [('base',3,.8,2,1,1),('one',1,.8,2,1,1),('six',6,.8,2,1,1),('90%',3,.9,2,1,1),('ind',3,.8,1,1,1),('cluster',3,.8,3,1,1),('support',3,.8,2,.75,.75),('ratio',3,.8,2,1,.5),('year',3,.8,2,.85,.85)]:
            a,b=e.kish_ess*ye,c.kish_ess*yc
            alpha=.05/k
            for delta in [1,2,3,5]:
                factor=f['required_factor'](a,b,p,delta/100,alpha,power,de,de)
                games=math.ceil(1705*factor)
                if label=='base':
                    prev=need.query("design==@design and weight=='pooled' and dependency=='DE2' and goal_pp==@delta and desired_power==0.8")
                    if len(prev): assert prev.required_games.item()==games
                rows.append(dict(design=design,scenario=label,alpha=alpha,power=power,de=de,p=p,essE=a,essC=b,delta=delta,games=games,shortfall=max(0,games-2430),nE=math.ceil(e.n*ye*factor),nC=math.ceil(c.n*yc*factor)))
            if label!='base': continue
            for games in [1705]+[2430*i for i in range(1,6)]:
                u,v=a*games/1705,b*games/1705
                m=f['bisect_target'](lambda x:f['directional'](u,v,p,x,alpha,de,de),p-.001,.8)
                oldrow=old.query("design==@design and weight=='pooled' and total_capacity==@games")
                val=m*100 if m else np.nan
                if games in (1705,2430) and len(oldrow):
                    assert np.isclose(oldrow.developmental_mde_pp.item(),val,equal_nan=True)
                years.append(dict(design=design,games=games,role='開発参照' if games==1705 else '確認単独',essE=u,essC=v,mde=val,width_pp=200*NormalDist().inv_cdf(1-alpha/2)*math.sqrt(p*(1-p)*de*(1/u+1/v))))
    save(pd.DataFrame(rows),'need','仮定・required_factor')
    save(pd.DataFrame(years),'years','仮定・directional')
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in sources.items())
    save(pd.DataFrame(sources.items(),columns=['path','sha256']),'sources','参照')
if __name__=='__main__': run(Path(sys.argv[1]))
