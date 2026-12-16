# 作業K：暫定Mの多面的検証・指標としての妥当性

## 報告1：工程の総合判定

**B：条件付き完了。** K0〜K6の実装・実行・評価・監査・資料更新を完了。意思決定の実際の選択可能性を含む判断機会の分母は未復元のため、意思決定Mを保留した。この不足を0効果や0確率に置き換えていない。工程判定Bと下記の指標別A/B/Cは別。

定義を維持：流れとは、現在の試合状況だけでは説明できない、そこに至るまでの成功・失敗や試合展開が、その後の意思決定・行動・結果に及ぼす持続的な影響である。

391系列のM（モデル・現在状態・履歴・時間幅の各版）と意思決定保留1件を評価した。事前採否はA=0、B=373、C=19。Cは性能悪化18版と意思決定分母未成立1件を区別する。得点/出塁/Kの主60比較に改善はなく13比較で損失増。PA行動40比較では2比較、NOW16比較では4比較に小さな損失減少があったが、Aの再現性条件を満たすMはなかった。

例えば、投球直前FF球速の文脈調整RidgeではRMSE 3.301211→3.289125 km/h（差−0.012087、95%区間−0.017054〜−0.007880、q=0.000051）。HGBでも差−0.006503だった。一方、同じ場面のMはRidge/HGB間でSpearman 0.473470、符号一致72.17%であり、予測改善と個々のMの安定性は別である。時系列の自己相関があっても、この不確実性は消えない。

MはH追加による予測期待値差、ΔLは予測損失差、時系列はMの連続的特徴。それぞれを区別し、心理状態・持続的因果効果・正式な流れの強度とは扱わない。L未実行。正式開始/終了閾値・単一総合Mは作っていない。

## 報告2：Git

作業ブランチdevelopment_8。HEAD/main e3a74ecc13a9b9d14fea3a42b3848dce7160f5e2。development_7=05cddc6dfb888dc9ac4351d7e5b65e082ba7d249、Jは05cddc6として安全に引継ぎ済みで開始時クリーン。禁止Git操作、リモート操作なし。Kは未コミット。main・他ブランチ・HEADは不変。旧成果3763ファイルと既存プロジェクトファイルを照合し、READMEは追記のみ。

## 報告3：使用データと保護

| official_event_rows | pitch_number_gaps | partition | games | observed_PA | completed_PA | core_anchors | raw_pitches | missing_J_runs | mixed_pitcher_PA | mixed_batter_PA | min_date | max_date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 202465 | 0 | train | 1705 | 129289 | 128988 | 103808 | 502345 | 332 | 36 | 18 | 2026-03-25 | 2026-08-04 |
| 43703 | 0 | validation | 364 | 27640 | 27567 | 22931 | 108091 | 81 | 7 | 2 | 2026-08-05 | 2026-08-31 |

train1705、validation364の固定ゲームIDを維持。最終360試合のY値解析0件。Jの封印済みキャッシュをSHA検査して使用し、I/J予測もgame_pkのバイナリ事前検査を通してからYを解析。元の混在CSVへの解析フォールバックなし。物理ハッシュI/OとY値解析を区別する。未来PA・対象球の不在はNaN。K_behavior_observation_rates.csvにh別のPA存在と行動機会の観測を別に保存した。多重に予測したh・モデルの行数をユニークPA/投球数へ加算していない。

## 報告4：各領域のM定義と算出状況

| domain | defined | M_computed | performance_evaluated | series | canonical_series | A | B | C | status |
|---|---|---|---|---|---|---|---|---|---|
| score | True | True | True | 114 | 24 | 0 | 100 | 14 | evaluated with reused validation; final confirmation reserved for L |
| reach | True | True | True | 40 | 11 | 0 | 36 | 4 | evaluated with reused validation; final confirmation reserved for L |
| strikeout | True | True | True | 39 | 10 | 0 | 39 | 0 | evaluated with reused validation; final confirmation reserved for L |
| batter_behavior | True | True | True | 118 | 52 | 0 | 118 | 0 | evaluated with reused validation; final confirmation reserved for L |
| pitcher_behavior | True | True | True | 80 | 32 | 0 | 80 | 0 | evaluated with reused validation; final confirmation reserved for L |
| decision | True | False | False | 0 | 0 | 0 | 0 | 1 | feasible decision denominator not established; M withheld |

得点/出塁/KはJの同一攻撃チームの個別未来hPA、Iの累積窓は別系列。打者行動はチーム後続PA、投手行動は連続登板内PA。NOWは各物理球直前の別時点。機会数0や不明は欠損。球速はkm/h、位置はfeet、出塁等と行動率は確率差、得点数は期待得点数差。正は対象Yの増加であり有利を意味しない。

定義・特徴量・対象・系列ごとのモデル/参照時点/単位/件数はK_series_registry.csv、固定条件はphase_k_analysis_plan.md。PA行動は既存H7を主、H4感度。S0/S2/S3は既存定義を変更せず利用。NOW追加現在情報はカウント、過去投球数、左右、球場、現在選手ID、観測役割、前球種。現球の観測球種・位置・結果をXに入れない。

意思決定の実記録の可用性：

| partition | observed_PA_rows | recorded_change | recorded_continuation | unknown_record | available_relievers_at_decision_known | legal_choices_at_decision_established | full_decision_risk_set_established | M_computed | reason |
|---|---|---|---|---|---|---|---|---|---|
| train | 129289 | 10547 | 114852 | 3890 | 0 | 0 | False | False | J risk set is observed starts, not verified feasible decisions; active/available bullpen players, substitution constraints/exceptions and injury eligibility not reconstructed |
| validation | 27640 | 2270 | 24517 | 853 | 0 | 0 | False | False | J risk set is observed starts, not verified feasible decisions; active/available bullpen players, substitution constraints/exceptions and injury eligibility not reconstructed |

Jの実際に交代/続投した開始場面を、合法的に選べた代替投手や利用可能選手が確定した意思決定集合とは見なさない。交代した場面だけから確率を学習していない。代打・代走・バントの記録件数もK_other_decision_availability.csvに保存したが、非選択の分母/意図が未成立のため正式Mを生成しない。投手交代確率と交代後の得点影響も別である。

## 報告5：K1 基本統計

以下はh1とI既存累積の代表系列。全h・全感度モデルはK_basic.csv。分布は各PA/投球を1観測として集計、予測性能は実機会数で重み付ける。数値同値1e-12と、表示スケール感度（確率.001/.005/.01等）を区別し、実質効果/流れの発生閾値にはしない。全て異なる単位ごとに保持した。

| series_id | unit | n | mean | median | std | mean_abs | positive | negative |
|---|---|---|---|---|---|---|---|---|
| I_Y1 | probability | 19294 | 7.64241e-05 | -0.000330052 | 0.00670381 | 0.00518537 | 0.475744 | 0.524256 |
| I_Y2 | probability | 18868 | -4.5375e-05 | 0.000720966 | 0.00588121 | 0.00359538 | 0.574412 | 0.425588 |
| I_Y3 | expected_runs | 18255 | 0.000315968 | -4.07924e-05 | 0.02256 | 0.0108731 | 0.493728 | 0.506272 |
| I_Y4 | probability | 19294 | -0.000138323 | -0.000109922 | 0.0068231 | 0.00386548 | 0.486265 | 0.513735 |
| I_Y5 | probability | 18253 | 0.000154774 | -0.000185384 | 0.00696574 | 0.0040876 | 0.460417 | 0.539583 |
| J_reach_h1_S0_H4_linear | probability | 22931 | -0.000157089 | -0.000716253 | 0.00450367 | 0.0027967 | 0.386115 | 0.613885 |
| J_runs_h1_S0_H4_hist | expected_runs | 22924 | -4.87137e-05 | 0.00016013 | 0.00832415 | 0.00259081 | 0.557712 | 0.442288 |
| J_score_h1_S0_H4_hist | probability | 22924 | -3.44172e-05 | 0.000213513 | 0.00412744 | 0.00182955 | 0.605697 | 0.394303 |
| J_strikeout_h1_S0_H4_linear | probability | 22931 | 0.000310105 | 0.000364434 | 0.0141564 | 0.0107932 | 0.51668 | 0.48332 |
| K_NOW_FF_velocity_h1_NOW_H7_linear | km/h | 27587 | -0.0010729 | -0.0575472 | 0.224712 | 0.16358 | 0.366549 | 0.633451 |
| K_NOW_chase_h1_NOW_H7_hist | probability | 47602 | -2.34171e-05 | -0.000616959 | 0.00404527 | 0.00304066 | 0.429751 | 0.570249 |
| K_NOW_swing_h1_NOW_H7_hist | probability | 89943 | -4.88948e-05 | -0.00108184 | 0.00607726 | 0.00453745 | 0.413895 | 0.586105 |
| K_NOW_zone_h1_NOW_H7_hist | probability | 89943 | -2.72215e-05 | -0.000137499 | 0.00258455 | 0.00191657 | 0.475312 | 0.524688 |
| K_PA_FF_share_h1_S0_H7_hist | probability | 22878 | -5.81236e-05 | -0.00120741 | 0.00989764 | 0.00743632 | 0.44969 | 0.55031 |
| K_PA_FF_velocity_h1_S0_H7_hist | km/h | 14083 | -0.00460842 | -0.0769414 | 0.333125 | 0.219705 | 0.308883 | 0.691117 |
| K_PA_chase_h1_S0_H7_linear | probability | 18747 | -0.000135713 | 0.000375197 | 0.0108786 | 0.00823893 | 0.515709 | 0.484291 |
| K_PA_first_swing_h1_S0_H7_hist | probability | 22878 | -0.000161578 | -0.00297674 | 0.0174188 | 0.0136648 | 0.433779 | 0.566221 |
| K_PA_swing_h1_S0_H7_linear | probability | 22878 | -0.000125142 | -0.000753083 | 0.0106061 | 0.0080555 | 0.467698 | 0.532302 |
| K_PA_whiff_h1_S0_H7_linear | probability | 21785 | -0.000230072 | -0.00120836 | 0.00823566 | 0.00615581 | 0.436768 | 0.563232 |
| K_PA_zone_h1_S0_H7_linear | probability | 22878 | 5.23378e-07 | -0.000338943 | 0.00311008 | 0.00216578 | 0.440336 | 0.559664 |
| K_PA_zone_swing_h1_S0_H7_linear | probability | 21281 | -0.000175874 | -0.00183762 | 0.0112767 | 0.00858952 | 0.44185 | 0.55815 |

## 報告6：K2 時系列・対照・変化候補

主h1系列のlag1：

| series_id | n | effect | ci_low | ci_high |
|---|---|---|---|---|
| J_reach_h1_S0_H4_linear | 21964 | 0.499897 | 0.435918 | 0.567667 |
| J_runs_h1_S0_H4_hist | 21952 | 0.220304 | 0.158501 | 0.277839 |
| J_score_h1_S0_H4_hist | 21952 | 0.18793 | 0.156384 | 0.221051 |
| J_strikeout_h1_S0_H4_linear | 21964 | 0.760781 | 0.749624 | 0.773446 |
| K_NOW_FF_velocity_h1_NOW_H7_linear | 10622 | 0.817957 | 0.796568 | 0.833809 |
| K_NOW_chase_h1_NOW_H7_hist | 24579 | 0.727495 | 0.716721 | 0.739518 |
| K_NOW_swing_h1_NOW_H7_hist | 88922 | 0.641056 | 0.635097 | 0.646732 |
| K_NOW_zone_h1_NOW_H7_hist | 87255 | 0.472108 | 0.460116 | 0.483077 |
| K_PA_FF_share_h1_S0_H7_hist | 20182 | 0.362375 | 0.337592 | 0.385656 |
| K_PA_FF_velocity_h1_S0_H7_hist | 8792 | 0.263224 | 0.209627 | 0.318794 |
| K_PA_chase_h1_S0_H7_linear | 14659 | 0.251726 | 0.2312 | 0.27215 |
| K_PA_first_swing_h1_S0_H7_hist | 21860 | 0.0396325 | 0.0237134 | 0.0557869 |
| K_PA_swing_h1_S0_H7_linear | 21860 | 0.161354 | 0.145199 | 0.17845 |
| K_PA_whiff_h1_S0_H7_linear | 19812 | 0.348953 | 0.32864 | 0.367099 |
| K_PA_zone_h1_S0_H7_linear | 20182 | 0.105499 | 0.0929352 | 0.118226 |
| K_PA_zone_swing_h1_S0_H7_linear | 18886 | 0.0836615 | 0.066382 | 0.103624 |

M欠損を詰めず元の全完了PA/物理投球の軸に戻し、試合・攻撃チーム・登板を越えて誤接続しない。全lag1〜10と|M|、同一半/半を越える区間/交代ありなしはK_ACF.csv。符号runは観測上の同符号連続数で、境界や欠損による打切りをK_runs.csvへ保存。真の流れ寿命ではない。

3/5窓独立innovation、PA内共有の投球基準、5点ブロック順序変更、S0完全一致内Hベクトル入替えを比較した。K_H_permutation_availability.csvに交換可能・実際に変わった割合がある。現在状態と履歴の結合や重複を完全に再現する正式nullではない。S0完全一致内のH入替えは全16主h1系列で履歴が実際に変わった割合0だった。PA開始時は同じ試合内で同一S0の交換相手がなく、投球内の同一S0では元のPA履歴が同じためである。この対照は実質的な検証が成立していない。データを都合よく緩めていない。

移動窓やブロック対照では欠損配置によって比較可能な端点が減る。K_ACF_control_matched.csvには観測Mと各対照の両方がある同一端点だけの相関を追加保存し、対象件数の違いを混同しない。これは比較対象を揃える品質確認で、正式なnull検定や追加予測価値の検定ではない。自己相関だけを持続的影響の証拠にしない。

減衰は事前指定イベントを起点とした後続の更新M変化で調べた（K_event_path.csv）。同じ起点のh別予測差と、後続時点にS/Hを更新したMを区別。未来ピークを選んだ指数減衰や寿命は推定しない。差分順位/CUSUMの候補は探索的にのみ保存し、全行formal_flow_boundary=False。パラメータ.975/.995順位、CUSUM3/5SDを正式閾値に採用していない。

## 報告7：K3 WE・WPA・RE・RE24・LI

| series_id | indicator | effect | spearman | time |
|---|---|---|---|---|
| J_reach_h1_S0_H4_linear | WE_start | -0.00290906 | -0.0398293 | available_before_reference_time |
| J_reach_h1_S0_H4_linear | RE_start | -0.0205231 | -0.0362107 | available_before_reference_time |
| J_reach_h1_S0_H4_linear | LI_start | -0.00760152 | 0.0209496 | available_before_reference_time |
| J_reach_h1_S0_H4_linear | WPA_prior | 0.00890969 | 0.00610338 | available_before_reference_time |
| J_reach_h1_S0_H4_linear | RE24_prior | 0.00200509 | 0.00940227 | available_before_reference_time |
| J_runs_h1_S0_H4_hist | WE_start | -0.0218 | -0.123728 | available_before_reference_time |
| J_runs_h1_S0_H4_hist | RE_start | -0.0483127 | 0.0401112 | available_before_reference_time |
| J_runs_h1_S0_H4_hist | LI_start | 0.0108792 | 0.0325352 | available_before_reference_time |
| J_runs_h1_S0_H4_hist | WPA_prior | -0.0176363 | 0.00221186 | available_before_reference_time |
| J_runs_h1_S0_H4_hist | RE24_prior | -0.030337 | 0.0538076 | available_before_reference_time |
| J_score_h1_S0_H4_hist | WE_start | -0.0425505 | -0.0680523 | available_before_reference_time |
| J_score_h1_S0_H4_hist | RE_start | -0.0987334 | 0.0395658 | available_before_reference_time |
| J_score_h1_S0_H4_hist | LI_start | 0.0328115 | 0.0810343 | available_before_reference_time |
| J_score_h1_S0_H4_hist | WPA_prior | -0.0481455 | -0.00927461 | available_before_reference_time |
| J_score_h1_S0_H4_hist | RE24_prior | -0.0617197 | 0.0216248 | available_before_reference_time |
| J_strikeout_h1_S0_H4_linear | WE_start | -0.00775495 | -0.00789134 | available_before_reference_time |
| J_strikeout_h1_S0_H4_linear | RE_start | -0.0118616 | -0.0195339 | available_before_reference_time |
| J_strikeout_h1_S0_H4_linear | LI_start | 0.0441277 | 0.00225864 | available_before_reference_time |
| J_strikeout_h1_S0_H4_linear | WPA_prior | -0.0127695 | -0.00493398 | available_before_reference_time |
| J_strikeout_h1_S0_H4_linear | RE24_prior | -0.00404189 | -0.0105862 | available_before_reference_time |
| K_NOW_FF_velocity_h1_NOW_H7_linear | WE_start | -0.00628689 | 0.0375071 | available_before_reference_time |
| K_NOW_FF_velocity_h1_NOW_H7_linear | RE_start | -0.00463402 | 0.152023 | available_before_reference_time |
| K_NOW_FF_velocity_h1_NOW_H7_linear | LI_start | 0.0128629 | 0.109595 | available_before_reference_time |
| K_NOW_FF_velocity_h1_NOW_H7_linear | WPA_prior | 0.0330106 | 0.106333 | available_before_reference_time |
| K_NOW_FF_velocity_h1_NOW_H7_linear | RE24_prior | 0.0352535 | 0.101538 | available_before_reference_time |
| K_NOW_chase_h1_NOW_H7_hist | WE_start | 0.0405787 | 0.0364552 | available_before_reference_time |
| K_NOW_chase_h1_NOW_H7_hist | RE_start | 0.0411916 | -0.000842835 | available_before_reference_time |
| K_NOW_chase_h1_NOW_H7_hist | LI_start | 0.0265729 | 0.018162 | available_before_reference_time |
| K_NOW_chase_h1_NOW_H7_hist | WPA_prior | 0.310217 | 0.302608 | available_before_reference_time |
| K_NOW_chase_h1_NOW_H7_hist | RE24_prior | 0.354072 | 0.334867 | available_before_reference_time |
| K_NOW_swing_h1_NOW_H7_hist | WE_start | 0.0257868 | 0.0261878 | available_before_reference_time |
| K_NOW_swing_h1_NOW_H7_hist | RE_start | 0.0249278 | 0.0743443 | available_before_reference_time |
| K_NOW_swing_h1_NOW_H7_hist | LI_start | 0.0332099 | 0.059401 | available_before_reference_time |
| K_NOW_swing_h1_NOW_H7_hist | WPA_prior | 0.367284 | 0.350284 | available_before_reference_time |
| K_NOW_swing_h1_NOW_H7_hist | RE24_prior | 0.411151 | 0.38261 | available_before_reference_time |
| K_NOW_zone_h1_NOW_H7_hist | WE_start | -0.0211292 | -0.027863 | available_before_reference_time |
| K_NOW_zone_h1_NOW_H7_hist | RE_start | 0.0221544 | 0.0142039 | available_before_reference_time |
| K_NOW_zone_h1_NOW_H7_hist | LI_start | 0.0283631 | 0.0126324 | available_before_reference_time |
| K_NOW_zone_h1_NOW_H7_hist | WPA_prior | 0.0573516 | 0.0765413 | available_before_reference_time |
| K_NOW_zone_h1_NOW_H7_hist | RE24_prior | 0.0650494 | 0.0871714 | available_before_reference_time |
| K_PA_FF_share_h1_S0_H7_hist | WE_start | 0.0200137 | 0.0628409 | available_before_reference_time |
| K_PA_FF_share_h1_S0_H7_hist | RE_start | 0.0504735 | 0.0936174 | available_before_reference_time |
| K_PA_FF_share_h1_S0_H7_hist | LI_start | 0.0084734 | 0.0282469 | available_before_reference_time |
| K_PA_FF_share_h1_S0_H7_hist | WPA_prior | -0.0619691 | -0.0275995 | available_before_reference_time |
| K_PA_FF_share_h1_S0_H7_hist | RE24_prior | -0.0688275 | -0.0445239 | available_before_reference_time |
| K_PA_FF_velocity_h1_S0_H7_hist | WE_start | 0.0257281 | 0.0959166 | available_before_reference_time |
| K_PA_FF_velocity_h1_S0_H7_hist | RE_start | -0.0394939 | 0.167768 | available_before_reference_time |
| K_PA_FF_velocity_h1_S0_H7_hist | LI_start | -0.0343631 | 0.0824048 | available_before_reference_time |
| K_PA_FF_velocity_h1_S0_H7_hist | WPA_prior | -0.111813 | -0.0436861 | available_before_reference_time |
| K_PA_FF_velocity_h1_S0_H7_hist | RE24_prior | -0.120848 | -0.0435682 | available_before_reference_time |
| K_PA_chase_h1_S0_H7_linear | WE_start | -0.00525643 | 0.00327683 | available_before_reference_time |
| K_PA_chase_h1_S0_H7_linear | RE_start | 0.0442433 | 0.0239455 | available_before_reference_time |
| K_PA_chase_h1_S0_H7_linear | LI_start | 0.0307877 | 0.0544062 | available_before_reference_time |
| K_PA_chase_h1_S0_H7_linear | WPA_prior | 0.230358 | 0.142193 | available_before_reference_time |
| K_PA_chase_h1_S0_H7_linear | RE24_prior | 0.256418 | 0.177672 | available_before_reference_time |
| K_PA_first_swing_h1_S0_H7_hist | WE_start | -0.0363902 | -0.00882287 | available_before_reference_time |
| K_PA_first_swing_h1_S0_H7_hist | RE_start | -0.108009 | -0.00391181 | available_before_reference_time |
| K_PA_first_swing_h1_S0_H7_hist | LI_start | -0.0132263 | 0.0388634 | available_before_reference_time |
| K_PA_first_swing_h1_S0_H7_hist | WPA_prior | 0.112969 | 0.0989537 | available_before_reference_time |
| K_PA_first_swing_h1_S0_H7_hist | RE24_prior | 0.126363 | 0.101791 | available_before_reference_time |
| K_PA_swing_h1_S0_H7_linear | WE_start | -0.00961306 | -0.0144832 | available_before_reference_time |
| K_PA_swing_h1_S0_H7_linear | RE_start | 0.0530524 | 0.0209291 | available_before_reference_time |
| K_PA_swing_h1_S0_H7_linear | LI_start | 0.0328031 | 0.0572393 | available_before_reference_time |
| K_PA_swing_h1_S0_H7_linear | WPA_prior | 0.29152 | 0.177784 | available_before_reference_time |
| K_PA_swing_h1_S0_H7_linear | RE24_prior | 0.324122 | 0.218687 | available_before_reference_time |
| K_PA_whiff_h1_S0_H7_linear | WE_start | -0.0095409 | 0.00268309 | available_before_reference_time |
| K_PA_whiff_h1_S0_H7_linear | RE_start | -0.0290989 | 0.0394609 | available_before_reference_time |
| K_PA_whiff_h1_S0_H7_linear | LI_start | 0.0852096 | 0.0876913 | available_before_reference_time |
| K_PA_whiff_h1_S0_H7_linear | WPA_prior | -0.021834 | -0.0576621 | available_before_reference_time |
| K_PA_whiff_h1_S0_H7_linear | RE24_prior | -0.0278737 | -0.0552354 | available_before_reference_time |
| K_PA_zone_h1_S0_H7_linear | WE_start | 0.0123219 | 0.01747 | available_before_reference_time |
| K_PA_zone_h1_S0_H7_linear | RE_start | 0.0134904 | -0.0817022 | available_before_reference_time |
| K_PA_zone_h1_S0_H7_linear | LI_start | 0.0258028 | -0.00544185 | available_before_reference_time |
| K_PA_zone_h1_S0_H7_linear | WPA_prior | 0.348137 | 0.368197 | available_before_reference_time |
| K_PA_zone_h1_S0_H7_linear | RE24_prior | 0.392759 | 0.426027 | available_before_reference_time |
| K_PA_zone_swing_h1_S0_H7_linear | WE_start | -0.0134546 | -0.0189548 | available_before_reference_time |
| K_PA_zone_swing_h1_S0_H7_linear | RE_start | 0.0477586 | 0.0404155 | available_before_reference_time |
| K_PA_zone_swing_h1_S0_H7_linear | LI_start | 0.0219755 | 0.0621255 | available_before_reference_time |
| K_PA_zone_swing_h1_S0_H7_linear | WPA_prior | 0.284068 | 0.160959 | available_before_reference_time |
| K_PA_zone_swing_h1_S0_H7_linear | RE24_prior | 0.315605 | 0.19537 | available_before_reference_time |

全系列と差分はK_metrics.csv。WE/RE/LIは参照時点前、先行WPA/RE24は前完了PA、現在WPA/RE24は終了後の記述比較と区別。RE/LIはtrain参照で、保存モデル再予測も各モデルが持つ学習時mapperを再利用。LIは研究内の経験的LIで公開LIと同一とは保証しない。Savant WEの供給元学習データは未検証。低相関を独自予測価値とせず、pS+M=pHという恒等式を独立な証拠にしない。

## 報告8：K4 モデル・S・H・学習安定性

K_model_state_history_stability.csvに同じY/h/参照時点/共通観測での相関・符号一致・平均絶対差・絶対M上位10%Jaccard。Logistic対HGB、連続Ridge対HGB、S0/S2/S3、H4/H7、Iの累積Y2/Y4のH1〜H7を比較した。Iの旧グリッドCSVの丸めによる順位差を避けるため凍結モデルと保存mapperから同じ対象へ再予測し、旧予測との一致検査後に17桁保存した。既存モデル/予測を上書きしていない。

K_training_period_stability.csvは同じ検証場面を学習の初期40/60/80%側モデルと全学習モデルで予測した差。K_training_window_M_ranges_not_CI.csvの範囲は再学習期間別の値であり点ごとの95%CIではない。固定モデルbootstrapも学習・選択の不確実性を含まない。S3のIDは能力の完全な調整ではなく、OHEの稀カテゴリ集約もある。

性能主比較（負の差が改善、主指標別・事前ファミリーBH）：

| domain | scope | comparisons | lower_loss | higher_loss |
|---|---|---|---|---|
| batter_behavior | NOW | 8 | 1 | 0 |
| batter_behavior | PA | 25 | 2 | 0 |
| pitcher_behavior | NOW | 8 | 3 | 0 |
| pitcher_behavior | PA | 15 | 0 | 0 |
| reach | J_individual_PA | 15 | 0 | 2 |
| score | J_individual_PA | 30 | 0 | 11 |
| strikeout | J_individual_PA | 15 | 0 | 0 |

h1の主候補およびNOWの主指標の実数値：

| series_id | s_loss | h_loss | difference | ci_low | ci_high | q_value | conclusion |
|---|---|---|---|---|---|---|---|
| J_reach_h1_S0_H4_linear | 0.621279 | 0.621302 | 2.32262e-05 | -0.000120059 | 0.00013823 | 0.793262 | not_confirmed |
| J_runs_h1_S0_H4_hist | 0.172085 | 0.172221 | 0.000136163 | 2.11192e-05 | 0.00023499 | 0.0263699 | higher_loss |
| J_score_h1_S0_H4_hist | 0.24135 | 0.241422 | 7.14361e-05 | -5.71645e-05 | 0.000180895 | 0.411742 | not_confirmed |
| J_strikeout_h1_S0_H4_linear | 0.527501 | 0.527164 | -0.000336329 | -0.000794234 | 0.000153066 | 0.620396 | not_confirmed |
| K_NOW_FF_velocity_h1_NOW_H7_linear | 3.30121 | 3.28912 | -0.0120868 | -0.0170537 | -0.00788039 | 5.09842e-05 | lower_loss |
| K_NOW_chase_h1_NOW_H7_hist | 0.590643 | 0.590637 | -5.71085e-06 | -7.53112e-05 | 6.46047e-05 | 0.957414 | not_confirmed |
| K_NOW_swing_h1_NOW_H7_hist | 0.657534 | 0.657585 | 5.07483e-05 | -3.26877e-05 | 0.000127208 | 0.361103 | not_confirmed |
| K_NOW_zone_h1_NOW_H7_hist | 0.676814 | 0.676811 | -2.38556e-06 | -3.95657e-05 | 3.05922e-05 | 0.957414 | not_confirmed |
| K_PA_FF_share_h1_S0_H7_hist | 0.613032 | 0.612776 | -0.000255375 | -0.000439041 | -4.68106e-05 | 0.0930257 | not_confirmed |
| K_PA_FF_velocity_h1_S0_H7_hist | 3.95199 | 3.94087 | -0.0111158 | -0.0195691 | -0.00353855 | 0.0930257 | not_confirmed |
| K_PA_chase_h1_S0_H7_linear | 0.616498 | 0.616199 | -0.00029924 | -0.000477641 | -9.80217e-05 | 0.059683 | not_confirmed |
| K_PA_first_swing_h1_S0_H7_hist | 0.622799 | 0.622588 | -0.000211172 | -0.000678227 | 0.000256917 | 0.786232 | not_confirmed |
| K_PA_swing_h1_S0_H7_linear | 0.691515 | 0.691491 | -2.41855e-05 | -0.000165294 | 0.000107923 | 0.958711 | not_confirmed |
| K_PA_whiff_h1_S0_H7_linear | 0.533421 | 0.533118 | -0.000302575 | -0.00048204 | -0.000126523 | 0.0373829 | lower_loss |
| K_PA_zone_h1_S0_H7_linear | 0.691294 | 0.691295 | 1.175e-06 | -3.50798e-05 | 3.93089e-05 | 0.966576 | not_confirmed |
| K_PA_zone_swing_h1_S0_H7_linear | 0.636572 | 0.636761 | 0.000188676 | -5.07067e-05 | 0.000390924 | 0.292919 | not_confirmed |

全hのLL/Brier/AUC/ECE、MAE/RMSE、較正図は各出力に保存。比率は機会加重Bernoulli損失、PA内平均の連続値は対応機会数で重み付け、物理球単位NOWと混同しない。RMSE目標の行単位損失差は二乗誤差差であり、行単位RMSEや単位km/hと混同しない。

## 報告9：K5 結果・行動・意思決定との対応

K_outcome_groups.csvはpS十分位×M符号、絶対M順位ごとのpS/pH/Yと損失。K_relationship.csvはpS十分位内のY−pS対M傾きで、独立した流れの証拠や因果係数ではない。K_event.csvにJの既存13イベントでM/実測残差/損失差の単純平均とS0調整を保存。イベントのM差は等起点平均で、主予測の機会加重と別の推定対象。イベントがHに入っていればMが動くのは機械的にも起こる。

投手行動はFF球速と全球平均を別にし、NOWでは投手/打者ID・カウント・左右・投球数・球場等を考慮。実際の球種や外球/スイングに条件付くターゲットには選択の影響があり、同一投手内因果効果や心理状態を特定しない。選手クラスタ損失CIも感度分析として保存した。交代等の確率Mは分母未復元で保留。F/Jの36仮説は元結果と並べ、異なるYや重みの比較を厳密な再現と呼ばない（K_36_hypotheses_correspondence.csv）。

## 報告10：指標別の採否（工程判定と別）

| series_id | prediction_improvement | model_stability | training_stability | verdict | reason |
|---|---|---|---|---|---|
| I_Y1 | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| I_Y2 | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| I_Y3 | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| I_Y4 | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| I_Y5 | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| J_reach_h1_S0_H4_linear | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| J_runs_h1_S0_H4_hist | False | False | False | C | clear loss increase under current specification |
| J_score_h1_S0_H4_hist | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| J_strikeout_h1_S0_H4_linear | False | False | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_NOW_FF_velocity_h1_NOW_H7_linear | True | False | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_NOW_chase_h1_NOW_H7_hist | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_NOW_swing_h1_NOW_H7_hist | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_NOW_zone_h1_NOW_H7_hist | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_FF_share_h1_S0_H7_hist | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_FF_velocity_h1_S0_H7_hist | False | True | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_chase_h1_S0_H7_linear | False | False | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_first_swing_h1_S0_H7_hist | False | True | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_swing_h1_S0_H7_linear | False | True | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_whiff_h1_S0_H7_linear | True | False | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_zone_h1_S0_H7_linear | False | False | False | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| K_PA_zone_swing_h1_S0_H7_linear | False | True | True | B | additional predictive value and/or model-training stability not established; not proof of no relationship |
| decision_M_not_formed | — | — | — | C | feasible decision opportunities/available alternatives not established; M withheld, not a measured zero effect |

全hはK_indicator_decisions.csv。Aの運用基準（両系列の改善、較正、符号一致.8/順位.5等）は事前固定の保守的スクリーンで一般理論境界でも流れ閾値でもない。Bは証拠不足や安定性未確立、Cは明確な性能悪化または仕様/分母不足を区別して理由へ保存。正式な流れ強度や総合指標に昇格させていない。

## 報告11：統計的信頼性と制約

6領域を同格に扱い、目的変数・分母・単位・時点に応じ別設計とした。主/長期補助/S2S3/他系列/NOW/累積/イベント/指標相関の比較ファミリーは事前仕様を参照。多重比較はBH、固定モデル性能は試合300bootstrap、相関も試合十分統計量による再標本化。別seedの区間端点感度を保存した。単一ゲーム/選手内依存、モデル学習・選択、継続登板・未来機会観測・既存core条件による選択、未観測能力/疲労/監督意図、外球/FF等への条件付けが残る。検証364試合は反復利用され独立確認試験ではない。相関や非0Mだけで流れを証明しない。

## 報告12：テスト・監査

テスト141成功、失敗0、未実施0（新規30）。独立監査1879項目通過。入力ID・ハッシュ・同一対象/分母・Mの厳密差・単位・時間順・モデル予測再現・feature whitelist・旧成果/ブランチ保護を検証。保存予測はround_trip読込と17桁出力。補助CSVの元丸めと再予測差も記録。情報漏洩防止と再現性の範囲はK_final_checks.csv、K_saved_model_replay.csv、K_tests.log、実行記録を参照。

## 報告13：成果物・変更ファイル

出力：`/Users/tenyu/Library/Mobile Documents/com~apple~CloudDocs/dataのコピー/research_pa_2026_build/phase_k_m_indicator_validation_20261216`。src/phase_k、scripts/run_phase_k.py、tests/test_phase_k.py、K用4資料、README追記。モデル・対応M・基本統計・時系列・変化候補・指標相関・安定性・行動/介入可用性・採否・監査・図を新規保存。大量データはiCloud、Gitにaddしていない。K_artifact_inventory.csv、K_uncommitted_changes.txt、code_snapshot/、code_fingerprints.jsonで識別できる。

## 報告14：Lへの引継ぎ

A/B/Cを各Mごとに維持し、特定領域を無条件に優先しない。Cのうち明確な悪化と分母未成立を区別して再設計する。Aでも暫定候補であり最終360試合の再現確認前。採否・目的変数/軸/モデル/学習・評価条件を固定してからLで評価すべきであり、本作業ではLを実行していない。正式開始終了・統合重み・単一Mは保留。K_handoff_L_contract.jsonに主116比較・補助系列・固定モデルSHAと評価手順を保存し、将来のLでも検証データの追加学習やテスト結果による再選択をしない設計とした。L用のY読込や評価実装は作っていない。WE等との重複や自己相関、イベント後のMの動きと未知データの予測価値を分ける。意思決定の合法的な判断機会・利用可能選手、選手能力と投球文脈、観測打切り・学習不確実性が未解決である。
