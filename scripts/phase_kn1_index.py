"""Publish safe records and cross-reference K-N0's existing design metadata."""
import argparse
import json
from pathlib import Path
import pandas as pd

def run(root,repo):
    qa=root/'qa'
    design=root/'design'
    formal=repo/'output/phase_k_n0_formal_run01'
    old=pd.read_csv(formal/'hypotheses.csv',usecols=['id','hypothesis','main_issue','shared','formal_status','size_status'])
    assert len(old)==39 and old.id.nunique()==39
    annual=pd.read_csv(qa/'annual_summary.csv')
    sub=pd.concat([pd.read_csv(p) for p in sorted(qa.glob('substitutions_20*.csv'))])
    combined=annual.merge(sub,on='year',validate='one_to_one',suffixes=('','_sub'))
    combined['excluded_by_design_game_quality']=combined.retrosheet_regular-combined.full_game_quality_usable
    combined['official_missing_reason']='MLB取得条件未確認・公式全試合ID照合未実施'
    combined.to_csv(qa/'annual_joined.csv',index=False,mode='x')
    metrics=pd.read_csv(design/'support_and_ess.csv')
    outcomes=[]
    for r in old.itertuples():
        for a in annual.itertuples():
            estimator=r.id+'_proxy'
            size=metrics[(metrics.year==a.year)&(metrics.hypothesis==estimator)&(metrics.endpoint=='h1')].set_index('arm')
            numeric={}
            for arm in ('E','C'):
                for col in ('origin','observable','supported','ess','games','people','both_arms_people','max_weight','player_max_share','game_max_share'):
                    numeric[col+'_'+arm]=size.loc[arm,col] if len(size) else None
            if r.id in ('A05','A06'):
                decision='B・代理仕様の件数診断のみ。正式確認停止'
                gap='MLB識別子・公式起点/混合PA対応・未使用性・正式支持/精度'
                quantity='実際の代理設計情報から算定。正式仕様は未算定'
            elif r.id in ('A01','B01','C01','D01','D02'):
                decision='C・開発段階の設計候補'
                gap={'A01':'最初の実投球・空塁比較支持未精査','B01':'時系列較正済み事前確率未作成','C01':'四群の交互作用・時点固定を未監査',
                     'D01':'HR枝はKN0-HR-SWINGと共有、独自枝は初球照合不足','D02':'提供元の球種ラベルと測位なし'}[r.id]
                quantity='旧設計または仮定のみ。新規正式算定なし'
            else:
                decision='D・今回の比較診断は保留'
                gap=r.main_issue
                quantity='今回算定不能'
            outcomes.append(dict(id=r.id,year=a.year,available_games=a.retrosheet_regular,formal=r.formal_status,decision=decision,
                support_scope='Retrosheet代理。h1' if len(size) else '未測定',quantity=quantity,missing=gap,
                shared=r.shared,hypothesis=r.hypothesis,**numeric))
    pd.DataFrame(outcomes).to_csv(design/'feasibility39_by_year.csv',index=False,mode='x')
    pd.DataFrame([dict(id=r.id,year=y,history_code=7,research_use='資料確認の範囲で確定不可',
        reference_model_use='未確認',other_workspace_history='未確認',independence='利用保留・原データ取得隔離済み',source='Pre-26の利用台帳・K-N0分割計画')
        for r in old.itertuples() for y in annual.year]).to_csv(qa/'use_history_by_year_hypothesis.csv',index=False,mode='x')
    rows=[]
    for a in annual.itertuples():
        rows.append(dict(year=a.year,partition='raw/build quarantine',n=a.retrosheet_regular,access='構築専用・同一OSユーザーからの強制分離なし',independent=False))
    for n,part in [(1705,'existing development'),(364,'validation reused'),(360,'final sealed')]:
        rows.append(dict(year=2026,partition=part,n=n,access='既存分割・今回内容未使用',independent=False))
    pd.DataFrame(rows).to_csv(qa/'partition_inventory.csv',index=False,mode='x')
    all_logs=[json.loads(x) for x in (root/'raw/acquisition.jsonl').read_text().splitlines()]
    pd.DataFrame(all_logs).to_csv(qa/'acquisition.csv',index=False,mode='x')
    pd.DataFrame([dict(stage='pilot',issue='sandbox DNS blocked',resolution='保存先と提供元を限定した通常のエスカレーションで取得済み')]+
        [r for r in all_logs if r['status']=='error']).to_csv(qa/'acquisition_errors.csv',index=False,mode='x')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('repo',type=Path)
    opt=parser.parse_args()
    run(opt.root,opt.repo)
