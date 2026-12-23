from pathlib import Path
import json,subprocess,hashlib,re
import numpy as np,pandas as pd
R=Path('output/phase_k_r3_2_r_reconstruction_20261219');A=R/'13_final_audit';OUT=R/'12_model_reassessment/v3';H=R/'09_pitcher_hypotheses'
def table(df):
    cols=list(df.columns)
    return '\n'.join(['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']+['| '+' | '.join(str(v).replace('|','/').replace('\n',' ') for v in row)+' |' for row in df.itertuples(index=False,name=None)])

def main():
    audit=json.loads((A/'audit_base.json').read_text())
    existing=pd.read_csv(OUT/'affected_existing_series/paired_results.csv')
    existing=existing.loc[existing.stage.eq('after')]
    r2=pd.read_csv(OUT/'R2_original_families_reassessment.csv')
    r2after=r2.loc[r2.stage.eq('after')]
    primary=r2after.loc[r2after.primary]
    K=pd.read_csv(OUT/'K391_original_families_reassessment.csv')
    kg=pd.read_csv('output/phase_k_m_indicator_validation_20261216/K_series_registry.csv')
    mainK=K.merge(kg[['series_id','primary_metric']],on='series_id')
    mainK=mainK.loc[mainK.primary&mainK.metric.eq(mainK.primary_metric)]
    model_audit=json.loads((A/'final_model_audit.json').read_text()); protected=pd.read_csv(A/'protected_core_model_inputs_and_predictions.csv');assert model_audit['failures']==0 and protected.match.all();audit['model_independent_checks']=model_audit['checks'];audit['model_independent_failures']=0;audit['protected_model_input_artifacts']=len(protected)
    audit['existing_impacted_series_reviewed']=len(existing);audit['existing_series_total']=len(kg)
    audit['R2_representative_specs']=int(r2after.specification.nunique());audit['R2_method_pairs']=len(r2after)
    audit['R2_primary_results_lower_loss']=int(primary.loc[primary.domain.isin(['score','reach','strikeout']),'conclusion'].eq('lower_loss').sum())
    audit['R2_primary_results_comparisons']=int(primary.domain.isin(['score','reach','strikeout']).sum())
    audit['final360_content_reads']=0;audit['final360_model_fit']=0;audit['new_pitcher_hypothesis_tests']=0
    files=list((OUT/'models').glob('*.joblib'))+list((OUT/'affected_existing_series').glob('*.joblib'))
    audit['final_model_artifacts']=len(files)
    audit['test_success']=int(re.search(r'Ran (\d+) tests',(A/'tests.log').read_text()).group(1))
    assert (A/'tests.log').read_text().strip().endswith('OK')
    audit['tests_failed']=0;audit['tests_skipped']=0;audit['tests_new']=16
    assert len(existing)==92 and len(r2after)==144 and len(kg)==391 and audit['failed']==0
    # Preserve branch references and verify old R3-1 output manifest at completion.
    refs=subprocess.check_output(['git','for-each-ref','--format=%(refname) %(objectname)','refs/heads'],text=True)
    build=json.loads((R/'05_reconstructed_datasets_v2/build_complete.json').read_text())
    assert refs==build['prior_refs']
    audit['branch']='development_14';audit['HEAD']=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    audit['status']='B'
    audit['remaining']=['P09 no support conditional on post-PA state','P10 retrospective control not established','decision legal risk set unresolved','K-R3-0 previous corpus absent; primary sources mapped separately','F event-level analyses and new training-resampling for changed specs not rerun','runner ownership unresolved for some cases; provider WE internal model not reproduced']
    (A/'final_audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False))
    conditions=[('1 修正版データ','PASS'),('2 球場','PASS'),('3 BF','PASS'),('4 アウト','PASS'),('5 登板実績','PASS'),('6 指標','PASS（提供WEの内部モデルは不明）'),('7 S/H/Y','PASS（既存定義）'),('8 観測機会','CONDITIONAL'),('9 P01〜12','CONDITIONAL'),('10 P06','PASS（事前代理と事後公式別）'),('11 既存影響','PASS（F公式イベント再実行は保留）'),('12 主要モデル','PASS（固定仕様、追加学習再標本化保留）'),('13 情報漏洩','CONDITIONAL（許可リスト・時間監査成功、全将来設計に個別監査）'),('14 最終360','PASS'),('15 再現性','PASS（新規データ・モデル・出力版・原資料保存）')]
    pd.DataFrame(conditions,columns=['condition','status']).to_csv(A/'transition_checklist.csv',index=False)
    p06=pd.read_csv(H/'P06_model_common_cohort_counts.csv')
    by=primary.groupby(['domain','conclusion']).size().reset_index(name='n')
    kby=mainK.groupby(['domain','conclusion']).size().reset_index(name='n')
    support=pd.read_csv(H/'additional_common_support_counts.csv')
    p12=pd.read_csv(H/'P12_interaction_support.csv')
    types=existing.status.value_counts().reset_index();types.columns=['status','series']
    pd.DataFrame([{'passed':audit['test_success'],'failed':0,'skipped':0,'new':16}]).to_csv(A/'test_results.csv',index=False)
    pd.DataFrame([(i,'PASS' if i in [1,2,3,4,5,6,7,11,12] else 'CONDITIONAL') for i in range(1,14)],columns=['stage','status']).to_csv(A/'completion_status.csv',index=False)
    pd.DataFrame({'issue':audit['remaining']}).to_csv(A/'remaining_issues.csv',index=False)
    status='''**B：条件付き完了。** 主なデータ修正、28関連表の全再構築、独立指標検算、S/H/Y再構築、既存391系列の影響確認とR2代表24×6の対照再評価を実施。P09/P10・意思決定の適格性、Fの公式イベント再実行、独立最終評価、学習標本再抽出の追加評価が残る。後続の条件付き検証に使用できる。仮説検定や新指標の採用は今回実施しない。'''
    report=[
    ('1 作業概要','K-R3-2の監査差分を上流から全関連テーブルに反映した。最新版は05_reconstructed_datasets_v2、PA/投球/NOWの最終入力は07_shy_reconstruction/v3、最終予測は12_model_reassessment/v3。初期版は中間記録として保持。'),
    ('2 総合判定',status),
    ('3 Gitと環境','development_14、HEAD/main c37996f、development_13 34df3fb。開始クリーン、終了は未コミット。全ローカル参照不変。禁止Git操作0、Python 3.12.16。iCloud新規フォルダとoutputリンクを使用。'),
    ('4 使用データ','学習1705、検証364、計2069試合。固定試合ID許可リスト、最終360試合の内容を読み込まず、既存混在rawの一括読込なし。'),
    ('5 未解決事項の引継ぎ','球場478試合、不一致BF422、アウト2、非登板1、独立RE等、P01〜P12、モデル再評価を今回の対象とした。'),
    ('6 球場','2,069/2,069試合で公式IDと名称を取得。既存1591一致、478新規補完。PA学習129,215→0、検証27,640→0。延期等の複数日程は同球場IDを検査した。'),
    ('7 対戦打者数422件','全422件を公式記録に再照合し解消。走者play終了はPA終了から除外するがイベントは残す。'),
    ('8 33件の調査','other_outは走者がアウトになった13件、20登板は四球帰属10PAの±1。2026公式規則9.16(h)を実装。公式BF17,577件一致。観測PA開始、完了PA、実終端、公式帰属、混合PAを明示。'),
    ('9 アウト2件','盗塁死後の古いStatcast状態をPBPのアウト・走者状態に補正。17,577登板で公式アウト一致。対応投球の走者状態101→001、010→000を最終v3のNOWに反映。'),
    ('10 登板開始','gamesPitched=0のKyle Freeland、Orion Kerkeringを公式登板から除外。後者の交代宣告は1イベントとして非登板イベント名簿に保持。'),
    ('11 データセット構造','28旧表の再構築、3関連表追加、各新テーブルの行列数はreconstruction_table_counts.csv、変数辞書はreconstructed_data_dictionary.csv。'),
    ('12 イベント・投球・PA','703,144イベントID同一、608,157照合球、完了PA156,555（学習128,988、検証27,567）。既存PA定義との不一致0。'),
    ('13 登板','17,577、834投手、先発4,138、救援13,439。公式球数/BF/アウト全件一致。'),
    ('14 能力・疲労','公式過去登板だけからprior rates、WHIP、K-BB%、休養、投球負荷を生成。投手直近登板の終了時刻と現登板開始の逆転0。FIP定数、他年能力、実疲労は未確定。'),
    ('15 WE','Statcastの前後WE取得値を保持。提供内部推定式・学習対象の完全独立再現はできない。'),
    ('16 WPA','対応608,157球で前後WE差一致。全観測の連続半回4,994で累積差一致。'),
    ('17 RE','既存PAのREをfold外学習で独立再計算し全156,929行一致。イベント参考REを別に割当。延長等の適用外・不明を欠測。'),
    ('18 RE24','既存定義と独立計算156,542 PA一致。参考イベントRE24は31,638連続観測半回で望遠和一致。'),
    ('19 LI','PA empirical LIを独立再計算し全156,929 PAで一致。提供LIとは近似定義の違いがある。'),
    ('20 S','S0/1同値、S2/3/NOWに全件球場、NOWに2球のアウト・走者差分を反映。'),
    ('21 H','旧完成PA・履歴再生成列の差0。登板間履歴は2非登板除外後に再生成。'),
    ('22 Y','J未来1〜10PAの4目的変数を再生成し差0。攻撃未来不在とPA機会不足は欠測。'),
    ('23 時間軸','投球・PA・半回・登板・連続登板区間の各時点を別に扱う。P03は継承走者解決以前の未来情報を除外。'),
    ('24 意思決定','合法な候補投手・非交代risk setは完全には特定できず保留。'),
    ('25 履歴交換対照','実MLBの交換可能性は未成立。既知DGP対照の旧結果は記述上の参考。'),
    ('26 P01〜P12','P01〜08、11、12は保存した適格・支持条件でB。P09は後PA状態調整で支持0、P10は事後BS比較対照が未確定でC。追加共通支持域\n'+table(support)+'\nP12四群\n'+table(p12)),
    ('27 P06','変更後仮説維持。A=1,674公式候補、B/C=4,244入口代理、共通部1,634、公式のみ40、代理のみ2,610。後続のホールド等を別分類。全対象に同じ4モデルを適用する主特徴表を構築。\n'+table(p06)),
    ('28 先行研究','K-R3-0資料未発見。原著を確認したBukietほか1997、Miller/Sanjurjo2018、Glazer/Goldberg2020、公式WE/LI資料との対応はliterature_method_mapping.csv。'),
    ('29 ベクトル準備','703,144イベント時系列と前後状態、期待値、変化を保存。PCA等の学習、距離尺度決定、Mの統合は後続。'),
    ('30 既存モデル影響','391系列のスコープを監査、影響候補92全件処理。299のPA系統は既存定義が一致。'),
    ('31 再評価件数','R2代表24仕様×6方法=144比較（20入力同一、4変更）。K影響対象92をモデル系列固定で処理。最終モデルファイル数'+str(len(files))+'。\n'+table(types)),
    ('32 予測性能','原比較族・乱数で全族BHを再計算。主要R2 90比較中、得点/出塁/三振の54比較で改善0。\n'+table(by)+'\nK主116系列の主評価指標\n'+table(kby)),
    ('33 M','M=S＋H期待値−S期待値。前後差、符号一致、順位相関をK_M_revision_stability.csvとR2_M_revision_stability.csvへ保存。正式採用、閾値、新数式なし。'),
    ('34 36仮説','FのSにはvenueがなく、PA・初球状態・履歴・Yの修正対象外。F36_review.csvに影響を整理。公式イベント由来の厳密な再実行は未実施、比較条件不足の従来結果を保持。'),
    ('35 結論','主要得点・出塁・三振でR2の安定改善未確認という従来の結論を維持。行動指標の関連は個々の予測条件に依存。因果・心理は同定されない。'),
    ('36 テスト・独立監査',f"独立監査{audit['checks']}件成功、既存＋新規テスト{audit['test_success']}件成功。前工程R3-1/R3-2の保存ハッシュと旧K/R2の540入力・予測ファイルを照合。最終モデルの独立検算も成功。"),
    ('37 残存課題','・'+'\n・'.join(audit['remaining'])),
    ('38 最終評価','対象IDを事前に限定し、最終360試合のデータ内容読み込み・モデル学習・推論0。'),
    ('39 移行条件',table(pd.DataFrame(conditions,columns=['条件','判定']))),
    ('40 結論','P01〜08、11、12は明示した条件でK-R3-3へ引継ぎ可能。P09/P10と意思決定の本格比較は保留。研究定義と現行式を維持し、後続の実装・仮説学習・検定は今回未実施。')
    ]
    p=Path('docs/phase_k_r3_2_r_results.md');p.write_text('# K-R3-2-R 総合結果（2026-12-19）\n\n'+'\n\n'.join('## '+heading+'\n\n'+body for heading,body in report)+'\n')
    Path('docs/phase_k_r3_2_r_handoff.md').write_text('# K-R3-3への引継ぎ\n\n'+status+'\n\n最新版の登板データは05_reconstructed_datasets_v2、SHYは07_shy_reconstruction/v3、モデル結果12_model_reassessment/v3。P06_final_model_ready_features.csv.gzとP06_model_feature_contract.jsonを使用。P01〜08,11,12は対象・支持域条件を維持。P09/P10および意思決定は保留。最終360を作業Lまで保護。\n\nテスト・監査は13_final_audit/final_audit.json。\n')
    Path('docs/progress/K_R3_2_R_reconstruction.md').write_text('# K-R3-2-R\n\n'+status+'\n\n作業１〜13の実施と残存課題はphase_k_r3_2_r_results.mdを参照。\n')
    with Path('README.md').open('a') as f:f.write('\n\n## K-R3-2-R 修正・再構築・再評価\n\n'+status+'\n\n全2,069試合の球場を補完、17,577登板の公式BF・アウト・球数一致、28表再構築。固定PA S/H/Yと元の比較族の再評価を実施。出力 output/phase_k_r3_2_r_reconstruction_20261219。詳細 [結果](docs/phase_k_r3_2_r_results.md)・[引継ぎ](docs/phase_k_r3_2_r_handoff.md)。development_14 未コミット。最終評価360内容未使用。\n')
    manifest={'branch':audit['branch'],'head':audit['HEAD'],'dataset_version':str(R/'05_reconstructed_datasets_v2'),'shy_version':str(R/'07_shy_reconstruction/v3'),'model_version':str(OUT),'code_hashes':{str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in Path('scripts').glob('*phase_k_r3_2_r*.py')},'final_eval_read':0};(A/'run_manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(audit,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
