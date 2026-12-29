# 引継ぎ・再実行

開発ブランチdevelopment_26。開始時HEAD/mainはa29da46b6345e197440c3de0f860d0bd2175de89で追跡・未追跡変更なし。作業中の新規コードはscripts/pre2227_*、config/pre2227.jsonとtests/test_pre2227.py。出力はoutput/phase_k_n0_pre_22_27_run01から既存の外部研究用保存先を参照する。成果物・参照物のハッシュと終了時状態はartifact_manifest.csv、reference_hashes.csv、git_end.txt。マニフェスト自身は集計外。

Python 3.9.6、numpy 2.0.2、pandas 2.3.3、scipy 1.13.1。再実行はリポジトリルートから空き先で行う。

~~~sh
dest=$(mktemp -d)
python3 -B scripts/pre2227_audit.py "$dest/audit_verified"
python3 -B scripts/pre1721_sim.py "$dest/prior_replay"
python3 -B scripts/pre2227_sim.py "$dest/sim_v2"
python3 -B scripts/pre2227_paired.py "$dest/paired_replications.csv"
python3 -B scripts/pre2227_summary.py "$dest"
python3 -B scripts/pre2227_review.py "$dest"
python3 -B tests/test_pre2227.py -v
~~~

テストは正式保存版を照合する。前回コードと新規合成コードは試合ファイル不要。旧版seed 251721、新規予備22017／評価22027、原因診断22087、アウト例22270。出力中auditは支持ゼロ時の未定義ESS検査で止まった初版で、正式監査はaudit_verified。syntheticはpilot中断版で正式評価はsim_v2。simulation_logとamendmentは失敗・訂正履歴。一般のコード・資料を読むのみで混在ファイルを開かない。過去テスト群は未実行。

監査制約は、元セル別重み、全期間の実アクセス履歴、年度間の実収率・区間被覆、完全な投打双方の実戦時系列。投打例は簡略化した生成過程であり、打者個人効果を含む交差クラスタ推論まで保証しない。研究者判断票を確認して終了。
