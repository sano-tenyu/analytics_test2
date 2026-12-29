"""Build hypothesis decisions, illustrative PA ledger and published-rule inventory."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from pre2227_audit import save

def run(root):
    reg=pd.read_csv(root/'audit_verified/registry39.csv',keep_default_na=False)
    for candidate in ['B01','C01','D02']:
        reg.loc[reg.id==candidate,'size_status']='仮定のみのシナリオ'
        reg.loc[reg.id==candidate,'restart']+='。illustrative_power の実効機会数曲線を職能・年度別実収率で再計算'
    reg['unit_of_difference']=reg.id.map({'B01':'U幅.10あたりpp','C01':'役割別率差の差pp','D02':'3球種分類の確率移動pp','D09':'複数hの差pp'}).fillna(reg.size_plan)
    save(root,'review39',reg)
    rules=[
      (2022,'両リーグDH・延長二塁走者','通常回と延長のRISP起点、先発打者兼任','Extra Innings Rule / Amended DH','https://www.mlb.com/press-release/press-release-mlb-mlbpa-announce-rule-changes-for-2022-season'),
      (2023,'時計15/20秒・牽制制限・シフト制限・塁拡大','自動ストライクと初物理球、盗塁・内野安打・塁遷移','Pitch Timer / Shift / Bigger Bases','https://www.mlb.com/press-release/press-release-mlb-announces-rule-changes-for-2023-season'),
      (2024,'走者あり18秒・新回に準備した投手の対戦義務（例外あり）','A06続投選択と休息、投球分母','Pace of Game / Pitcher Who Warms Up','https://www.mlb.com/news/mlb-rule-changes-for-2024'),
      (2025,'シフト違反時の罰則・走塁の規則変更','塁状況、アウト・起点順序をPBPで照合','2025 changes / baserunning','https://www.mlb.com/news/mlb-shift-baserunning-rules-changes-2025'),
      (2026,'通常季ABSチャレンジ','元判定・確定カウント・無投球を区分','How It Works / Strike Zone','https://www.mlb.com/press-release/press-release-mlb-announces-abs-challenge-system-coming-to-the-major-leagues-beginning-in-the-2026-season'),
      ('2022–26','2025まで座標は前端、26から中央。上下端も算定法変更','位置・Chase/Zoneは年度内、球種は提供ラベルpitch_type、年度間分類器の入力・同一性未確認','plate_x, plate_z, sz_top, sz_bot, pitch_type','https://baseballsavant.mlb.com/csv-docs')]
    sources=pd.DataFrame(rules,columns=['year','rule','impact','section','url'])
    sources['checked_JST']='2026-12-25（セッション基準日）'; sources['kind']='公開文書';sources['quality']='契約後に列、欠測、物理球、初球、得点経路、登板境界を年度別監査'
    save(root,'compatibility',sources)
    save(root,'permissions',[dict(provider='MLB / Savant',view='公開規則・辞書を閲覧',acquire='個人利用の限定条項。自動収集に制限、対象提供契約未確認',research='研究への一括保存・解析権限要確認',redistribute='明示的許諾等を確認',url='https://www.mlb.com/official-information/terms-of-use',section='Use of the MLB Digital Properties',kind='公開条件'),dict(provider='Retrosheet',view='公開notice',acquire='配布データ利用可',research='利用可、原典表示',redistribute='所定クレジットを明示',url='https://www.retrosheet.org/notice.txt',section='notice',kind='公開条件')])
    years=[]
    for year in range(2022,2027):
        for id in reg.id:
            used=year==2026
            years.append(dict(id=id,year=year,acquisition='学習区画既取得' if used else '不明',viewed='開発既使用' if used else '不明',selected='設計選択に使用' if used else '不明',trained='過去工程あり。仮説別は未確認' if used else '不明',evaluated='既使用364。仮説別は未確認' if used else '不明',independent='開発用途' if used else '未確認・確認確保数に含めず',source='Pre9 / data_split_independence_audit / historical_result_version_inventory / yearly_data_availability',kind='台帳照合'))
    save(root,'independence',years)
    rng=np.random.default_rng(22270)
    pa=[]
    for game in range(60):
        for half in range(18):
            outs=0;order=0;history=[]
            while outs<3:
                order+=1
                start=outs
                runner_out=int(rng.random()<.03)
                outs+=runner_out
                if outs==3:break
                out=int(rng.random()<.65)
                outs+=out
                pitcher=half%2+2*(game%9)+18*(half>=12)
                hitter=(game%12)*9+(order+half*3)%9
                history.append((start,out,runner_out))
                if len(history)>=2 and outs<3:
                    a,b=history[-2:]
                    pa.append(dict(game=game,half=half,origin=order,pitcher=pitcher,role='先発' if half<12 else '救援',hitter=hitter,next_hitter=(game%12)*9+(order+1+half*3)%9,history=str(a[1])+str(b[1]),start=a[0],end=outs,runner_out=a[2]+b[2],kind='合成・構造診断'))
    save(root,'synthetic_outs',pa)
    save(root,'outs_combinations',pd.DataFrame(pa).groupby(['history','start','end','runner_out']).size().reset_index(name='n'))
if __name__=='__main__':run(Path(sys.argv[1]))
