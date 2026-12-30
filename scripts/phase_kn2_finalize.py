"""Build KN2 audit and registries from approved development results and prior metadata."""
import argparse
import hashlib
import shutil
from pathlib import Path

import pandas as pd

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(frame, where):
    frame.to_csv(where, index=False, mode='x')

def finish(repo, out, pilot=None, repeat=None):
    formal = repo / 'output/phase_k_n0_formal_run01'
    hypotheses = pd.read_csv(formal / 'hypotheses.csv').loc[:, ['id','hypothesis','previous','formal_status']]
    links = pd.read_csv(formal / 'old_new_links.csv')
    save(links, out / 'old_new_links_reference.csv')
    association = pd.read_csv(out / 'association_and_behavior.csv').set_index('spec')
    pitcher = pd.read_csv(out / 'pitcher_association.csv').set_index('spec')
    internal = pd.read_csv(out / 'internal_evaluation.csv').set_index('spec')
    refs = {
        'A03': ('ACT-01-reach', association),
        'D02': ('D02-own-history-first_ff', pitcher),
    }
    rows = []
    def register(identity, label, previous, status, reference, notes, preceding=''):
        key, source = reference if reference else ('', association)
        result = source.loc[key] if key else {}
        rows.append(dict(id=identity,hypothesis=label,previous=previous,formal_status=preceding,
            kn2_status=status,kn2_spec=key,n=result.get('n'),effect_pp=result.get('effect_pp'),ci_low_pp=result.get('ci_low_pp'),
            ci_high_pp=result.get('ci_high_pp'),adjusted_p=result.get('q'),limitation=notes,
            independent_gate='別年度で分母・群別ESS・支持・最小差を事前確認。利用は別工程'))
    for h in hypotheses.itertuples(index=False):
        related = h.id in refs
        register(h.id,h.hypothesis,h.previous,'部分的な関連仕様を探索' if related else '旧台帳の状態を維持・同一定義の新規確認なし',
                 refs.get(h.id),'旧仕様と今回の対象・条件の一致は未確認' if related else '既存の仮説IDと出典を維持',h.formal_status)
    for key, label, notes in [
        ('HST-01-h1','固定起点の平均予想外度と次打席の出塁残差','5PA履歴を持つ同半回の共通支持、+0.10 U'),
        ('ACT-01-first_swing','連続出塁後の後続打者の初球スイング','同じ事後状態、直近2打席の片方だけ出塁した条件が対照'),
        ('ACT-01-reach','連続出塁後の後続打者の出塁','行動分析と別分母、媒介未検証'),
    ]:
        register(key.split('-h1')[0],label,'A03' if key.startswith('ACT') else '既存の期待値乖離候補',
                 '再評価候補・明確差なし',(key,association),notes)
    register('D02-KN2','同一投手の成績履歴と初球FF','D02','部分仕様・明確差なし',refs['D02'],'同一試合・半回内。FFカテゴリーのみ')
    for i, label in enumerate(['走者あり','先発投手','2アウト'],1):
        key=f'DISC-{i:02}-inside_minus_outside'
        register(f'DISC-{i:02}',label+'での初球スイング残差と履歴','新規探索',
                 'B5で差不明' if i==2 else 'B5比較群不足',(key,internal),'B3/B4由来。B5は内部評価')
    register('TEAM-01','同一選手・攻守ごとの後続機会','新規探索','観測率のみ',None,'未来機会の選択性を監査')
    save(pd.DataFrame(rows),out/'hypothesis_update.csv')

    groups=[
        ('baseline_metrics','基準モデル'),('history_prediction_comparison','予測比較'),
        ('matched_loss_intervals','対応損失差'),('association_and_behavior','履歴・行動・結果'),
        ('pitcher_association','投手行動・結果'),('discovery_candidates','条件探索'),('internal_evaluation','固定条件内部評価'),
        ('observation_flow','固定起点観測'),('actor_followup','主体別追跡'),
    ]
    for_registry=[]
    for name, family in groups:
        table=pd.read_csv(out/(name+'.csv'))
        table.insert(0,'source_row',range(2,len(table)+2))
        table.insert(0,'registry_source',name+'.csv')
        table.insert(0,'registry_family',family)
        for_registry.append(table)
    save(pd.concat(for_registry,ignore_index=True),out/'comparison_registry.csv')
    paired=[]
    for suffix in ('first_swing','reach','strikeout','walk','swing_rate','chase_rate'):
        key='ACT-01-'+suffix
        if key in association.index:
            r=association.loc[key]
            paired.append(dict(spec=key,n=r.n,effect_pp=r.effect_pp,ci_low_pp=r.ci_low_pp,ci_high_pp=r.ci_high_pp,q=r.q,
                         restriction='対照は同じ定義。目的変数により分母が異なる。媒介は未推定'))
    save(pd.DataFrame(paired),out/'joint_direction_estimates.csv')

    checks=[
        ('2026学習限定','確認','9入力で試合IDを固定集合と照合。入力台帳とテスト'),
        ('保護区分','確認','既使用検証364試合・最終360試合・2022〜25実データは入力指定・内容読込なし'),
        ('球速','確認','列を許可リストで選択。球速値・欠損・測定有無は未使用'),
        ('時系列・事前能力参照','確認','日付を乱さない時系列分割。各選手の参照に当日以前のうち前日までを使用'),
        ('起点と結果の分離','確認','Uは完了後利用、未来評価は別PA残差。起点後の状態を固定予測に追加しない'),
        ('同一対象での予測比較','確認','3,655件の対応比較。学習・評価時点検査'),
        ('初物理球','部分確認','旧記録との重複129,019件、番号一致129,019件、Swing一致129,018件。公式補完側の全数独立照合は未実施'),
        ('欠測・打ち切り','確認','未観測や半回越えをNA。共通h5母集団47件で保留'),
        ('比較支持・多重性','確認','S+完全層、重み・ESS、主探索Holm、副次BHを保存'),
        ('依存性','条件付き','関連は試合・投手・打者を考慮。損失差bootstrapは試合単位のみ'),
        ('発見と内部評価','確認','B3/B4で最大3件を選択しB5で評価。独立年度の確認は未着手'),
        ('既存データ・成果保全','確認','新規出力のみ。既存入力と成果は読み取り専用'),
        ('WE・WPA・RE・RE24・LI','保留','学習外の参照値が確認できないため主予測に未使用'),
        ('推定対象・検出力','条件付き','主分析は探索。複数年度の標本計画・複合推定・選手外検証は未実施'),
    ]
    save(pd.DataFrame(checks,columns=['item','status','evidence']),out/'quality_status.csv')
    if pilot:
        directory=out/'pilot_patch_only'
        directory.mkdir()
        for name in ('input_quality','association_and_behavior','history_prediction_comparison','observation_flow'):
            shutil.copyfile(pilot/(name+'.csv'),directory/(name+'.csv'))
        (directory/'README.md').write_text('補完対象フラグを必須とした先行監査。抽出の偏りを点検する感度分析として保存。主結果はH2照合台帳で資格を確認し、既存の補完との矛盾を除外した仕様。\n')
    if repeat:
        names=['baseline_metrics','history_prediction_comparison','association_and_behavior','frozen_conditions','input_quality','observation_flow','pitcher_association','discovery_candidates']
        save(pd.DataFrame(dict(file=n+'.csv',byte_identical=digest(out/(n+'.csv'))==digest(repeat/(n+'.csv'))) for n in names),out/'reproducibility_check.csv')

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('repo',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--pilot',type=Path)
    parser.add_argument('--repeat',type=Path)
    args=parser.parse_args()
    finish(args.repo,args.out,args.pilot,args.repeat)
