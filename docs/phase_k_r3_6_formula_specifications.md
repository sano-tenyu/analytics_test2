# 数式仕様

$$w_t=\frac{WPA_t}{\sigma_W},\quad r_t=\frac{RE24_t}{\sigma_R}$$
$$C_t=\alpha_t w_t+(1-\alpha_t)r_t,\quad 0\leq\alpha_t\leq1$$
$$U_t=4WE_{t-1}(1-WE_{t-1}),\quad F_t^{(5)}=\sum_{j=0}^4 C_{t-j}$$

予測起点は次の区間の開始前。Fの履歴は完了済み5区間、固定チーム視点。WPA/RE24は結果完了後、WE/RE/LIの条件はイベント直前。F09は事前定義イベントからの経過、F10は状態遷移、F11は潜在状態の発展候補として保存。

| id | expression |
| --- | --- |
| F01 | w |
| F02 | r |
| F03-A | w |
| F03-B | .75*w+.25*r |
| F03-C | .5*w+.5*r |
| F03-D | .25*w+.75*r |
| F03-E | r |
| F03-F | alpha selected by train forward loss |
| F04-A | .5*(w+r) |
| F04-B | .5*sqrt(L)*w+.5*r |
| F04-C | .5*w+.5*sqrt(L)*r |
| F04-D | .5*sqrt(L)*(w+r) |
| F04-E | .5*sqrt(L)*w+.5*L*r |
| F05-A | sqrt(L)*(alpha_rule*w+(1-alpha_rule)*r) |
| F05-B | sqrt(L)*(U*w+(1-U)*r) |
| F05-B2 | sqrt(L)*((.2+.6*U)*w+(.8-.6*U)*r) |
| F05-C | sqrt(L)*(sigmoid(U-RE)*w+(1-sigmoid(U-RE))*r) |
| F05-est | sigmoid(theta0+thetaU*U+thetaRE*RE) train-only finite grid |
| F06 | sum rho**j * C_(t-j), rho=.5,.8,1 |
| F07 | separate w,r; optional LI or independent LI |
| F08 | sum positive C, sum negative magnitude C |
| F12 | composite history plus forward OOF reach residual history |

F05-AはWE<.1または>.9を最優先（α=.2）、7回以降WE .35〜.65（.8）、REが初期学習75%点以上（.3）、その他.5。LI上限は初期99%点。推定F05は1得点を尺度単位とするREとUの有限θ候補、WE/RE交互作用連続推定は未実施。N02以外、W01〜W06、床/上限は補助。
出力先 `output/phase_k_r3_6_composite_formula_design_20261224`（実体は移動後のdataのコピー）。全精度の数値・各比較の観測数はCSV参照。
