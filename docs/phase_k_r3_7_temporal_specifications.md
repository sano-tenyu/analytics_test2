# 時間構造仕様

$$F_t=\rho^{\Delta n_t}F_{t-1}+C_t$$
$$K(d)=\exp(-\lambda d),\quad t_{1/2}=\log(2)/\lambda$$

| id | formula | parameters |
| --- | --- | --- |
| T01 | F_t=F_(t-1)+C_t | known contiguous segment; full-prefix sensitivity |
| T02 | sum last k completed PA | k=1,3,5,10,20, runner-only events retained |
| T03 | F_t=rho^delta F_(t-1)+C_t | rho 0,.25,.5,.7,.8,.9,.95,.98,1; sum/EMA/normalized |
| T04 | sum 2^(-seconds/half_life) C_i | 0.5/1/3/5/10/20/30/60 minutes, max20 PA |
| T05 | Fplus=rho+ Fplus+Cplus, Fminus=rho- Fminus+Cminus | five fixed pairs, separate/net; a+=a-=1 |
| T06 | F_W=rho_W F_W+w; F_R=rho_R F_R+r | same .8 or .5/.9; four component |
| T07 | O=rho O+I_OC; D=rho D+I_DC | all/own clocks; transfer diagonal .8, cross .1 |
| T08 | rho_t=f(previous completed state) | margin, LI, WE, RE, joint; state C separately |
| T09 | sum past event amplitude*rho^age | event union, C once, fixed sign comparison |
| T10 | observed states then transitions | 3 state/hysteresis/online confirmation; HMM design only |

C=N02等重み (WPA/sw+RE24/sr)/2。ホーム視点に一度統一、起点の打撃チーム視点へ反転。完了PAならΔn=1、未完了走者区間は0。未知Cで観測区間終了。起点は次区間開始前、前区間post値。T08は前完了状態、条件欠測フォールバック.8。T07行列の固有値 .9/.7。F09〜F11前工程候補や潜在モデルは後続。
出力先 output/phase_k_r3_7_temporal_momentum_design_20261224（外部dataのコピー）。全精度・個別比較はCSVを参照。
