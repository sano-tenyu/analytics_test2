"""Prespecified comparisons for all 36 hypotheses."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from dataset import K

AUX={1:['Y_half_inning_runs'],2:['Y_half_inning_runs','Y_half_inning_leadoff_reached'],3:['Y_half_inning_runs'],4:['Y_half_inning_runs'],5:['Y_half_inning_runs'],6:['Y_additional_game_runs','Y_next_offensive_inning_runs'],7:['Y_half_inning_runs'],8:['Y_half_inning_runs'],9:['Y_first_new_pa_reached'],10:['Y_h1_reached','Y_current_half_inning_remaining_runs'],11:['Y_current_half_inning_remaining_runs'],12:['hits_through_6th','walks_through_6th','pitches_through_6th','offensive_three_up_three_down_count'],13:['Y_win','Y_next_offensive_inning_runs'],14:['Y_additional_game_runs'],15:['Y_win','Y_remaining_game_runs'],16:['Y_win'],17:['Y_win'],18:['Y_win'],19:['Y_next_3pa_score_flag','Y_win'],20:['Y_h1_hit'],21:['Y_h1_out','Y_h1_reached'],22:['Y_next_3pa_runs_interval'],23:['Y_h1_hit','Y_h1_xbh'],24:['Y_h1_reached','Y_h1_walk'],25:['Y_h1_hit','Y_current_half_inning_remaining_runs'],26:['Y_swing_pct'],27:['Y_swing_pct'],28:['Y_swing_pct'],29:['Y_ball_pct','Y_h1_walk','Y_plate_x_variability','Y_plate_z_variability'],30:['Y_current_half_inning_remaining_runs'],31:['Y_remaining_half_runs'],32:['Y_remaining_half_runs'],33:['Y_current_half_inning_remaining_runs'],34:['Y_next_3pa_score_flag'],35:['Y_current_half_inning_remaining_runs'],36:['Y_first_new_pa_reached']}

MIN_STATE=['inning','side','margin','outs','base']
EXTRA_STATE=MIN_STATE+['we_bin','li_bin','stand','p_throws','pitch_count_bin']

@dataclass
class Case:
    number:int
    data:pd.DataFrame
    unit:str
    history:str
    outcome:str
    group_A:str
    group_B:str
    outcome_unit:str='probability'
    note:str='観測可能なSの調整。チーム・選手能力や戦術選択の交絡が残る。'
    paired:bool=False
    pair_key:str=''


def make_case(number,frame,history,outcome,A,B,unit='PA',mask=None,outcome_unit='probability',note='',paired=False,pair_key=''):
    keep=[c for c in [*K,*EXTRA_STATE,'home','pitcher_start','batter_start','pitcher_pitch_count_before','n_thruorder_pitcher_before','origin_id','total_score',pair_key,outcome,'comparison_level',history,*AUX.get(number,[])] if c in frame]
    data=frame[list(dict.fromkeys(keep))].copy()
    if mask is not None:data=data[mask.reindex(data.index).fillna(False)].copy()
    for column in ['inning','margin','outs']:
        if column in data:data[column]=pd.to_numeric(data[column],errors='coerce').round().astype('Int64')
    data['exposure']=np.select([A.reindex(data.index).fillna(False),B.reindex(data.index).fillna(False)],[1.,0.],default=np.nan)
    if history in data:data['history_value']=pd.to_numeric(data[history],errors='coerce')
    data['outcome']=pd.to_numeric(data[outcome],errors='coerce')
    data['origin_id']=data['origin_id'] if 'origin_id' in data else data.game_pk.astype(str)+'/'+data.at_bat_number.astype(str)
    return Case(number,data,unit,history,outcome,str(getattr(A,'name','A')) or 'A',str(getattr(B,'name','B')) or 'B',outcome_unit,note or '観測可能なSの調整。選手能力・チーム差等の交絡は残る。',paired,pair_key)


def build_cases(ds,p):
    cases={};thresholds={}
    def add(n,f,h,y,A,B,**kw):
        cases[n]=make_case(n,f,h,y,A,B,**kw)
    common=p.core&p.is_completed.eq(1)&p.multi_batter_pa.eq(0)
    same=p.same_half_previous
    halfstart=ds.read(ds.rebuilt/'history_build_20261127/half_inning_start_history_2026.csv')
    halfout=ds.read(ds.rebuilt/'future_outcome_build_20261127/half_inning_outcome_2026.csv',True)
    half=halfstart.merge(halfout,on=['game_pk','half_inning_index'],suffixes=('','_result'),validate='one_to_one')
    statecols=K+['inning','side','margin','outs','base','home','we_bin','li_bin','stand','p_throws','pitch_count_bin','core','batting_we_before','position_player_pitching_any_in_pa']
    half=half.merge(p[statecols],on=K,validate='one_to_one',suffixes=('','_state'))
    half['origin_id']=half.game_pk.astype(str)+'/'+half.half_inning_index.astype(str)
    hm=half.core
    x=half.prev_offensive_inning_3up3down
    add(1,half,'prev_offensive_inning_3up3down','Y_half_inning_score_flag',x.eq(1),x.eq(0),unit='half',mask=hm)
    x=half.prev_defensive_inning_3up3down
    add(2,half,'prev_defensive_inning_3up3down','Y_half_inning_score_flag',x.eq(1),x.eq(0),unit='half',mask=hm&half.prev_defensive_inning_runs_allowed.eq(0))
    x=half.prev_defensive_inning_strikeouts
    add(3,half,'prev_defensive_inning_strikeouts','Y_half_inning_score_flag',x.ge(2),x.eq(0),unit='half',mask=hm,note='主要比較は2奪三振以上対0。0/1/2/3以上と連続値も補助集計。')
    x=half.prev_defensive_inning_pitches
    lo,hi=x[hm].quantile([.33,.67]);thresholds['4']=[float(lo),float(hi)]
    add(4,half,'prev_defensive_inning_pitches','Y_half_inning_score_flag',x.le(lo),x.ge(hi),unit='half',mask=hm,note='学習Hのみの33/67分位点を固定。中間群は主要比較の対象外。')
    for n,column in [(5,'runs_scored'),(7,'Y_half_inning_risp_lob')]:
        previous=halfout[['game_pk','half_inning_index',column]].copy();previous.half_inning_index+=1
        f=half.merge(previous,on=['game_pk','half_inning_index'],suffixes=('','_previous'),validate='one_to_one')
        x=f[column+'_previous']
        # Current batting half is the exposed club's following defensive half.
        f['margin']=-f.margin;f['home']=1-f.home
        add(n,f,'immediately_previous_offensive_'+column,'Y_half_inning_score_flag',x.gt(0),x.eq(0),unit='half',mask=f.core,note='直前の攻撃後の守備半回。Yは相手の得点、対象チーム視点では失点。')
    x=half.prev_defensive_inning_risp
    add(8,half,'prev_defensive_inning_risp','Y_half_inning_score_flag',x.eq(True),x.eq(False),unit='half',mask=hm&half.prev_defensive_inning_runs_allowed.eq(0))
    add(10,p,'actual_pitches_in_half_inning_before','Y_current_half_inning_score_flag',pd.Series(False,index=p.index),pd.Series(False,index=p.index),mask=common)
    # First observed RISP formation in each half, before the first PA at that state.
    chance=p[p.risp_flag.eq(1)].drop_duplicates(['game_pk','half_inning_index'])
    chance=chance[common.reindex(chance.index)]
    lo,hi=chance.actual_pitches_in_half_inning_before.quantile([.33,.67]);thresholds['10']=[float(lo),float(hi)]
    x=chance.actual_pitches_in_half_inning_before
    add(10,chance,'actual_pitches_in_half_inning_before','Y_current_half_inning_score_flag',x.le(lo),x.ge(hi),unit='first_RISP_PA',note='半回で初めて観測された得点圏PA開始。形成球数はその起点以前の実投球数。')
    add(11,p,'last_pa_event','Y_h1_reached',p.last_pa_event.isin(['single','double','triple','home_run']),p.last_pa_event.eq('field_error'),mask=common&same)
    add(15,p,'max_deficit_before and sustained previous margins','Y_took_lead_after_reference',p.max_deficit_before.eq(3)&p.comeback_amount.ge(2),p.max_deficit_before.eq(1)&p.stable_one_run_last3,mask=common&p.margin.eq(-1),note='3点ビハインドから1点差へ回復した群対、過去3観測の同チームPA開始も1点差の群。直近窓条件を固定した。')
    first=half.merge(p[K+['response_half','first_response_runs']],on=K,validate='one_to_one')
    mask=first.core&first.half_inning_index.eq(first.response_half+2)
    add(18,first,'first_response_runs','Y_half_inning_score_flag',first.first_response_runs.gt(0),first.first_response_runs.eq(0),unit='next_offensive_half_after_response',mask=mask,note='先制された直後の反撃半回を終えた後、次回攻撃を起点にする。反撃自体の得点はYに含めない。')
    add(19,p,'we_change_last_3pa','Y_h1_reached',p.we_change_last_3pa.gt(0),p.we_change_last_3pa.lt(0),mask=common,note='同じ攻撃チームの3先行PA開始から現在開始までのWE差。間の守備プレーも含む。0は比較外。')
    add(20,p,'team_consecutive_reached','Y_h1_reached',p.team_consecutive_reached.ge(2),p.team_consecutive_reached.eq(0),mask=common)
    add(21,p,'pitcher_consecutive_strikeouts','Y_h1_strikeout',p.pitcher_consecutive_strikeouts.ge(2),p.pitcher_consecutive_strikeouts.eq(0),mask=common&p.multi_pitcher_pa.eq(0),note='同じ投手の先行奪三振を使用。異なる投手の三振を連結しない。')
    add(22,p,'pitcher_consecutive_walks / hits','Y_current_half_inning_remaining_runs',p.pitcher_consecutive_walks.ge(2)&p.pitcher_consecutive_hits.eq(0),p.pitcher_consecutive_hits.ge(2)&p.pitcher_consecutive_walks.eq(0),mask=common,outcome_unit='runs')
    add(23,p,'last_pa_event==home_run','Y_h1_reached',p.last_pa_event.eq('home_run'),p.last_pa_event.notna()&p.last_pa_event.ne('home_run'),mask=common&same)
    add(24,p,'same_pitcher_previous_error','Y_h1_hit',p.same_pitcher_previous_error,~p.same_pitcher_previous_error,mask=common&p.same_pitcher_previous_available,note='同一投手が担当した直前の観測打席が失策出塁か。現在の被安打を比較。投手内一致は追加感度比較で行う。')
    add(25,p,'caught_stealing_recently','Y_h1_reached',p.caught_stealing_recently.eq(1),p.caught_stealing_recently.eq(0),mask=common,note='直前の盗塁死に関する既存の先行履歴フラグ。攻撃継続・終了後を補助表で区別する。')
    add(26,p,'last_pa_event==home_run','Y_first_pitch_swing',p.last_pa_event.eq('home_run'),p.last_pa_event.notna()&p.last_pa_event.ne('home_run'),mask=common&same)
    observed=p.batter_prev_out_1.notna()&p.batter_prev_out_2.notna()
    add(27,p,'same_batter_previous_two_outs','Y_chase_pct',p.batter_prev_out_1.eq(1)&p.batter_prev_out_2.eq(1),p.batter_prev_out_1.eq(0),mask=common&observed,note='同一試合・同一打者の2先行完了PAを必要とする。同一チームの連続凡退と区別。Yはボール球を1球以上観測したPAのChase割合。')
    add(28,p,'interval_runs_last_3pa + WE trend','Y_first_pitch_swing',p.interval_runs_last_3pa.gt(0)&p.we_change_last_3pa.gt(0),p.interval_runs_last_3pa.eq(0)&p.we_change_last_3pa.le(0),mask=common&p.margin.lt(0))
    add(29,p,'same_pitcher_previous_error','Y_zone_pct',p.same_pitcher_previous_error,~p.same_pitcher_previous_error,mask=common&p.same_pitcher_previous_available,note='同一投手の直前失策出塁後対それ以外。投球数による経過は補助表で確認し、現在カウントや球種構成の交絡が残る。')
    add(30,p,'pitcher_change_flag after consecutive hits','Y_next_3pa_runs_interval',p.pitcher_change_flag.eq(1),p.pitcher_change_flag.eq(0),mask=common&p.team_consecutive_hits.ge(2)&same,outcome_unit='runs',note='PA開始時に相手投手が交代済みか続投か。連続被安打後の選択が観測されるPAだけ比較。')
    add(33,p,'pinch_hitter_official_pre_first','Y_h1_reached',p.pinch_hitter_official_pre_first.eq(1),p.pinch_hitter_official_pre_first.eq(0),mask=common&p.team_consecutive_outs.ge(2))
    fp=ds.raw_first_pitches();f=p.merge(fp,on=K,validate='one_to_one',how='left')
    add(34,f,'observed_first_physical_pitch_bunt','Y_current_half_inning_remaining_runs',f.first_pitch_bunt.eq(True),f.first_pitch_bunt.eq(False),mask=f.core&f.is_completed.eq(1)&f.outs.eq(0)&f.base.ne('000')&f.pitch_number.eq(1),outcome_unit='runs',note='初球でバント企図を記述から確認した群と初球通常プレーの群。成功例に限定しない。意図を外部から観測できないバントは含められず、戦術選択の因果効果とは区別する。')
    add(35,p,'pitcher_change_flag with RISP','Y_next_3pa_runs_interval',p.pitcher_change_flag.eq(1),p.pitcher_change_flag.eq(0),mask=common&p.risp_flag.eq(1),outcome_unit='runs')
    # Canonical official event endpoints and their strict E2 eligibility.
    events=ds.read(ds.rebuilt/'future_outcome_build_20261127/event_future_outcome_2026.csv',True,dtype={'event_runner_state':str})
    ep=ds.read(ds.e2/'event_state_supplemented_2026.csv',dtype={'runner_state_after':str})
    ee=ds.read(ds.e2/'event_analysis_eligibility_2026.csv')
    end=ds.read(ds.e2/'pa_end_state_supplemented_2026.csv',columns=K+['pa_end_event_order'])
    terminal=end.set_index(K).pa_end_event_order
    scores=ds.read(ds.rebuilt/'history_build_20261127/score_path_history_2026.csv')
    sm=ep[ep.confirmed_flag.eq(True)&ep.runs_scored.gt(0)].drop_duplicates(K+['home_score_after','away_score_after'],keep=False)
    sm=scores.merge(sm[K+['home_score_after','away_score_after','event_id']],on=K+['home_score_after','away_score_after'],suffixes=('_old','_official'),how='left',validate='many_to_one').set_index('event_id_old').event_id_official
    def canonical(row):
        parts=row.event_id.split('/')
        if parts[0] in ['move','action']:return 'mlb/'+'/'.join(parts[1:4])
        if parts[0]=='score':return sm.get(row.event_id)
        order=terminal.get((row.game_pk,row.at_bat_number))
        return f'mlb/{row.game_pk}/{row.at_bat_number}/{int(order)}' if pd.notna(order) else None
    events['canonical_id']=[canonical(r) for r in events.itertuples()]
    endpoint=ep[['event_id','event_type','outs_after','runner_state_after','home_score_after','away_score_after','confirmed_flag']].rename(columns={'event_id':'canonical_id','event_type':'official_type'})
    events=events.merge(endpoint,on='canonical_id',how='left',validate='many_to_one')
    events=events.merge(ee[['event_id','event_batting_WE','event_score_diff','event_core_eligible']].rename(columns={'event_id':'canonical_id'}),on='canonical_id',how='left',validate='many_to_one')
    events=events.merge(p[K+['inning','side','home','stand','p_throws','pitch_count_bin','li_bin','team_consecutive_hits','last_scoring_method']],on=K,validate='many_to_one',how='left')
    events['outs']=events.outs_after;events['base']=events.runner_state_after.astype('string').str.zfill(3);events['margin']=events.event_score_diff
    events['we_bin']=np.floor(events.event_batting_WE*10);events['origin_id']=events.canonical_id
    events['core']=events.event_core_eligible.eq(True)&events.confirmed_flag.eq(True)
    move=events[events.anchor_kind.eq('move')].copy()
    methods=move.groupby('canonical_id').advance_method.nunique()
    move=move[move.canonical_id.map(methods).eq(1)].drop_duplicates('canonical_id')
    add(9,move,'advance_method','Y_remaining_half_runs',move.advance_method.eq('wild_pitch'),move.advance_method.eq('hit'),unit='official_event',mask=move.core,outcome_unit='runs',note='同一公式イベントの複数走者を1件にまとめた。確認済みの直後状態とWEを必要とする。暴投は観測時点・共通サポートの不足に注意。')
    add(36,move,'advance_method','Y_remaining_half_runs',move.advance_method.eq('productive_out'),move.advance_method.eq('sacrifice_bunt'),unit='official_event',mask=move.core,outcome_unit='runs',note='到達後の状態で比較する成功例の比較。バントを選ぶ作戦の効果を示すものではない。')
    scored=events[events.anchor_kind.eq('score')].copy().merge(scores[['event_id','first_game_run','scoring_method']],on='event_id',validate='one_to_one')
    scored=scored.drop_duplicates(['game_pk','half_inning_index','event_type'])
    scored['comparison_level']=np.select([scored.first_game_run.eq(True),scored.event_type.eq('go_ahead'),scored.event_type.eq('reverse')],['first','go_ahead','reverse'],'other')
    scored['ordinary_extra']=~scored.first_game_run.eq(True)&~scored.event_type.isin(['go_ahead','reverse','tie'])
    scored.loc[scored.ordinary_extra,'comparison_level']='ordinary_extra'
    add(6,scored,'first_game_run vs ordinary added score','Y_next_defensive_inning_runs',scored.first_game_run.eq(True),scored.ordinary_extra,unit='scoring_event',mask=scored.core,outcome_unit='runs',note='主要比較は初得点対通常追加点。勝ち越し・逆転は補助分類。同じ半回・種類の繰返しは最初の起点だけ。')
    add(14,scored,'first_game_run vs reverse','Y_win',scored.first_game_run.eq(True),scored.event_type.eq('reverse'),unit='scoring_event',mask=scored.core)
    tied=scored[scored.event_type.eq('tie')].copy()
    tied['pair_id']=tied.canonical_id
    other=tied.copy();other['Y_additional_game_runs']=other.game_pk.map({}) # filled from confirmed event score and final game scores below
    games=ds.read(ds.rebuilt/'future_outcome_build_20261127/game_outcome_2026.csv',True).set_index('game_pk')
    team_final=pd.DataFrame({'game_pk':games.index,'home':games.final_home_score.to_numpy(),'away':games.final_away_score.to_numpy()}).set_index('game_pk')
    other['Y_win']=1-other.Y_win
    other['Y_next_offensive_inning_runs']=other.Y_next_defensive_inning_runs
    other['Y_additional_game_runs']=np.where(other.home.eq(1),other.game_pk.map(team_final.away)-other.away_score_after,other.game_pk.map(team_final.home)-other.home_score_after)
    other['home']=1-other.home
    tied['pair_group']=1;other['pair_group']=0
    both=pd.concat([tied,other],ignore_index=True);both['origin_id']=both.pair_id+'/'+both.pair_group.astype(str)
    add(13,both,'tying vs tied-by opponent','Y_additional_game_runs',both.pair_group.eq(1),both.pair_group.eq(0),unit='paired_event_team',mask=both.core,outcome_unit='runs',paired=True,pair_key='pair_id',note='同じ同点イベントで対応のある2チーム。物理的試合状態を固定し、同一試合内の繰返しをクラスター化する。ホーム視点や次回攻撃順の差は残る。')
    consecutive=tied.team_consecutive_hits.ge(1)&tied.scoring_method.isin(['single','double','triple'])
    add(17,tied,'tying scoring method','Y_additional_game_runs',tied.scoring_method.eq('home_run'),consecutive,unit='scoring_event',mask=tied.core,outcome_unit='runs',note='連打は同点打が安打で、打席開始前にも1打席以上の連続安打があった場合。複合原因はこの比較から除外。')
    inter=ds.read(ds.rebuilt/'future_outcome_build_20261127/intervention_future_outcome_2026.csv',True,dtype={'event_runner_state':str})
    inter=inter[inter.event_type.eq('pitcher_change')].copy()
    inter['canonical_id']=['mlb/'+'/'.join(x.split('/')[1:4]) for x in inter.event_id]
    inter=inter.merge(events.drop_duplicates('canonical_id')[['canonical_id','inning','side','margin','outs','base','home','core','we_bin','li_bin','stand','p_throws','pitch_count_bin']],on='canonical_id',how='left',validate='many_to_one')
    inter['origin_id']=inter.canonical_id
    add(31,inter,'runs_before_change','Y_next_3pa_runs_interval',inter.runs_before_change.gt(0),inter.runs_before_change.eq(0),unit='pitcher_change',mask=inter.core.eq(True),outcome_unit='runs',note='交代直後のWEを未確定の起点は共通条件に入れない。失点前後の作戦選択の交絡が大きい。')
    add(32,inter,'change at half start','Y_next_3pa_runs_interval',inter.event_outs.gt(0)|inter.pitcher_change_mid_pa.eq(1),inter.event_outs.eq(0)&inter.pre_first.eq(1),unit='pitcher_change',mask=inter.core.eq(True),outcome_unit='runs',note='0アウト途中交代とイニング開始を完全には同一視できないため、公式のat_half_start補完情報で分類を再点検する。直後WE未確定は除外。')
    # Sixth-inning analysis is retrospective paired description, not an H-to-Y predictive effect.
    six=ds.read(ds.e2/'game_end_6th_we_supplemented_2026.csv',True)
    six['opponent_K']=six.groupby('game_pk').strikeouts_through_6th.transform('sum')-six.strikeouts_through_6th
    six['outcome_K']=six.opponent_K
    six['pair_id']=six.game_pk;six['origin_id']=six.game_pk.astype(str)+'/'+six.team
    six['inning']=7;six['side']=np.where(six.is_home_team.eq(1),'home','away');six['outs']=0;six['base']='000';six['margin']=six.score_diff_at_end_of_6th
    six['home']=six.is_home_team;six['we_bin']=np.floor(six.we_at_end_of_6th*10)
    eligible=six.we_at_end_of_6th_confirmed_flag.eq(True)&six.we_near_50_flag_exact.eq(True)
    add(12,six,'final winner vs loser: past strikeouts','outcome_K',six.Y_win_from_end_of_6th.eq(1),six.Y_win_from_end_of_6th.eq(0),unit='paired_game_team_at_end6',mask=eligible,outcome_unit='count',paired=True,pair_key='pair_id',note='勝者・敗者を事後的に分けた6回までの守備奪三振の記述比較。予測分析や流れMの検証には使用しない。')
    # Scoring paths compared after a completed attacking half; future excludes that half's runs.
    last=p.groupby(['game_pk','half_inning_index']).tail(1).copy()
    totals=halfout[['game_pk','half_inning_index','Y_half_inning_runs','half_inning_completed']]
    last=last.merge(totals,on=['game_pk','half_inning_index'],validate='one_to_one')
    last['total_score']=last.bat_score_before+last.Y_current_half_inning_remaining_runs
    last['largest_scoring_half']=last[['max_runs_in_single_half_inning_before','Y_half_inning_runs']].max(axis=1)
    last['scoring_halves']=last.scoring_half_innings_before+last.Y_half_inning_runs.gt(0).astype(int)
    last['future_runs_after_half']=last.Y_remaining_game_runs-last.Y_current_half_inning_remaining_runs
    last['margin']=np.where(last.home.eq(1),last.home_score_after-last.away_score_after,last.away_score_after-last.home_score_after)
    last['outs']=0;last['base']='000';last['origin_id']=last.game_pk.astype(str)+'/'+last.half_inning_index.astype(str)
    post_we=np.where(last.home.eq(1),last.home_we_after,1-last.home_we_after)
    eligible=last.inning.le(9)&last.margin.abs().lt(6)&pd.Series(post_we,index=last.index).between(.05,.95,inclusive='left')&last.we_after_confirmed_flag.eq(True)&last.half_inning_completed.eq(1)&last.position_player_pitching_any_in_pa.eq(0)
    add(16,last,'single-run halves vs multi-run half','future_runs_after_half',last.largest_scoring_half.eq(1)&last.scoring_halves.ge(2),last.largest_scoring_half.ge(2),unit='completed_attacking_half',mask=eligible&last.total_score.ge(2),outcome_unit='runs',note='攻撃半回終了直後。同じ現在点差に加え累積総得点を正確一致させる。現在半回の得点をその後のYに含めない。')
    assert set(cases)==set(range(1,37))
    return cases,thresholds,half,events
