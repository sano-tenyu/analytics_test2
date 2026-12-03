"""Read E2 tables with held-out outcomes removed before analysis."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

K=['game_pk','at_bat_number']

class Dataset:
    def __init__(self,data_root,output):
        self.root=Path(data_root);self.base=self.root/'research_pa_2026_build'
        self.e2=self.base/'supplement_build_20261127'
        self.rebuilt=self.e2/'rebuilt_data/research_pa_2026_build'
        self.output=Path(output);self.output.mkdir(parents=True,exist_ok=True)
        self.split=pd.read_csv(self.base/'metric_build_20261127/game_split_2026.csv')
        self.train=set(self.split.loc[self.split.dataset_split.eq('train'),'game_pk'])
        self.validation=set(self.split.loc[self.split.dataset_split.eq('validation'),'game_pk'])
        self.manifest=[];self.loaded_outcome_games=set()

    def read(self,path,outcomes=False,columns=None,partition='train',dtype=None):
        if partition not in ['train','validation']:raise ValueError('Phase F cannot load test outcomes or analysis rows')
        if outcomes and partition!='train':raise ValueError('Phase F outcome analysis is restricted to training games')
        path=Path(path);games=self.train if partition=='train' else self.validation
        frames=[];rows=0;keys=[]
        header=pd.read_csv(path,nrows=0).columns
        options=dict(low_memory=False,chunksize=5000,dtype=dtype)
        if columns is not None:options['usecols']=[c for c in columns if c in header]
        if 'game_pk' not in header:raise ValueError('Every analysis source needs game_pk')
        for chunk in pd.read_csv(path,**options):
            rows+=len(chunk)
            if 'at_bat_number' in chunk:keys.append(chunk[K].copy())
            kept=chunk[chunk.game_pk.isin(games)].copy()
            if len(kept):frames.append(kept)
        frame=pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=header)
        if outcomes:self.loaded_outcome_games.update(frame.game_pk.unique())
        self.manifest.append(dict(source=str(path.relative_to(self.root)),rows_all_quality_only=rows,rows_analysis=len(frame),partition=partition,analysis_games=frame.game_pk.nunique(),keys='game_pk+at_bat_number' if 'at_bat_number' in header else 'source-specific',outcomes=outcomes,column_count=len(frame.columns),dtype_signature=';'.join(c+'='+str(t) for c,t in frame.dtypes.items())))
        if keys:
            keyframe=pd.concat(keys,ignore_index=True)
            # Event tables legitimately repeat a PA. PA uniqueness is checked at its own entry point.
            assert keyframe.game_pk.isin(set(self.split.game_pk)).all()
        return frame

    def assemble_pa(self,partition='train'):
        history_columns=[]
        p=self.read(self.rebuilt/'state_build_20261127/current_state_S_2026.csv',partition=partition,dtype={'runner_state':str})
        parts=[
            (self.base/'sequence_build_20261127/research_pa_2026_sequence.csv',False,K+['events','description_terminal','des_terminal','pitcher_end','batter_end','is_completed','pa_number_gap_before','score_discontinuity_before','pitches_in_pa','bat_score_after','home_score_after','away_score_after']),
            (self.rebuilt/'history_build_20261127/past_history_H_2026.csv',False,None),
            (self.e2/'history_metrics_rebuilt_2026.csv',False,None),
            (self.rebuilt/'future_outcome_build_20261127/future_outcome_Y_2026.csv',True,None),
            (self.rebuilt/'future_outcome_build_20261127/pitch_behavior_outcome_2026.csv',True,K+['Y_actual_pitches','Y_swings','Y_whiffs','Y_out_zone','Y_chases','Y_in_zone','Y_first_pitch_swing','Y_swing_pct','Y_chase_pct','Y_zone_pct','Y_avg_velocity','Y_plate_x_variability','Y_plate_z_variability','Y_ball_pct']),
            (self.e2/'analysis_eligibility_2026.csv',False,None),
            (self.e2/'re24_pa_rebuilt_2026.csv',True,K+['re_before','re_after','re24','fold_id']),
            (self.e2/'we_wpa_supplemented_2026.csv',True,K+['wpa_batting','home_we_after','we_after_confirmed_flag']),
            (self.base/'metric_build_20261127/li_pa_2026.csv',False,K+['li_before','li_low_sample_flag','li_extrapolation_flag'])]
        for path,outcomes,columns in parts:
            frame=self.read(path,outcomes,columns,partition=partition)
            if path.name=='past_history_H_2026.csv':history_columns.extend(c for c in frame if c not in K)
            if path.name=='history_metrics_rebuilt_2026.csv':history_columns.extend(c for c in frame if c not in K)
            if frame.duplicated(K).any():raise ValueError(f'Duplicate PA in {path}')
            new=[c for c in frame if c not in p or c in K]
            p=p.merge(frame[new],on=K,how='left',validate='one_to_one')
        p=p.sort_values(K).reset_index(drop=True)
        assert p[K].duplicated().sum()==0
        p['core']=p.core_analysis_eligible.eq(True)
        p['same_half_previous']=p.last_pa_half_inning_index.eq(p.half_inning_index)
        p['home']=p.is_home_batting
        p['base']=p.runner_state.astype(str).str.zfill(3)
        p['outs']=p.outs_before;p['margin']=p.score_diff
        p['side']=p.inning_topbot
        p['we_bin']=np.floor(p.batting_we_before*10).clip(0,9)
        p['li_bin']=pd.cut(p.li_before,[-np.inf,.85,2,np.inf],labels=False)
        p['pitch_count_bin']=(p.pitcher_pitch_count_before//30).clip(upper=4)
        # Individual batter history uses earlier observed PA within this game only.
        completed=p[p.is_completed.eq(1)].copy()
        completed['Y_current_pa_out']=completed.Y_current_pa_out.where(completed.multi_batter_pa.eq(0))
        completed['batter_prev_out_1']=completed.groupby(['game_pk','batter_start']).Y_current_pa_out.shift(1)
        completed['batter_prev_out_2']=completed.groupby(['game_pk','batter_start']).Y_current_pa_out.shift(2)
        for c in ['batter_prev_out_1','batter_prev_out_2']:p[c]=p.set_index(K).index.map(completed.set_index(K)[c])
        prior_pitcher=p.groupby(['game_pk','pitcher_start']).events.shift(1)
        p['same_pitcher_previous_error']=prior_pitcher.eq('field_error')
        p['same_pitcher_previous_available']=prior_pitcher.notna()
        # Strictly lagged recorded first-observation margins for the sustained-one-run comparator.
        for j in [1,2,3]:p['previous_margin_'+str(j)]=p.groupby(['game_pk','batting_team']).margin.shift(j)
        p['stable_one_run_last3']=p[['previous_margin_1','previous_margin_2','previous_margin_3']].eq(-1).all(axis=1)
        p.attrs['history_columns']=list(dict.fromkeys(history_columns))
        return p

    def raw_first_pitches(self):
        columns=K+['pitch_number','description','des','type','events','release_speed']
        first=[]
        for chunk in pd.read_csv(self.root/'statcast_2026_regular_season_raw.csv',usecols=columns,chunksize=10000):
            chunk=chunk[chunk.game_pk.isin(self.train)]
            chunk=chunk[~chunk.description.isin(['automatic_ball','automatic_strike'])]
            first.append(chunk.sort_values(K+['pitch_number']).drop_duplicates(K))
        frame=pd.concat(first).sort_values(K+['pitch_number']).drop_duplicates(K)
        frame['first_pitch_bunt']=frame.description.str.contains('bunt',case=False,na=False)|(frame.events.notna()&frame.des.str.contains('bunt',case=False,na=False))
        return frame[K+['first_pitch_bunt','pitch_number']]
