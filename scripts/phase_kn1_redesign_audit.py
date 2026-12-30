"""Audit allowable aggregate objects. No archive or individual future outcomes."""
import argparse
import hashlib
from pathlib import Path
import pandas as pd
import numpy as np

STUDY=Path('output/phase_k_n1_retrosheet_run01')
FILES={'qa/annual_joined.csv','qa/test_log.txt','design/support_and_ess.csv',
       'design/feasibility39_by_year.csv','design/power_and_size.csv','design/synthetic_calibration.csv',
       *{f'design/risk_{y}.csv' for y in range(2022,2026)}}
def safe(repo,relative):
    if relative not in FILES: raise PermissionError(relative)
    root=(repo/STUDY).resolve(strict=True)
    p=root/relative
    if p.resolve(strict=True)!=p: raise PermissionError(relative)
    return p

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def audit(repo,out):
    manifest=pd.read_csv(repo/STUDY/'artifact_manifest.csv').set_index('path')
    rows=[]
    for filename in sorted(FILES):
        p=safe(repo,filename)
        actual=sha(p)
        expected=manifest.loc[str(STUDY/filename),'sha256']
        assert actual==expected, filename
        rows.append(dict(path=str(STUDY/filename),sha256=actual))
    pd.DataFrame(rows).to_csv(out/'reference_check.csv',index=False,mode='x')
    annual=pd.read_csv(safe(repo,'qa/annual_joined.csv'))
    assert annual.retrosheet_regular.sum()==annual.score_match.sum()==9719
    assert annual.excluded_by_design_game_quality.sum()==13
    assert annual.missing_regular_games.sum()==0 and annual.official_regular.isna().all()
    source=pd.read_csv(out/'official_standings_checks.csv')
    checks=source.groupby('year').agg(teams=('team','nunique'),wins=('w','sum'),losses=('l','sum'))
    assert checks.teams.eq(30).all() and checks.wins.eq(checks.losses).all() and not source.duplicated(['year','team']).any()
    independent=annual[['year','retrosheet_regular']].join(checks,on='year')
    independent['official_aggregate_delta']=independent.wins-independent.retrosheet_regular
    independent['scope']='MLB W/L totals vs Retrosheet; no game ID/score-level crosswalk'
    independent['source']=independent.year.map(lambda y:f'https://www.mlb.com/standings/mlb/{y}')
    independent.to_csv(out/'official_crosscheck.csv',index=False,mode='x')
    summary=pd.read_csv(safe(repo,'design/support_and_ess.csv'))
    assert not summary.duplicated(['year','hypothesis','endpoint','arm']).any()
    assert (summary.supported<=summary.observable).all()
    assert (summary.observable<=summary.origin).all()
    risk=[]
    for y in range(2022,2026):
        data=pd.read_csv(safe(repo,f'design/risk_{y}.csv'),skiprows=2,header=None,
                        names=['hypothesis','order','arm','n1','h1','n3','h3','n5','h5','nc','common'])
        data['year']=y
        assert ((data.n1==data.n3)&(data.n1==data.n5)&(data.n1==data.nc)).all()
        risk.append(data)
    tab=pd.concat(risk)
    for c in ['h1','h3','h5','common']:
        left=tab.groupby(['year','hypothesis','arm'])[c].sum().sort_index()
        right=summary[summary.endpoint.eq(c)].set_index(['year','hypothesis','arm']).observable.sort_index()
        pd.testing.assert_series_equal(left,right,check_names=False)
    tab.to_csv(out/'history_order_flow.csv',index=False,mode='x')
    summary['origin_minus_observable']=summary.origin-summary.observable
    summary['observable_minus_supported']=summary.observable-summary.supported
    summary['retained']=summary.supported/summary.observable.replace(0,np.nan)
    summary['effective_fraction']=summary.ess/summary.supported.replace(0,np.nan)
    summary['weight_cv_implied']=np.sqrt((summary.supported/summary.ess-1).clip(lower=0))
    summary['squared_weight_sum_implied']=1/summary.ess
    summary['independence_not_inferred']=True
    summary.to_csv(out/'retention_and_weights.csv',index=False,mode='x')
    pooled=summary.groupby(['hypothesis','endpoint','arm']).agg(origin=('origin','sum'),observable=('observable','sum'),
        supported=('supported','sum'),legacy_ess=('ess',lambda x:x.sum(min_count=1)),
        equal_year_ess=('ess',lambda x:len(x)**2/sum(1/x) if x.notna().all() and (x>0).all() else np.nan)).reset_index()
    pooled['retained']=pooled.supported/pooled.observable
    pooled['effective_fraction']=pooled.legacy_ess/pooled.supported.replace(0,np.nan)
    assert pooled.query("hypothesis=='A05_proxy' and endpoint=='h5'").supported.eq(0).all()
    values=pooled.query("endpoint=='h1'").set_index(['hypothesis','arm'])
    assert values.supported.tolist()==[16920,27944,16785,7668]
    assert values.legacy_ess.round().astype(int).tolist()==[2110,16730,15507,2012]
    pooled.to_csv(out/'support_reproduction.csv',index=False,mode='x')
    cal=pd.read_csv(safe(repo,'design/synthetic_calibration.csv'),keep_default_na=False).query("case=='null' and metric=='time_fwer'").iloc[0]
    assert (cal.n,cal.total)==(301,2000)
    assert 'Ran 10 tests' in safe(repo,'qa/test_log.txt').read_text() and 'OK' in safe(repo,'qa/test_log.txt').read_text()
    outcomes=pd.read_csv(safe(repo,'design/power_and_size.csv')).query("endpoint=='h1' and design_effect==2 and delta_pp==3 and goal==.8")
    assert outcomes.needed_proxy_games.tolist()==[23878,25354]
    outcomes.to_csv(out/'power_reference.csv',index=False,mode='x')
    old=pd.read_csv(safe(repo,'design/feasibility39_by_year.csv'),usecols=['id','hypothesis','shared','decision','quantity','missing'])
    assert len(old)==156 and old.id.nunique()==39
    old=old.drop_duplicates('id')
    assert len(old)==39
    priorities={'A05':'conditional_primary','A06':'conditional_primary','B01':'development_priority','C01':'development_priority',
                'D02':'development_priority_pending_pitch_lineage','D01':'development_priority','B02':'auxiliary','A01':'auxiliary'}
    old['new_status']=old.id.map(priorities).fillna('held_or_auxiliary')
    old['direction']=old.id.str[0].map({'A':'comparison','B':'history','C':'discovery','D':'actions_outcomes'})
    old['common_measurement_note']='既存IDと正式位置付けを保持。探索と独立確認は別管理'
    old.to_csv(out/'hypotheses39_crosswalk.csv',index=False,mode='x')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    audit(a.repo,a.output)
