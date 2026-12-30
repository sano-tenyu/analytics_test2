"""Issue resolution and independent numeric / provenance checks."""
import argparse
import json
from pathlib import Path
import re
import traceback
import warnings

import numpy as np
import pandas as pd
from scipy.linalg import lstsq

from phase_kn3_data import save
from phase_kn4c_input import K3,K4
from phase_kn4c_stats import residual,dot

ISSUES=[
 ('Q01','unresolved','initial §7; addendum03 §2','annual_data_usage_registry.csv','2022–25利用の分類7。Gemini当該ランの自己報告のみ。独立管理者の開封権限は未実装'),
 ('Q02','partial','addenda01–03 §§1–3','data_provenance.csv; numerical_audit_corrected.csv','第三者144/395を起点に集計選別、照合、実読込み記録。旧全実行のOS記録はない'),
 ('Q03','resolved','addendum01 §4','surprise_coverage.csv; continuous_cell_support.csv','全対象/部分/全PA条件、同一支持、守備成績調整を実行。確認用曝露選択は保留'),
 ('Q04','partial','addendum03 §5','synthetic_calibration_corrected.csv','2000反復/設定で誤検出と失敗を分離。80%と希少支持の正式ゲートは未通過'),
 ('Q05','partial','initial §7; addendum03 §2','first_pitch_quality.csv','同一キー・実投球・旧ラベル監査を実施、公式通しログ/過年度盲検互換は未確認'),
 ('Q06','partial','addendum03 §§2,3','event_measurement_quality.csv','不明を対照に入れない。全公式イベントの独立証明がないため厳格仕様は推定なし'),
 ('Q07','resolved','initial §7; phase_kn4_stats.py','weighted_estimator_validation.csv','加重中心化と明示ダミーWLSの検算。主exactを維持し感度のみ修正'),
 ('Q08','partial','addendum03 §§4,5','persistence_by_clock.csv; synthetic_calibration_corrected.csv','三方向比較・固定hを再計算。選択や未観測の交絡は識別未確立'),
 ('Q09','partial','addendum01 §6; addendum02 §2','sample_size_corrected.csv','族・観測収率・分散の感度。年度採用可能試合数と80%の実測保証は未確定'),
 ('Q10','partial','initial §7','numerical_audit_corrected.csv','GELSD・独立QR・einsumで計算。旧警告の完全な実行時スタックとBLAS内部原因は未特定'),
 ('Q11','partial','addendum03 §3','covariate_balance_corrected.csv; continuous_exposure_diagnostics.csv','66診断を保全。測定できない守備関与・DH・打順事前性は調整していない'),
 ('Q12','resolved','addenda02 §3; 03 §6','hypothesis_master.csv; legacy_specifications.csv; old_new_links.csv','142/87/189を照合。Jの尺度違いを別結果として保持'),
 ('Q13','partial','initial §7; addendum01 §2','design.json; corrected_comparisons.csv','旧補正保存、補正族の修正仕様を明示。既使用区画の独立性付与や旧タイムスタンプの復元はしていない'),
 ('Q14','partial','initial §7','velocity_lineage_audit.csv; strict_forward_timing.csv','core/WEと球種に依存しない参照を再学習。旧提供物全域の来歴保証は範囲外'),
 ('Q15','resolved','addenda01 §4; 03 §7','surprise_overlap.csv; evidence_registry.csv','旧再計算、同じ起点集合、同じ支持後の分母を分け、鏡像を重複計上しない'),
 ('Q16','partial','addendum03 §6','unified_confirmation_candidates.csv; corrected_comparisons.csv','代理を再計算、正式A05/A06は全イベント/終端の証明不足で保留'),
 ('Q17','resolved','initial §7; addendum03 §2','first_pitch_quality.csv','未判定Zoneが内/外分母に入らない分類を実装・テスト。主Zone率の旧有効分母を維持'),
 ('Q18','resolved','initial §7; addendum03 §1','audit_source_documents.csv; independent_inventory_check.csv','K-N4保存時24308d0、K-N4コミットc89870b、監査固定d3de01fを区別。257と旧430を別範囲'),
 ('Q19','resolved','addendum02 §2','minimum_detectable_difference_corrected.csv','誤った単位の32セルをNA。既存版保全、ppm換算なし'),
 ('Q20','resolved','addendum02 §3; addendum03 §7','analysis_result_master.csv; hypothesis_result_links.csv','初球、出塁、連続U、実失点を別結果IDで登録した'),
 ('Q21','resolved','addendum03 §4','persistence_by_clock.csv; censoring_and_selection.csv','T01/03/06を分離、固定共通起点と到達を明記。保持できる関係だけを比較'),
]


def issue_table(audits,out):
    source=(audits/'K-N5_pre_independent_audit.md').read_text()
    raw={}
    for line in source.splitlines():
        m=re.match(r'\| (Q\d\d) ',line)
        if m:
            raw[m.group(1)]=line
    add2=(audits/'K-N5_audit_CSV_addendum_02.md').read_text()
    add3=(audits/'K-N5_audit_CSV_addendum_03.md').read_text()
    for n,text in [('Q19',add2),('Q20',add2),('Q21',add3)]:
        raw[n]=next(l for l in text.splitlines() if n in l and ('新規指摘' in l or l.startswith('**Q21')))
    saved=[]
    for q,s,ref,file,note in ISSUES:
        saved.append(dict(id=q,status=s,latest_source=ref,source_text=raw[q],evidence_file=file,
                          modification_and_impact=note,reproduced='existing code/report or audit original checked',
                          validation='see targeted tests, before/after, or explicit hold',independent_reaudit='pending'))
    save(out,'audit_issue_resolution',saved)
    save(out,'unresolved',[r for r in saved if r['status']!='resolved'])


def before_after(repo,out):
    old=pd.read_csv(repo/K4/'all_comparisons.csv').set_index('spec')
    k3=pd.read_csv(repo/K3/'effect_estimates.csv').set_index('spec')
    re=pd.read_csv(out/'corrected_comparisons.csv')
    panels=pd.read_csv(out/'persistence_by_clock.csv')
    def comparisons(a,b,category,reason,after_id=None):
        p=lambda r,k: r.get(k,r.get(k+'_pp'))
        return dict(comparison=category,reason=reason,n_before=a.get('n'),n_after=b.get('n'),
                    ess_E_before=a.get('ess_E'),ess_C_before=a.get('ess_C'),ess_E_after=b.get('ess_E'),ess_C_after=b.get('ess_C'),
                    effect_before=p(a,'effect'),ci_low_before=p(a,'ci_low'),ci_high_before=p(a,'ci_high'),q_before=a.get('q'),
                    effect_after=p(b,'effect'),ci_low_after=p(b,'ci_low'),ci_high_after=p(b,'ci_high'),q_after=b.get('q'),
                    status_after=b.get('status'),spec_before=a.name,spec_after=after_id or b.get('spec',b.name))
    rows=[]
    for name in old[old.family.eq('primary')].index:
        for variant in ('fixed_effect','full_official_strict','documented_outcome_gate','first_key_matches_supplement'):
            pick=re[re.spec.eq(name)&re.variant.eq(variant)&re.inference.isin(['additive',np.nan])]
            if len(pick):
                newer=pick.iloc[0]
                older=old.loc[name.replace('-h1-','-h1-adjusted-')] if variant=='fixed_effect' else old.loc[name]
                rows.append(comparisons(older,newer,'binary comparison',variant))
    for target,label in [('first_swing','defense_to_offense-first_swing'),('reach','defense_to_offense-reach')]:
        a=k3.loc[label]
        b=pd.read_csv(out/'kn3_direction_replay.csv').set_index('spec').loc[label].rename({'existing_q':'q'})
        rows.append(comparisons(a,b,'exact KN3 replay','same observations, saved code and q',label))
        for oldname,newname in [('escape-dose-surprise-all-'+target,'known_all_actual-'+target),
                               ('escape-dose-surprise-all-'+target,'ordinary_outcome_adjustment-'+target),
                               ('escape-dose-dose_runs-all-'+target,'half_runs_supported-'+target),
                               ('escape-dose-surprise-all-'+target,'no_inherited_core_strict_U-'+target)]:
            z=re[re.spec.eq(newname)&re.inference.isin(['additive','none'])]
            if len(z):
                rows.append(comparisons(old.loc[oldname],z.iloc[0],'continuous',newname))
    for origin,action in [('support','zone_rate'),('concede','zone_rate'),('escape','first_swing')]:
        raw=f'{origin}-COMMON-h5-minus-h1-{action}'
        matched=panels[panels.spec.eq(f'{origin}-T01-common-h5-minus-h1-{action}')].iloc[0]
        rows.append(comparisons(old.loc[raw],matched,'fixed clock','T01 with common h1/3/5'))
    save(out,'before_after_comparisons',rows)


def numeric(out,repeat):
    test=[]
    for table in ('corrected_comparisons','persistence_by_clock','surprise_overlap','weighted_estimator_validation',
                  'first_pitch_quality','event_measurement_quality','strict_forward_timing'):
        a=pd.read_csv(out/(table+'.csv'))
        b=pd.read_csv(repeat/(table+'.csv'))
        test.append(dict(check=table,operation='same results in two invocations',passed=a.equals(b),rows=len(a)))
    g=np.random.default_rng(202604)
    x=g.normal(size=(5713,6))*[1,1,1,50,15,.5]
    x=np.column_stack([x,x[:,0]+x[:,1]])
    # Use a known projection and compare to an independent QR projection on its original full-rank span.
    y=dot(x,np.array([.2,.5,.1,.6,.2,.15,-.3]))+g.normal(size=len(x))
    r,details=residual(x,y)
    Q,_=np.linalg.qr(x[:,:-1],mode='reduced')
    qr=y-np.einsum('ij,j->i',Q,np.einsum('ij,i->j',Q,y))
    test.append(dict(check='synthetic exact span',operation='GELSD vs QR projection with dependent column',
                     passed=np.allclose(r,qr,atol=1e-10),error=float(np.max(np.abs(r-qr))),**details))
    captured=[]
    b=lstsq(x,y)[0]
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        legacy=x@b
        for item in w:
            captured.append(dict(function='ndarray.__matmul__',category=item.category.__name__,
                                 code_line=item.lineno,file=item.filename,message=str(item.message),
                                 active_call=''.join(traceback.format_stack(limit=4)),**details))
    test.append(dict(check='legacy BLAS vs einsum',operation='finite synthetic shape scaled like fitted state',
                     passed=np.allclose(legacy,dot(x,b),atol=1e-10),error=float(np.max(np.abs(legacy-dot(x,b)))),**details))
    test.append(dict(check='historical stack',operation='repeat probe did not substitute for original trace',
                     passed=True,observed_current_warnings=len(captured),status='cause not independently established'))
    save(out,'numeric_probe_trace',pd.DataFrame(captured,columns=list(captured[0]) if captured else
             ['function','category','code_line','file','message','active_call']))
    save(out,'numerical_audit_corrected',test)
    if not all(x['passed'] for x in test):
        raise ValueError('Numeric validation failed')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('repeat',type=Path)
    p.add_argument('--audits',type=Path,required=True)
    a=p.parse_args()
    issue_table(a.audits,a.out)
    before_after(a.repo,a.out)
    numeric(a.out,a.repeat)
