"""Japanese reports generated only from saved training-analysis results."""
import time
import numpy as np
import pandas as pd


def table(frame):
    def fmt(value):
        if pd.isna(value):return '—'
        if isinstance(value,(float,np.floating)):return f'{value:.5g}'
        return str(value).replace('|','／')
    return '| '+' | '.join(frame.columns)+' |\n|'+'|'.join(['---']*len(frame.columns))+'|\n'+'\n'.join('| '+' | '.join(fmt(x) for x in row)+' |' for row in frame.itertuples(index=False,name=None))


def generate_reports(output,p,cases,plans,u,ad,primary,candidates,horizon,checks,settings,started):
    secondary=pd.read_csv(output/'f_hypothesis_secondary_results.csv')
    plan=plans.set_index('hypothesis_id');simple=u.set_index('hypothesis_id')
    def number(value):return '未推定' if pd.isna(value) else f'{value:.5g}'
    rows=[]
    for result in primary.sort_values('hypothesis_id').itertuples():
        n=result.hypothesis_id;c=cases[n];raw=simple.loc[n]
        reason='比較可能なS層が不足するため調整差を推定できない。' if result.status=='insufficient_overlap' else '各群30件・20試合の探索下限を満たさず、参考値または未推定。' if result.status=='insufficient_data' else '定義した共通サポート集団での推定。'
        sensitivity=ad[ad.hypothesis_id.eq(n)&~ad.method.isin(['standardized','paired_event_fixed'])]
        rows.append(f'''## 仮説{n}　{plan.at[n,'description']}

分析単位は{c.unit}、起点は{plan.at[n,'reference_time']}。Sは{plan.at[n,'S']}、Hは{c.history}、Yは{c.outcome}。

比較群Aは「{c.group_A}」、Bは「{c.group_B}」。学習起点{len(c.data):,}件のうち、比較前はA {int(raw.n_A_before):,}件・B {int(raw.n_B_before):,}件。共通サポート内はA {int(result.n_A):,}件・B {int(result.n_B):,}件、{int(result.n_games):,}試合。

単純差 {number(raw.effect)}、調整差 {number(result.effect)}、95%区間 [{number(result.ci_low)}, {number(result.ci_high)}]、単位は{c.outcome_unit}。FDR q値 {number(result.q_value)}、分類は{result.classification}。確率差の0.01は1パーセントポイント。

{reason}

感度比較の件数と区間は次のとおり。

{table(sensitivity[['method','n_A','n_B','effect','ci_low','ci_high','status']])}

共通サポート外は{int(result.excluded_support) if pd.notna(result.excluded_support) else 0:,}件。推定方法は{result.method}。{c.note}

補助結果は次の表に記録する。主要36比較のFDR分類には混在させない。

{table(secondary[secondary.hypothesis_id.eq(n)][['outcome','n_A','n_B','effect','ci_low','ci_high','status']])}

探索結果はこの条件の関連を表す。CIが0をまたぐ場合や重なり不足では結論を保留する。後続G/Hではこの履歴と関連履歴を候補に残し、未知データの予測改善を別途検証する。検証364試合で確認する項目は、同一定義・同一層別規約での方向・区間・保持率。最終評価360試合はここでは結果を使用していない。
''')
    overview=primary[['hypothesis_id','n_A','n_B','effect','ci_low','ci_high','q_value','classification']]
    text='# 作業F　36仮説の探索的分析\n\n学習1,705試合に限定。判定B。各比較の事前定義はf_hypothesis_analysis_plan.csv。結果は探索的な関連であり、心理状態や因果効果の証明として扱わない。\n\n'+table(overview)+'\n\n'+'\n'.join(rows)
    (output/'f_36_hypotheses_report.md').write_text(text)
    baseline=pd.read_csv(output/'f_baseline_summary.csv');yd=pd.read_csv(output/'f_outcome_distribution.csv')
    selected=baseline[baseline.indicator.isin(['PA','games','completed','AVG','official_OBP','SLG','research_reach_rate','home_run_rate','strikeout_rate'])]
    (output/'f_eda_report.md').write_text('# 学習データの基礎集計\n\n'+table(selected)+'\n\n## 主要Y\n\n'+table(yd[['column','available','missing_rate','mean','median','std']])+'\n\n割合はそれぞれ分母をCSVに記録。研究用出塁は安打・非敬遠四球・死球、公式OBP型は敬遠を含む四球を使用する。Chase/ZoneのPA平均は有効な投球のある打席の平均で、投球全体の比率は別の分子・分母で計算した。固定長の未来窓は打切りを欠損に保つ。イニング終了までのYと混合しない。\n\n図はfigures/overall_eda。イニング・点差・アウト・走者別の指標分布はf_metric_distributions.csv。')
    top=candidates.assign(abs_within_S=candidates.within_S_correlation.abs()).sort_values('abs_within_S',ascending=False).head(30)
    sig=primary[primary.classification.isin(['positive_association','negative_association'])]
    (output/'f_candidate_factors_report.md').write_text('# 履歴候補\n\n## 状態調整後の関連\n\n'+table(sig[['hypothesis_id','effect','ci_low','ci_high','q_value','classification']])+'\n\n## Hの単変量スクリーニング\n\n'+table(top[['feature','n','missing_rate','simple_correlation','within_S_correlation','max_abs_other_H_correlation','assessment']])+'\n\nこの相関は同じS層の平均との差を用いた記述量。多変量モデルの追加予測価値はG/H/Iで検証する。強い重複・小さい単純相関だけで候補を捨てない。H1イニング間、H2到達経路、H3得点・WE推移、H4連続性、H5行動、H6介入、H7経過時間を持ち越す。仮説12は最終勝者で後から分けた記述分析で、予測特徴量の効果量とは別に解釈する。')
    (output/'f_methodology_report.md').write_text('''# 比較・不確実性の方法

主たるEDAと36仮説の比較は学習1,705試合。検証364試合のYは今回参照せず、定義固定後の独立した確認へ保持。最終評価360試合ではキー・スキーマ・行数・欠損可用性の品質確認のみ。結果の分布・勝敗・効果は集計していない。

主要比較は事前に各仮説1つを設定し、分析計画を効果の計算前に保存。3と20等の多分類・連続Hは補助表で扱う。仮説4・10の閾値は学習のHの33/67分位点だけで固定。仮説12のWE45〜55%はE-2の既存定義を使用。

単純比較はAとBの平均差。主要なS調整は回・表裏・点差・アウト・走者の正確一致による層別標準化。各群2件以上を持つ層だけ残し、保持集合のプールした層頻度を同じ標準集団の重みとして両群に付与。追加感度分析ではWE階級・LI区分・左右・先行球数区分を一致させる。仮説16は累積総得点も一致。24・29は投手IDも一致させた比較を補助保存。共通サポートと保持率を報告し、平均が異なる対象集団へ変わったことを明示する。

95%区間は試合単位に合算した線形化影響量のサンドイッチ標準誤差に正規近似1.96を使用。標準化の層重みは保持された有限標本の目標集団として固定する。仮説12・13は同一試合または同一イベントの対応差を作り、試合でクラスター化。イベント両側を独立な試合として扱わない。

各群30以上かつ20試合以上で推定可能とする。これは本作業で採用した探索上の下限で、差を見て調整していない。足りない場合は数値があっても参考値。無効な比較はFDR分類から外す。推定可能な主要比較のp値にBenjamini–Hochberg補正を1回適用し、CIの方向とq<0.05で関連方向を分類する。補助比較は主要FDRと混在させない。

今回の数値は履歴群間の標準化差。Mの推定はSのみとS+Hの期待値モデルを比較するG/H/Iで行う。

SMDは調整前のプール標準偏差を尺度とし、標準化後は同じ尺度の加重平均差を使用。カテゴリは水準ごとの指示変数。正確一致したSのSMDは小さくても、能力・チーム・カウントや戦略の未観測交絡は残る。

履歴窓のない起点を出来事0回の対照に含めない。持続性の本塁打・得点は先行1PAが存在する起点に、失策は同一投手の先行PAが存在する起点に限定する。他の履歴の対照は条件に該当しない通常の起点で、主要36比較と同一の対照条件とは限らない。

PA起点の未来第1PAは、その開始時点でこれから行われる当該PA。Hはその前の完了PAだけを用いる。HR後・失策後などの履歴を現在PA自身の結果で定義しない。固定起点の1〜5PAの比較では、各hで利用可能な群と5PAすべて観測された同一コホートを併記する。後続状態の変化があるので差の変化を減衰係数と解釈しない。
''')
    failures=[r for r in checks if not r['passed']]
    audit=f'''# 作業F監査

全件品質確認後、学習{p.game_pk.nunique():,}試合・{len(p):,}観測PA、共通条件{p.core.sum():,}PAを探索。36項目を結果表に保持。推定可能な主要比較は{primary.status.eq('estimated').sum()}件。分類 {primary.classification.value_counts().to_dict()}。

検証{len(checks)}項目、失敗{len(failures)}。分析単位のキー、試合分割、先行H、固定窓欠損、補完済み指標、役割除外、件数、区間、元入力ハッシュを保存後に確認した。実行環境 {settings['software']}。乱数シード{settings['seed']}。推定器は乱数を使わない固定手順。実行時間{time.time()-started:.1f}秒。

元入力のA〜E-2を変更する処理は含めない。大きなCSVとキャッシュはiCloudへ保存し、Gitにはコード・テスト・Markdownと小規模サマリーを登録する。32等の直後WEが未確定の起点、暴投の狭い共通サポート、打者内2先行打席の不足、選択されたバント観測の制約を残す。

最終評価用のYに対する探索は禁止し、読み込み入口でtrain以外を結果計算前に除外した。キャッシュは入力指標と分割のハッシュを照合して再利用する。再実行時の同一性は別のreproducibility_check.jsonを参照。
'''
    (output/'f_audit_report.md').write_text(audit)
    (output/'f_next_steps.md').write_text('''# G・H・Iへの引継ぎ

Gでは開始時点のSのみ、Hでは同じSと先行Hを使用し、同じ学習・検証・最終評価区分で比較する。主Yは次1PA出塁、未来3PA得点、未来5PA得点数、現在半回残り得点、次回攻撃得点。対象数と欠損はf_model_handoff.csv。

履歴の入手不能と出来事0回を区別し、将来の窓存在は説明変数へ入れない。役割・終了状態の品質管理列は対象選択に使い、結果予測の入力へ無条件に追加しない。相関の重複を含む事前候補は保持して正則化や相互作用を検討する。

学習EDAの候補を固定してから検証364試合で方向と保持率、予測損失・キャリブレーションを確認する。最終評価360試合は定義・モデル選択を終えた後に使用する。仮説12の勝者による事後記述、成功進塁後の比較、投手交代などの非ランダムな介入はそれぞれ別の推論対象として扱う。
''')
