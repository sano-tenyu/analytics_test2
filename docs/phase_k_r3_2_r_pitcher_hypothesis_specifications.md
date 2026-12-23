# P01〜P12・P06の観測機会

登録済みの仮説文を維持し、09_pitcher_hypotheses/pitcher_hypothesis_specifications.csvへ記録。P01/P02/P07/P08/P11/P12は比較用支持域候補を同一学習・検証試合で抽出。P03は継承走者の終局が起点以前の場合に限定、P04は次攻撃の投球行動分母を抽出。P05は後続の異なる投手の開始順、P09は初回完了PAの純粋性と後続3PA、P10は事後BSとイベント時点のリード喪失を別に記録。これらの厳密な支持域・解釈が未確定なので条件付または保留。P03/04/05/09/10を本格解析する前に対象・対照・調整を確定する。

P06-Aは公式セーブ・BSの事後候補1,674、B/Cは救援で正のリードが3点以内または同点走者が塁上・打席・次打者の範囲4,244。公式SV1,072/BS602。3イニング登板等の公式条件を事前適格に使わない。公式記録とリード維持・喪失を別変数、ホールドを失敗扱いしない。Model0=入口S、1=入口S+前攻撃H、2=入口S+介在守備H、3=両H。P06_model_ready_features.csv.gzとcommon cohort表で、主な集計Hが観測可能な同一対象を保存。WPA・RE24等の欠測を含む拡張Hは感度仕様。前攻撃による点差変化は媒介になり得るため平均関連と状態調整増分を区別。公式ルール9.19・MLB glossary https://www.mlb.com/glossary/standard-stats/blown-save 、https://www.mlb.com/glossary/standard-stats/hold 。

## 追加の厳密な支持域検査

P03（起点まで継承走者解決）、P04（次攻撃Swing分母）、P05（後続投手入口）、P09（初回完了PA後の3PA）の支持域を再抽出した。P03/04/05はB。P09は現在状態を厳密に合わせると支持0件のためC。P10はイベント時点喪失を全公式602件で特定したが、事後的なBS選択および対照定義が未確立のためC。P12は役割×無失点の4群共通支持を確認。P06の最新版はP06_final_model_ready_features.csv.gz、特徴制約はP06_model_feature_contract.json。
