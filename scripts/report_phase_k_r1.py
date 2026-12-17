"""Write K-R1 diagnostic documents from existing K outputs; never fit or predict."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, subprocess, sys
import numpy as np
import pandas as pd
REPO=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('kr1',REPO/'scripts/run_phase_k_r1.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def b(v):return str(v)=='True'
def md(d,cols=None):
    d=d[cols] if cols else d
    def cell(x):
        if isinstance(x,(float,np.floating)):return '未実施/NA' if not np.isfinite(x) else f'{x:.9g}'
        return str(x).replace('|','/').replace('\n',' ')
    return '| '+' | '.join(map(str,d.columns))+' |\n| '+' | '.join(['---']*len(d.columns))+' |\n'+'\n'.join('| '+' | '.join(cell(x) for x in row)+' |' for row in d.itertuples(index=False,name=None))+'\n'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();out=a.output.resolve();k=(REPO/'output/phase_k_m_indicator_validation_20261216').resolve()
    if m.git('branch','--show-current')!='development_9':raise ValueError('wrong branch')
    if (out/'report_complete.json').exists():raise FileExistsError('report already finalized')
    read=lambda name:m.read(out/(name+'.csv'))
    f=read('specifications_391');p=m.read(k/'K_performance.csv');st=m.read(k/'K_model_state_history_stability.csv');period=m.read(k/'K_training_period_stability.csv');points=m.read(k/'K_point_metrics.csv');summary=json.loads((out/'diagnostic_summary.json').read_text());audit=json.loads((out/'preservation_audit.json').read_text())
    def save(d,n):d.to_csv(out/(n+'.csv'),index=False,float_format='%.17g')
    def js(n,v):(out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2,default=str))
    # Reproduce every K gate, retaining unrun vs measured failure separately.
    gates=[]
    for _,r in f.iterrows():
        alt=f[f.y.eq(r.y)&f.h.astype(str).eq(str(r.h))&f.s.eq(r.s)&f.history.eq(r.history)&f.scope.eq(r.scope)&f.model_family.ne(r.model_family)]
        both=False;stable=False
        if len(alt):
            o=alt.iloc[0];both=(r.q_value<.05 and r.ci_high<0 and o.q_value<.05 and o.ci_high<0)
            direct=st[st.reference.eq(r.series_id)&st.comparison.eq(o.series_id)]
            stable=bool(len(direct) and direct.sign_agreement.iloc[0]>=.8 and direct.spearman.iloc[0]>=.5)
        per=period[period.series_id.eq(r.series_id)];training=bool(len(per)==3 and per.sign_agreement.ge(.8).all() and per.spearman.ge(.5).all())
        pt=points[points.series_id.eq(r.series_id)].set_index('model');cols=['ece','brier'] if r.kind in ['binary','ratio'] else ['rmse','mae'];cal=all(pt.loc['S_H',c]<=pt.loc['S',c] for c in cols)
        sense=p[p.y.eq(r.y)&p.h.astype(str).eq(str(r.h))&p.scope.eq(r.scope)&p.metric.eq(r.metric)&p.s.isin(['S2','S3','NOW'])]
        if r.scope=='PA' and str(r.h)=='1' and r.y in ['swing','chase','zone','FF_velocity']:
            sense=pd.concat([sense,p[p.y.eq(r.y)&p.scope.eq('NOW')&p.s.eq('NOW')&p.metric.eq(r.metric)]])
        noreversal=not ((sense.q_value<.05)&sense.ci_low.gt(0)).any()
        imp=r.q_value<.05 and r.ci_high<0;worse=r.q_value<.05 and r.ci_low>0;eligible=str(r.h) in ['1','3','5']
        A=both and stable and training and cal and noreversal and eligible
        verdict='A' if A else 'C' if worse else 'B'
        flags=dict(prediction_improvement=imp,both_families_improved=both,model_stability=stable,training_stability=training,calibration_nonworse_point=cal,no_clear_sensitivity_reversal=noreversal)
        flags_match=all(bool(v)==b(r[c]) for c,v in flags.items())
        assert flags_match and verdict==r.verdict
        gates.append(dict(series_id=r.series_id,**flags,h_eligible=eligible,gate_flags_match=True,verdict_match=True,model_status=r.model_comparison,training_status=r.training_status,symmetric_model_comparison_pass=bool(pd.notna(r.model_sign_agreement) and r.model_sign_agreement>=.8 and r.model_spearman>=.5)))
    gates=pd.DataFrame(gates);save(gates,'adoption_gate_reconciliation_391')
    directional=gates[~gates.model_stability&gates.symmetric_model_comparison_pass];save(directional,'directional_lookup_measured_passes')
    rows=[('予測改善',gates.prediction_improvement.sum()),('両系列改善',gates.both_families_improved.sum()),('Kの方向付きモデル安定性通過',gates.model_stability.sum()),('逆方向も読めばモデル安定性通過',gates.symmetric_model_comparison_pass.sum()),('学習期間安定性実施',gates.training_status.ne('未実施').sum()),('学習期間安定性通過',gates.training_stability.sum()),('全採用条件通過',0)]
    save(pd.DataFrame(rows,columns=['condition','specifications']),'gate_coverage_counts')
    # Existing CV contrasts: evidence about windows, never a training-set overfit proof.
    cv=read('existing_training_CV_metrics');cvrows=[]
    for _,r in cv[cv.history.eq('none')].iterrows():
        h=cv[cv.y.eq(r.y)&cv.scope.eq(r.scope)&cv.s.eq(r.s)&cv.model_family.eq(r.model_family)&cv.fold.eq(r.fold)&cv.history.eq('H7')]
        if len(h):
            v=h.iloc[0];metric=r.primary_metric
            cvrows.append(dict(y=r.y,s=r.s,scope=r.scope,model_family=r.model_family,fold=r.fold,metric=metric,baseline=r[metric],with_H7=v[metric],difference=v[metric]-r[metric],n=r.n_validation,interpretation='training forward out-of-fold, not in-sample error or same-cohort validation contrast'))
    save(pd.DataFrame(cvrows),'existing_CV_H7_loss_contrasts')
    # Matrix: causes never asserted solely from reused validation.
    items=[
    ('結果予測','主60比較で改善0・悪化13','K_performance.csv: primary/score,reach,strikeout;仕様一覧primary=True','条件付きH情報が弱い、Sへの重複、推定誤差の可能性','不明','T01','A/B/C: S/H/Yの役割を分けて検証','最優先'),
    ('Hの情報量','H7はF由来5列。train coreの形成球数90.4005%、打者先行2凡退60.4809%が欠損','H_existing_missingness_frequency.csv: train / h_first_risp_formation_pitches,h_batter_two_outs','履歴がまだ成立しない構造欠測と代理変数表現の不足が影響し得る','中','T02','B: 不成立・未知・経過時間を区別する設計候補','高'),
    ('Hの重複','H1/H5/H6は包含関係。h_hit_3とh_pitcher_hits_3のtrain共観測72,695行でSpearman=1','H_feature_overlap.csv;H_train_correlations.csv:該当2列','重複入力が推定分散や解釈へ影響し得る。ただし重複自体は予測失敗の証明でない','中','T03','B/D:条件付き情報・群単位除去の設計','高'),
    ('Sの説明力','FF NOW Ridgeの同一27,587球でS0→文脈追加の基準RMSEが4.093152→3.301211','state_common_cohort_diagnostics.csv: K_NOW_FF_velocity_h1_S0_H7_linear→NOW','投球文脈や選手差がHに代理されていた可能性。全履歴をSが説明済みとは未確定','中','T01','A:事前能力・文脈の時点整合を監査','最優先'),
    ('モデル依存','C18中HGB14・linear4。I累積Y2のH5はlinear改善とHGB悪化が併存','C_18_details.csv;specifications_391.csv:Igrid_Y2_common_S0_H5_*','基準Sの表現力差・正則化・相互作用・過学習のいずれか','不明','T04','D:同一分割で推定器と基準モデルの校正を比較','高'),
    ('時系列','得点h1のlag1=.187930、三振h1=.760781。H完全一致入替え全16系列で変更0','observed_ACF_lags_1_10.csv;H_permutation_effective_coverage.csv','窓共有・入力持続・選手/半回平均差による疑似持続の可能性','中','T05','E:交換可能な条件付き対照と時間軸を先に定義','最優先'),
    ('境界・観測','runに左右打切り、未来機会なしは欠損。PA軸と物理球軸が異なる','observed_runs_censoring.csv;future_behavior_observation_rates.csv','継続登板・未来観測による選択が減衰や符号継続に影響し得る','中','T06','C/E:観測過程・境界を分離し共通対象感度','高'),
    ('候補点','得点CUSUM3/5候補264/87、共通59、Jaccard=.202055','candidate_parameter_agreement.csv:J_score_h1_S0_H4_hist','リセット方式と閾値に依存する候補検出。ノイズ割合は未推定','中','T07','E:イベント時点・null誤警報・パラメータ頑健性を検証','高'),
    ('打者行動','swing h3 ΔLL=-6.874217937e-05、whiff h1=-.000302575、両方BH後改善','batter_two_improvements.csv:2仕様;元K_performance.csv','小さな行動関連を拾う可能性。モデル誤差や反復検証の影響もあり得る','中','T08','C/D:率の分母・共通対象・学習窓・モデル再現を先に確認','高'),
    ('FF符号','同じ27,587球で7,677球不一致、符号一致.72171675、Spearman=.473470','FF_same_pitch_summary.json;FF_same_pitch_sign_audit.csv','微小M、モデル表現・ID集約・カウント/負荷構成の複合が候補','中','T09','A/D:選手内・球種内・文脈別の推定不確実性を検討','高'),
    ('交絡と選択','FFのMは現在FF観測条件付き。JのS2/S3/行動文脈比較は各36件で支持不足','docs/phase_j_results.md報告13;J_existing_behavior_comparisons.csv','能力・疲労・相性・采配と球種選択が行動関連を説明する可能性','低','T10','A/C:予測時点以前の能力、同一選手の支持域と条件付き対象を定義','最優先'),
    ('意思決定','観測開始場面はtrain129,289/val27,640、合法選択集合未成立','decision_denominator_audit.csv:train/validation','非交代を合法的選択と区別する情報不足がM保留の理由。采配効果の原因は不明','不明','T11','F:利用可能選手・交代可否・非選択機会を事前時点で復元','高'),
    ('既存指標','得点h1MとWE r=-.0425505、RE=-.0987334。NOW Chaseと先行RE24=.354072','legacy_indicator_correlations.csv:系列×indicator','時点/単位/視点の差、S/H共有、モデル誤差、独自情報の可能性','不明','T12','A/B/D:同一時点の条件付き追加価値と入出力重複を検証','高'),
    ('採用基準','A0。学習安定性は375未実施/8通過/8未達。逆向き比較42仕様をKの方向付き検索は参照しない','criterion_coverage_391.csv;adoption_gate_reconciliation_391.csv','未実施と不合格の単一False表示がA0の原因解釈を粗くする','中','T13','D:適用可能性/実施状況/実測基準を別管理する候補','最優先'),
    ('統計・検出限界','391仕様は同じ検証364試合を再利用、257同Y/h/時点比較の起点Jaccardは全て1','cohort_overlap.csv;multiplicity_families.csv','反復利用・多重性・微小効果・学習誤差により検出や再現が限定され得る','中','T14','D/E:比較ファミリー・許容誤差・最終評価移行条件を先に固定','最優先')]
    matrix=pd.DataFrame(items,columns=['対象領域','確認された事実','根拠ファイル・数値','考えられる原因','原因の確度','不足している検証','再設計候補','優先度']);matrix.insert(0,'No',range(1,len(matrix)+1));save(matrix,'facts_causes_missing_tests_redesign')
    tasks=[
    ('T01','SとHの情報重複','同じ時点・対象でS拡張後のH追加価値と条件付き情報を確認','保存S0/S2/S3/NOW対応予測、S/H定義','保存損失比較は不要、条件付き再推定は必要','最優先','まず推定対象と交絡/媒介の区別を決める'),
    ('T02','H構造欠測の意味','未経験・未成立・未知・途切れの条件別頻度/入力補完を確認','H既存値/HistorySource/生成コード、欠損表','監査不要、別表現の評価は必要','高','欠測をゼロや異常と即断しない'),
    ('T03','履歴の冗長性','同一共観測で特徴群の重複/条件付き情報と除去時の変化','H1–H7列定義、train相関、既存ablation','既存表照合は不要、新除去比較は必要','高','Hを増やす前に既存省略比較の契約を確認'),
    ('T04','過学習/モデル依存','学習内誤差・前向きOOF・同一対象の期間感度、非線形/正則化寄与を分離','既存CV/モデル設定/保存検証予測','保存OOF比較は不要、制御実験は必要','高','今回のOOFとvalは時期が違い過学習証明にしない'),
    ('T05','擬似自己相関','実際にHを変える条件付きnullと窓共有を保持する対照の成立性','ACF/同一端点/既存履歴/交換可能性','設計・保存表は不要、新推定の要否は設計依存','最優先','今回の変更0入替えを有効nullと数えない'),
    ('T06','未来観測/継続登板選択','h共通対象、同一半/同一投手/観測率と打切りの感度','保存future target/機会観測率/run打切り','保存比較は不要、観測モデルなら必要','高','異なる軸のhを持続時間に合算しない'),
    ('T07','変化候補の妥当性','イベント時点一致、非候補対照、既知null下誤警報、事前パラメータ頑健性','既存候補/公式PBP/Jイベント台帳','記述不要、正式検出モデルは別途必要','高','共起率を正解率と呼ばず開始終了閾値を確定しない'),
    ('T08','打者2改善の再現性','swing h3の未実施学習期間感度、他系列/文脈/分母感度と同一機会実測','保存2仕様・他系列・実測行動・fold','新h3期間モデルが必要（今回は提案のみ）','高','同じ364試合で候補を選び直さず検証契約を作る'),
    ('T09','FF符号不一致','同一投手/球種/カウント/負荷の支持域、微小Mと大Mの不確実性分離','FF同球照合・群別集計・既存fold','保存診断不要、学習/推定不確実性は必要','高','投球単位と選手等重みの推定対象を分ける'),
    ('T10','選手能力と球種選択交絡','事前能力データの時点監査・未知/希少選手の符号差・選手内比較可能性','既存ID/球種/球速/前投球数;別途事前能力参照が候補','能力調整した比較は必要','最優先','全季成績の後付けを禁止、現球種を事前情報にしない'),
    ('T11','意思決定分母','交代可能性/利用可能投手/制約例外/非交代機会の台帳設計','公式PBP・交代台帳;時点別ロスター/利用可能性は追加調査','台帳監査は不要、意思決定モデルは別作業','高','known/non-event/unknown/ineligibleを区別してからM可否判断'),
    ('T12','WE等との独自価値','予測入力の重複、時点/視点/参照学習の一致、指標条件付きH価値','既存指標相関/モデル列/先行WPA/RE24','監査不要、追加予測比較は必要','高','低相関や事後相関から新規価値を主張しない'),
    ('T13','採用条件のcoverage','方向対称な参照・未実施/適用外表示・h3/5基準と期間比較可用性を整理','K採否コード・391台帳・198比較・48fold比較','不要（表示/適用の設計課題）','最優先','Kは保持、次版の基準を結果と切り離して固定'),
    ('T14','検出力/反復検証','実用上最小改善幅、許容損失、比較ファミリー、学習不確実性と未使用評価の契約','既存ΔL/CI/分割/モデルSHA','設計不要、必要なら学習再標本化は必要','最優先','CI幅を検出力や最小検出効果と呼ばずLを実行しない')]
    tasks=pd.DataFrame(tasks,columns=['検証ID','検証したい原因','必要な分析','使用する既存データ','新規学習の必要性','優先度','K-R2での扱い']);save(tasks,'prioritized_missing_tests')
    options=pd.DataFrame([
    ['案1：基本式維持＋S/H/Y','S詳細化で基準予測が変化、H7の構造欠測と条件付き行動Y','能力/文脈代理と履歴表現・観測対象の混同','既存時点別S/H/Y、事前能力・利用可能選手は追加監査','中〜大','将来の能力集計・現球種/終了WPAを事前へ入れる危険','同対象・同モデルの前向き比較、分母/打切り感度','定義の現在状態・過去・行動の区分に整合','調整は媒介を除く場合があり推定対象が変わる。列追加だけで改善保証なし','T01/T02/T03/T10/T11。追加データ時点と推定対象を先に固定'],
    ['案2：基本式維持＋推定方法','同じFFでモデル符号72.17%、2打者改善の系列差','基準SとS+Hの誤差/正則化/学習不確実性','既存fold予測・学習条件・対応同球CSV','中〜大','検証に合わせたモデル/重み選び、全期間再学習の危険','既存系列を対等比較し、学習不確実性・較正・共通対象を確認','期待値差の解釈を維持し推定安定性を明示','安定化が信号を薄める可能性、計算負荷、安定でも予測価値なし得る','T04/T08/T09/T13/T14。再学習許可と評価契約を先に固定'],
    ['案3：時間・イベント起点の別候補','無効H入替え対照・候補パラメータ依存・観測打切り','窓共有由来の連続性と真の持続の分離','既存PBP時刻・イベント/投球/PA軸・観測機会','大','未来ピーク選択・結果によるイベント定義や寿命閾値最適化','同時点の比較可能イベント/非イベント、構造null、未使用時系列確認','持続性を直接検討できるが心理/因果への飛躍は不可','新しい推定対象、希少イベント、選択バイアス、予測改善と別問になる','T05/T06/T07/T14。イベント・起点・終了/観測基準を事前定義']
    ],columns=['案','既存結果が示す必要性','改善したい問題','必要なデータ','実装負荷','情報漏洩リスク','検証可能性','研究定義との整合性','デメリット','K-R2の先行条件']);save(options,'redesign_three_options')
    redesign=[]
    mapping={'A':'現在状態S','B':'過去履歴H','C':'目的変数Y','D':'推定方法','E':'時間構造','F':'意思決定'}
    for cat,label in mapping.items():
        for _,r in matrix.iterrows():
            if cat in r['再設計候補'].split(':')[0].split('/'):
                redesign.append(dict(category=cat,area=label,issue=r.No,candidate=r['再設計候補'],prerequisite=r['不足している検証'],priority=r['優先度'],implemented=False,selected_final=False))
    save(pd.DataFrame(redesign),'redesign_candidates_A_F')
    # Focused reference excerpts with row identifiers + hashes in read_sources/evidence_ledger.
    primary=f[f.primary];counts=primary.groupby(['domain','scope']).conclusion.value_counts().unstack(fill_value=0).reset_index()
    gains=read('batter_two_improvements');ff=json.loads((out/'FF_same_pitch_summary.json').read_text());state=read('state_common_cohort_diagnostics');temp=read('observed_ACF_lags_1_10');ind=read('legacy_indicator_correlations');cands=read('candidate_parameter_agreement');events=read('candidate_existing_event_correspondence');hs=read('H_existing_missingness_frequency');FFstr=read('FF_sign_disagreement_strata')
    source_notes=pd.DataFrame([
      ['指標C=19と18','K結果報告1/4/10・handoff','19は算出悪化18＋意思決定保留1。算出391に含めるCは18で矛盾しない'],
      ['Git記述の時点','K報告2と現在refs','Kの実行時e3a74ec/未コミットという記述は歴史記録。現在は892b9b4でK保存、main cd5a0d0と同一ツリー'],
      ['安定性Falseの意味','K採否CSV・analysis.py:adoption','375期間未実施、42は逆向き比較あり。未実施は実測不安定と区別。元のA0/C18/B373は保存規則どおり再現'],
      ['主ファミリーの違い','J報告5/13・K計画「比較ファミリー」','J主60を一括BH、Kは領域score30/reach15/strikeout15に分割。q値の差は同一pでも生じる。新しい独立再現ではない'],
      ['球速単位','J報告11・K計画/registry','J mph、K km/h=1.609344倍。J群間差とK予測損失/Mを同じ数値尺度・推定対象としない'],
      ['I/K RE/LI差','K analysis.metric_frame/旧I相関','保存凍結モデルの学習mapperは維持。K指標記述はK train参照から再対応。相関差を新データ証拠にしない']
    ],columns=['照合項目','資料','整理']);save(source_notes,'source_discrepancy_resolution')
    # Scope precision: subtype completeness vs causal unknown.
    pct=lambda x:100*x
    cols=['series_id','n','n_train','s_loss','h_loss','difference','ci_low','ci_high','q_value','model_sign_agreement','model_spearman','training_status']
    report=f'''# 作業K-R1：既存結果の総点検・原因分析（2026-12-16）

## 報告1：総合判定

**A：診断工程完了。** 既存391仕様のCSVを実読し、対応予測391件のキー・分母・M差・主損失を再検算した。Kの算出指標A0/B373/C18、意思決定保留別枠1を再現した。現行Mが正式な流れ指標として十分でない**単一の原因は特定できない**。これは診断未完了ではなく、既存比較で同定できる範囲の結論である。

主要な追加発見は、安定性Falseの中に学習期間比較未実施375件と方向付き検索で逆向き結果を参照しない42仕様が含まれること、FFの不一致が小さい|M|群に多いが大きい群にも残ること、S詳細化とH追加価値が別であること。KのA0を「391の独立試験で流れを否定した」「全て不安定だった」と解釈しない。採用条件を変更・緩和せず、元Kの資料・判定を保存した。

定義を維持：**流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。** 暫定Mの基本式を変更していない。新規学習・再学習・新規推論・M生成・S/H/Y特徴量実装は0。K-R2/K-R3/L未実行。最終360試合Y解析0。

## 報告2：Gitの状態

現在development_9、HEAD/main=`{summary['head']}`。development_8=`892b9b419ff33b4939d18f6ff7f58fe0543891fd`。開始時Kはコミット済み、mainと同一ツリーで未コミット変更なし。ローカルdevelopment_9をmainから安全に作成して以後このブランチだけを編集。全ローカルブランチ参照は開始時から不変。禁止Git操作・リモート操作なし。K-R1コード・テスト・4資料とREADME追記を未コミットで残す。変更の正確な一覧は最終`final_git_status.txt`、全refsは`initial_environment.json`/`final_audit.json`を参照。

## 報告3：確認した資料と原資料の追跡

K results（全文288行）、handoff（全文19行）、analysis_plan（全文68行）を読み、READMEのF/I/J/K節、research_overview、F36仮説の結果表、I/Jの結果・引継ぎ、S/H定義・前処理・Kの分析/評価/時系列/採否コードと照合した。Kの図は既存figure manifestと数値の対応を確認し、今回の再集計図も視認した。

使用した各CSVの実読行数・列数・SHAは`read_sources.json`、主指標391行とregistry/basic、安定性、指標等の行識別は`evidence_ledger.csv`。`source_csv_line`はヘッダーを1行目とする**CSVレコード行番号**で、元表の系列/指標/条件キーと併記する。台帳のsplitはK検証結果用で、training_periodは検証同一起点への学習窓モデル比較。train特徴量頻度・相関は別表にpartitionを明記。診断派生表はスクリプトと入力SHAで追跡する。raw全季CSV・最終評価Yは開いていない。

{md(source_notes)}

重要なK原資料の欠落はない。未保存のh3/5期間感度や有効null、学習不確実性、合法選択肢、因果/心理の正解ラベルは「不足検証」であり、代替値で埋めない。

## 報告4：391仕様の全体整理

{md(read('verdict_by_domain'))}

意思決定保留1は上表外。全391仕様の主指標で損失減少19・増加18・未確認354。これは主116だけでなく、補助・感度・既存Iの再利用も含む。主116/補助275の区分を維持する。

{md(counts)}

主60結果予測は改善0/悪化13。打者PA25は2改善、投手PA15は改善0、NOW16は4改善（打者1/投手3）。主と補助を混ぜて成功率にしない。算出C18は得点14/出塁4、HGB14/linear4、履歴別はH4=6/H5=1/H6=1/attack=4/pitcher=6。元の個別行とCI/qは`C_18_details.csv`。Cの原因が過学習と確定したわけではない。

全仕様は`specifications_391.csv`にY/h/S/H/系列/時点/軸/単位/train数/検証数、M平均・分散・符号、ΔL/CI/q、比較ファミリー、モデル符号/順位、時系列/指標の実施状況と不足検証を保存。NOWのnは物理球、PA予測は起点PAであり合算しない。予測キーのユニーク和集合は検証22,931PAと89,943物理球。257組の同Y/h/時点の保存仕様比較で起点Jaccardはすべて1。対象の共有・同じH/モデル・同じ検証試合から作られた391版は独立な証拠ではない。

Kは主得点30、出塁15、三振15、打者PA25、投手PA15、NOW16をそれぞれ計画どおりのBHファミリーで評価。副次指標/長期/感度/I/イベント/相関も別。`multiplicity_families.csv`に実数。研究全工程を横断した誤発見率が保証されるわけではない。

## 報告5：予測性能の問題

S0=inning/表裏/点差/アウト/走者。S2は開始WE/RE/LI、左右、ホーム攻撃、前投球数、球場、攻守得点を追加、S3は打者/投手IDも追加。NOWは投球直前S0＋カウント・それ以前の投球数・左右・球場・現在ID・観測役割・前球種。現球の球種/到達位置/結果を事前Xにしていない。S3 IDは能力を完全には表さず、既存OHEはmin_frequency20/max_categories64で希少カテゴリを集約する（保存モデルの個別カテゴリー数は今回再解析していない）。

同じキー・Y・分母の保存予測を再集計した例：

{md(state[state.reference.isin(['J_score_h1_S0_H4_hist','K_NOW_FF_velocity_h1_S0_H7_linear','K_PA_swing_h3_S0_H7_linear','K_PA_whiff_h1_S0_H7_linear'])],['reference','comparison','n','metric','baseline_S0_loss','baseline_detailed_S_loss','history_gain_S0','history_gain_detailed'])}

FFではS詳細化の基準改善約0.792km/hに対しH追加のRMSE差は約0.012km/h。現在情報の予測力はあるが、Hの全情報を説明済みという証明ではない。WhiffではS3にしても負の点推定が残る。新しい差の有意性検定は行っておらず、差の有意/非有意の違いを効果差の証明にしない。

H1=最近1/3/5PAの成功/失敗・一部投手履歴22列、H2=前回攻守半回9、H3=経路/指標17、H4=介入・失策・経過8、H5=H1–4和集合56、H6=全67、H7=F10/20/21/26/27候補5。`H1_H7_existing_definitions.csv`に全列、`H_feature_overlap.csv`に集合重複。IのH1–7比較は累積Y2/Y4の同一共通集団であり、Kの個別h行動へ転用した結果ではない。

train core103,808の形成球数は93,843欠損、先行2凡退は62,784欠損、HR直前フラグは3,403欠損。形成球数はコード上「最初の得点圏形成PA」にだけ値があり、それ以外は形成後でもNaNになる。年齢の未経験、同一打者の前歴不足、unknownも区別して解釈すべきで、高欠損だけでは破損としない。非ゼロ率は各変数の観測条件付き値で、すべてをイベント発生率とは呼ばない。train共観測でh_hit_3/h_pitcher_hits_3およびh_runs_3/h_pitcher_runs_3の順位相関1など冗長性があるが、因果原因や条件付き情報量そのものは未検証。

分類Logistic C1、連続Ridge alpha1、HGB80反復・学習率.08・葉7・min_leaf50・L2=10、中央値補完＋欠損指標、OHE集約は既存定義。線形と非線形の差、相互作用、特徴数/補完/正則化/過学習は候補原因。保存forward CVの比較を`existing_CV_H7_loss_contrasts.csv`に保存したが、学習内誤差との同時対照がなく、時期・母集団も異なるため過学習を確定できない。

I累積Y2では、S0+H5 linearのLL .493445→.489426は改善方向だが、HGBのSのみ .484713より損失は大きい。HGBのH5追加は .484713→.485713で悪化方向（specifications_391.csvのIgrid_Y2_common_S0_H5_linear_base/hist_base）。H追加が弱い基準モデルの誤差を補っている可能性と整合するが、それだけで相互作用や過学習を原因とは特定しない。

得点/出塁/Kの予測改善未確認と、行動の小改善はYの違う結果。行動から得点へ至る媒介は直接検証していない。Mの平均絶対値は分布尺度で、ΔLや心理的強度と別。95%CIの幅は固定モデル・検証標本の不確実性で、最小検出効果や「これより小さい効果はない」の上限ではない。実用上の最小改善幅、事前検出力、学習不確実性の評価はT14に残す。

## 報告6：時系列・持続性

{md(temp[temp.lag.eq(1)&temp.series_id.isin(['J_score_h1_S0_H4_hist','J_strikeout_h1_S0_H4_linear','K_NOW_FF_velocity_h1_NOW_H7_linear'])],['series_id','n','effect','ci_low','ci_high'])}

同一端点で得点h1の観測/3窓対照rho=.186249/.658221（20,496組）、5窓=.183269/.795005（19,044組）、ブロック=.176434/.153142（18,315組）。FFの3窓=.818026/.914574（9,773組）、5窓=.820234/.945924（9,084組）、ブロック=.805459/.711077（2,800組）。窓共有だけでも高い相関ができる。しかし対照は実際のS/H過程を完全に再現するnullではなく、大小から真の持続効果を特定しない。厳密S0内H入替え16系列は変更率0で有効な対照が未成立。

PAの隣接5窓は重複し得る。NOWではPA開始前Hが同PA内の球で共有される。投手登板・同チーム攻撃・物理球のlagは違う。M欠損を詰めない既存ACF1–10、同一半/半境界/投手同異・中心化、符号反転とrun打切りを保存した。半終了・交代・未来機会不在を流れの終了/ゼロに変えない。更新Mのイベント後0–10ラグは、その後のS/Hが更新される経路で、固定起点のh別Mや因果的減衰と別である。指数寿命/単一持続期間は推定不能。

CUSUM k=.5、train OOF標準化、境界3/5、半/欠損でreset。得点h1候補264/87、共通59、Jaccard=.202055。FF候補762/311、共通239、Jaccard=.286571。差分順位.975/.995は得点431/86、FF255/51で上位集合の包含が機械的にある。

既存13イベントとの同一PA共起を再集計。得点CUSUM3で215/264（81.44%）、5で64/87（73.56%）、FFで697/762（91.47%）、301/311（96.78%）。イベントは履歴フラグであり起点時の現イベントそのものとは限らず、NOWではPA内に共有される。重複イベントがあるため合計数は足し合わせない。基準となる非候補頻度・正解変化点・有効nullがないので、これを正解率、ノイズ率、原因特定としない。正式な閾値は採用しない。

## 報告7：モデル・学習安定性

モデル比較198行、学習期間比較48行=16仕様×3fold。391中375は期間比較未実施、実施16のうち8基準内/8未達。Kの採否は方向付きreference→comparison検索のため、逆向き比較が存在する42仕様でmodel_stability=Falseとなる。逆向きを参照すると実測基準を満たすのはさらに{len(directional)}仕様（`directional_lookup_measured_passes.csv`）。元の基準・判定を書き換えず、全6判定フラグとA/B/Cを391件再現した。

{md(pd.DataFrame(rows,columns=['条件','仕様数']))}

Aには両系列の改善、モデル/学習窓の符号≥.8・Spearman≥.5、較正点推定非悪化、明確な感度反転なし、h1/3/5が必要。期間比較がh1中心のためh3/5などは条件の立証が未完。これは慎重な保留としては整合するが、未実施を実測不安定と説明してはいけない。較正点推定非悪化は同等性検定ではない。運用閾値は一般理論上の境界ではない。

FF同じ27,587球（14,083PA・364試合）のRidge/HGB間でPearson .552152214、Spearman .473470218、符号一致.721716751、7,677球不一致。平均MはRidge−.001072898/HGB−.002088099、平均|M|は.163579522/.111484637km/h。上位10%の一致もK原表に保存。符号一致・順位の両方が事前基準未達でAでない。

| Ridge |M|四分位 | 球数 | 符号一致 | 不一致球数 |
|---|---:|---:|---:|
''' + '\n'.join(f"| {r.level} | {r.n_pitches} | {r.sign_agreement:.6f} | {r.disagreements} |" for r in FFstr[FFstr.group.eq('absM_ridge_quartile')].itertuples()) + f'''

小さいMでは符号が変わりやすい説明と整合するが、Q4でも.781209なのでゼロ付近だけの現象ではない。カウント別一致.698871–.749084、前投球数0–19=.700604/20–49=.765558/50–79=.717363/80以上=.696918。因果比較や有意性検定ではなく構成の異なる群の記述。選手別・左右・球場も保存。投手等重み平均一致は.713572868、球等重み.721716751。能力差の原因はこの差だけでは特定できない。

Ridge全学習対初期3窓の同検証球符号一致.926560/.952731/.970276、Spearman .958688/.970909/.989083。Ridge期間安定と系列間不一致は両立する。foldは同じ検証場面を共有し独立再現ではない。4窓のM範囲は点ごとの95%CIではなく、再学習不確実性全体も包含しない。

## 報告8：打者・投手行動

打者の主25中2改善を原精度で示す（Log Loss、機会加重、同一攻撃チームの個別未来PA）：

{md(gains,cols)}

swing h3平均|M|=0.00253786222、検証22,441起点PA（train101,633）、符号一致.476182・順位.074555、期間感度未実施、ECE/Brier同時非悪化条件も未達。whiff h1平均|M|=.00615581、検証21,785PA（train98,636）、符号一致.689098・順位.536712、期間比較は3窓すべて基準内だが他系列の改善条件とモデル符号条件は満たさない。LL低下はそれぞれ基準損失の約{-100*gains.iloc[0].difference/gains.iloc[0].s_loss:.4f}%/{-100*gains.iloc[1].difference/gains.iloc[1].s_loss:.4f}%にすぎず、行動率の変化幅ではない。順序と厳密値はCSVを優先する。

実際の未来行動y_trueと成功/機会分母を対応させた保存表でM符号・pS十分位・|M|順位ごとの観測行動とpS/pH/損失を確認（`behavior_actual_outcome_groups.csv`）。`behavior_actual_residual_relations.csv`の残差傾きは同じ検証データ上の関連で独立追加価値や因果係数ではない。whiffの分母はスイング機会、swingは対象物理球。存在しない機会はゼロではない。改善2比較はF26初球Swing/F27Chaseそのものの再現ではない。

FF NOW Ridge RMSE3.301211→3.289125km/h、差−.01208676、CI[−.0170537,−.00788039]、q=.0000509842。HGB3.409135→3.402632、差−.00650292、CI[−.009210,−.003334]、q=9.74617956e-05。約0.37%/0.19%の基準RMSE減であり、球速がその幅だけ上がったという意味ではない。PA単位平均FFと球単位FF、全球平均速度は別のY。

Jでは連続K後FF群間差+h1 .692574mph（約1.1146km/h）、CI[.450061,.935088]mph、q≈8.70e−7があった。一方KはH7追加による**予測期待値差と予測損失差**を比較している。JのZoneは失点後h1+.0299106、q=.00249568、連続K後h1+.0174683はq=.128055。K主投手PA15で改善0、NOW Zoneも改善未確認。異なる推定対象なので関連と予測改善の違いは論理矛盾でない。

Jの厳密S2/S3/投球文脈感度は各36で支持不足。K NOWはモデルによる調整であり、同一投手内の原因除去を保証しない。球種選択・FFへの条件付け・継続登板・疲労・相性・場面・役割・事前能力が残る。選手IDは事前能力指標の代替として完全ではない。心理変化を原因とは断定しない。

## 報告9：意思決定

{md(read('decision_denominator_audit'),['partition','observed_PA_rows','recorded_change','recorded_continuation','unknown_record','full_decision_risk_set_established','M_computed'])}

対象時点はPA開始前の交代判断候補。記録された交代と非交代（旧投手続投）に加えunknownを分離。known available_relievers/合法選択集合の0は**確認済み件数ゼロ**であり「代替投手0人」「交代不能」「交代確率0」を意味しない。判定不能と真の非イベント・不適格を識別できていない。

J公式PBPはtrain/validation2,069試合、交代13,467行、PA途中42の台帳あり。新旧投手ID・イベント順・半回/PA内外・投球数・役割は再構築可能。ただし投手の利用可能性、時点別ロスター/登板資格、制約・例外、怪我、残る合法選択肢を公式PBPだけで完全復元できた証拠はない。追加情報の可用性と照合誤差を先に監査し、risk set=known eligible/known ineligible/unknown、chosen/unchosenを分離する案をT11へ引継ぐ。投手交代確率と交代後結果Mは別で、意思決定Mは今回も未実装・未学習。

## 報告10：WE・WPA・RE・RE24・LI

WEは攻撃視点開始勝率、WPA_priorは前完了同チームPAの勝率差、REは開始残り期待得点、RE24_priorは先行PAの得点＋終了RE−開始RE、LIは平滑化した平均絶対WPAの相対値（研究内定義）。RE/LIはtrain参照。提供WEの供給者学習範囲は未検証。現在PA終了後WPA/RE24は記述専用で事前Xにしない。確率差、期待得点、相対倍率、速度Mを合算しない。正が有利とは限らず、LIは重要度である。

得点h1 MとのPearson WE−.0425505/RE−.0987334/LI+.0328115/先行WPA−.0481455/先行RE24−.0617197。NOW Chaseでは先行WPA+.310217/RE24+.354072、Swingは+.367284/+.411151なので「すべて低相関」でもない。全相関・変化量・時点・CI/qは`legacy_indicator_correlations.csv`と元K_metricsの行キーで確認できる。既存時系列例はK_examples/図で保持し、新しい選好例は作らない。

S2/S3にはWE/RE/LI、H3等には先行指標変化があり入力重複がある。低相関は独立有用情報の証明ではない。時点・視点・予測Y・モデルの誤差・非線形関係の違いで不一致が生じ得る。独自情報なのか推定誤差なのかは条件付き追加予測比較・参照データ由来の監査が必要。pS+M=pHの恒等式も独立証拠ではない。指標統合はしない。

## 報告11：事実・原因仮説・不足検証・再設計の対応（最重要）

原因の確度は統計確率でない。独立した検証が揃わないので「高」は付けていない。同じ検証364試合の別集計を独立な支持として加算しない。計算上の確定事実と研究上の潜在原因を区別する。優先度は漏洩・推定対象・成立性・負荷・再現性に基づく。

{md(matrix)}

`facts_causes_missing_tests_redesign.csv`が全15論点の機械可読版。今回確認できるのは保存値の整合性と関連/依存の所在であり、「Hが無意味」「モデルが過学習」「心理的流れがない」の断定ではない。

## 報告12：再設計3案の比較

{md(options)}

A=S、B=H、C=Y、D=推定、E=時間、F=意思決定の候補を`redesign_candidates_A_F.csv`で問題/検証IDへ対応。**最終案は未選定**。先にT13のcoverage/T01の時点・推定対象/T05の対照/T10の能力/T14の評価契約を確認し、その後に必要な案を選ぶ。案3も現行式を変更した実装ではなく検討候補にとどめる。

## 報告13：不足している検証

{md(tasks)}

学習が必要なものは提案のみ。既存予測で比較できることと、新しい条件付き推定・特徴量・再学習を要することを分けた。未使用最終評価へ進むためには、Y/時間軸/対象/機会/凍結候補/採否/多重性/許容誤差/不適格と欠測の扱いを先に固定する必要がある。KのL契約は保存済み設定として保持し、そのまま採用やL実行を承認したものと扱わない。

## 報告14：成果物・監査

新規コード`{REPO/'scripts/run_phase_k_r1.py'}`と`report_phase_k_r1.py`、純粋集計テスト`tests/test_phase_k_r1.py`。研究資料はK-R1計画/本結果/引継ぎ/進捗の4件、READMEは追記。出力実体`{out}`、repo outputに同名リンク。全成果物一覧とサイズ/SHAは`artifact_inventory.csv`、コード指紋は`code_fingerprints.json`。

K-R1テスト13成功・失敗0・skip0。学習を含む旧テスト群は今回未実施とし、Kの141成功/監査1879通過は歴史的記録として参照のみ。391予測のSHA/gameID/一意キー/正分母/有限値/M厳密差/行数/主損失を再検算し、最大主損失誤差0（round_trip読込、17桁）。判定6フラグおよびA/B/Cは391/391で再現。新規結果のp/qは生成せずK保存値を使用。

保護対象A〜K/旧tracked {audit['protected_files']:,}ファイルの開始/終了SHA不変。全ローカルrefs不変、README追記のみ。詳細`final_audit.json`（文書更新後に再照合）、`prediction_reconciliation.csv`、`adoption_gate_reconciliation_391.csv`。最終Y解析0、既存モデルロード0、新規学習/推論/特徴量実装0。cache SHA検査後にtrain/validation既存装飾テーブルだけを読み、対応予測はgame_pkのみの事前検査を通した。原資料からの数値不一致や重大な未解決整合性問題は見つからなかった。coverageの解釈不足は本診断で明示し、元判定を隠れて修正していない。

## 報告15：K-R2への引継ぎ

まずT13で採用条件の適用/未実施/実測不合格を別管理し、T01/T10でS/Hと能力・投球文脈の時点を監査する。次にT05/T06で持続性の有効対照と観測軸、T08/T09で2打者改善とFF符号の再現条件を確定する。意思決定はT11の合法選択可能集合を復元できるまで保留。

S/H/Yの表現不足、推定器の不安定、真の効果の小ささは併存し得るが今回原因は同定していない。基本式の改善案と別時間指標を比較してから次版の設計を決める。検証364試合を再度使う場合は探索/感度と明示し、最終360試合を再設計の選択に使わない。新規学習・特徴量・M設計・閾値・K-R2/K-R3/Lは次の明示的な作業へ残す。現時点で正式M採用や「流れの寿命」の確定へ進む根拠は不足している。
'''
    # Correct table header escaping and derive exact gain ordering for prose.
    report=report.replace('| Ridge |M|四分位 | 球数 | 符号一致 | 不一致球数 |','| Ridge絶対M四分位 | 球数 | 符号一致 | 不一致球数 |')
    (REPO/'docs/phase_k_r1_results.md').write_text(report)
    handoff='''# 作業K-R1からK-R2への引継ぎ

K-R1診断A：完了。新規学習・新規M・新規S/H/Yは未実装、K-R2/K-R3/L未実行。最終360試合Y未使用。研究定義と暫定M式は維持。

- K算出391はA0/B373/C18。意思決定保留は別1。主116、補助275。主60結果予測は改善0/悪化13、打者PA25は2改善、NOW16は4改善。補助を含む19改善を主の成功数と混ぜない。
- 学習期間比較は16仕様のみ。375未実施、8実測基準内、8未達。逆向きのモデル比較42仕様がKの方向付き採否参照から漏れる。未実施と不安定を分け、元KのA0を否定/修正せず次版のcoverageを先に定義する（T13）。
- 2打者改善はswing h3（モデル符号一致47.62%、期間未実施）とwhiff h1（68.91%、期間は基準内）。F26/F27を再現した結果ではない。必要な学習窓感度は提案のみ（T08）。
- FF同27,587球/14,083PAで符号不一致7,677。微小Mで多いが大Mでも残る。Ridge期間安定と系列間不一致を混同しない。負荷/count/ID別診断から原因を断定しない（T09/T10）。
- 正式なH入替え対照は実変更0。自己相関・run・候補共起は持続的因果効果でない。T05–07で有効null/観測過程/イベント時点を決める。
- 意思決定は公式記録の有無と合法選択集合が別。利用可能な代替投手と非交代機会が不明のままMを学習しない（T11）。
- 優先：T13→T01/T10/T14→T05/T06→T08/T09。H構造欠測/冗長性T02/T03とモデルT04、既存指標T12を並行して設計検討。優先は改善期待だけでなく漏洩/推定対象/再現性による。
- 3案比較は選択前。案1基本式＋S/H/Y、案2基本式＋推定安定性、案3イベント時間指標。事実/原因/不足検証/候補表を先に使い、新規学習が要るテストは別依頼で実施する。

詳細はphase_k_r1_results.md報告1〜15、出力のfacts_causes_missing_tests_redesign.csvとprioritized_missing_tests.csv。入力SHA/行キーはevidence_ledger.csv、保護とGitはfinal_audit.json。development_9の未コミット変更のまま引継ぐ。旧成果は上書きしない。最終評価データを候補選びや仕様修正に使用しない。
'''
    (REPO/'docs/phase_k_r1_handoff.md').write_text(handoff)
    progress='''# K-R1診断の進捗（2026-12-16）

工程A：完了。Kの必須3資料全文・391仕様・391対応予測・採否6フラグを照合。原因は未同定のまま、事実/原因候補/不足検証/再設計を15論点・14検証・3案に対応。原Kは不変。

学習安定性の未実施375/基準内8/未達8、モデル比較逆向き42のcoverageを明記。FF同球不一致7,677、打者2改善の分母・安定性を確認。M連続性の有効nullと意思決定分母は未成立。新規学習・特徴量・M実装・最終評価Y解析0、K-R2以降未開始。

実行はREADMEのK-R1節。本報告はdocs/phase_k_r1_results.md、次工程はdocs/phase_k_r1_handoff.md。検証の反復利用を独立再現と扱わない。development_9未コミット。
'''
    (REPO/'docs/progress/K_R1_diagnostic_review.md').write_text(progress)
    readme=REPO/'README.md'
    with readme.open('a') as w:w.write(f'''\n\n## 作業K-R1：既存結果の総点検・原因分析\n\n**A：診断工程完了**。391保存仕様・対応予測を検算しA0/B373/C18、意思決定保留別1を再現。学習安定性375件は未実施で、不安定と同義ではない。FF符号不一致は同27,587球中7,677球。単一原因は断定せず、事実→原因仮説→不足検証→再設計を15論点・14検証・3案に整理した。\n\n[仕様](docs/phase_k_r1_analysis_plan.md)・[15項目の結果](docs/phase_k_r1_results.md)・[K-R2引継ぎ](docs/phase_k_r1_handoff.md)・[進捗](docs/progress/K_R1_diagnostic_review.md)。出力は`output/{out.name}`（iCloud実体）。新規学習・推論・特徴量・M実装なし、最終360試合Y未使用。K-R2/K-R3/Lは未実行。development_9に未コミットで保存。\n\n```sh\n# 必ず未使用の絶対出力パスを指定。既存Kも既存K-R1も上書きしない。\n.venv-research/bin/python -B scripts/run_phase_k_r1.py --output /path/to/phase_k_r1_diagnostic_review_NEW\n.venv-research/bin/python -B scripts/report_phase_k_r1.py --output /path/to/phase_k_r1_diagnostic_review_NEW\n.venv-research/bin/python -B -m unittest discover -s tests -p test_phase_k_r1.py\n```\n\n既存Kのtrain/predict/analyzeは診断時には実行しない。K-R1テストは純粋集計13件のみで、学習を含む既存全テストの再実行はしない。再実行はK-R1以外の追加変更がないdevelopment_9で行い、README追記の重複はレビューする。\n''')
    for pth in [REPO/'docs/phase_k_r1_results.md',REPO/'docs/phase_k_r1_handoff.md',REPO/'docs/progress/K_R1_diagnostic_review.md']:(out/pth.name).write_bytes(pth.read_bytes())
    # Fill provenance metadata for every important stored number on clean reruns.
    ledger=m.read(out/'evidence_ledger.csv');registry=m.read(k/'K_series_registry.csv').set_index('series_id')
    for ix,row in ledger.iterrows():
        sid=row.series_id
        if pd.isna(sid):
            chunks=dict(c.split('=',1) for c in str(row.row_key).split(';') if '=' in c)
            sid=chunks.get('reference',chunks.get('series_id'))
        if sid in registry.index:
            meta=registry.loc[sid]
            for col in ['series_id','y','h','s','history','model_family','scope','unit','n','n_train','games']:
                if col not in ledger:ledger[col]=None
                if pd.isna(ledger.loc[ix,col]):ledger.loc[ix,col]=sid if col=='series_id' else meta.get(col)
    save(ledger,'evidence_ledger')
    # Final protection after report writes.
    before=json.loads((out/'protected_before.json').read_text());changed=[p for p,h in before.items() if not Path(p).is_file() or m.digest(p)!=h]
    env=json.loads((out/'initial_environment.json').read_text());assert not changed and m.refs()==env['refs']
    old=subprocess.check_output(['git','show',env['head']+':README.md'],cwd=REPO);assert readme.read_bytes().startswith(old)
    newfiles=['scripts/run_phase_k_r1.py','scripts/report_phase_k_r1.py','tests/test_phase_k_r1.py','docs/phase_k_r1_analysis_plan.md','docs/phase_k_r1_results.md','docs/phase_k_r1_handoff.md','docs/progress/K_R1_diagnostic_review.md']
    js('code_fingerprints.json',{p:m.digest(REPO/p) for p in newfiles})
    for p in newfiles:
        q=out/'code_snapshot'/p;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((REPO/p).read_bytes())
    final=dict(completion='A:diagnostic review complete; indicator validity not established',branch=m.git('branch','--show-current'),head=m.git('rev-parse','HEAD'),main=m.git('rev-parse','main'),refs=m.refs(),refs_unchanged=m.refs()==env['refs'],protected_files=len(before),changed_existing_files=changed,README_append_only=True,specifications=391,verdicts={'A':0,'B':373,'C':18},decision_held_separately=1,prediction_pairs_reconciled=391,gate_sets_reconciled=391,new_training=0,new_model_inference=0,new_features=0,new_M=0,final360_Y_parsed=0,new_tests=json.loads((out/'test_summary.json').read_text()),source_discrepancies='coverage distinction resolved in diagnosis; K outputs preserved',K_R2_K_R3_L=False)
    js('final_audit.json',final);(out/'final_git_status.txt').write_text(m.git('status','--short')+'\n')
    inv=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=m.digest(p)) for p in out.rglob('*') if p.is_file() and p.name!='artifact_inventory.csv'];save(pd.DataFrame(inv),'artifact_inventory')
    js('report_complete.json',dict(status='completed',artifacts=len(inv),results=str(REPO/'docs/phase_k_r1_results.md')))
    print('Report written, preservation verified:',len(before),'files;',len(directional),'directional passes',flush=True)
if __name__=='__main__':main()
