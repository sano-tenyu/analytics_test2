"""Build sealed game clocks and reproduce the K-N2 opportunity accounting."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from phase_kn2_input import KEY, KNOWN, flag, load, build, sha
from phase_kn2_models import histories, targets, metrics, calibration_summary

K2 = 'output/phase_k_n2_exploration_run01'
HORIZONS = (1, 3, 5)
WINDOWS = (1, 3, 5, 10)
CLOCKS = {
    'T01': ['half_id'],
    'T02': ['game_pk'],
    'T03': ['game_pk', 'batting_team'],
    'T04': ['game_pk', 'fielding_team'],
    'T05': ['game_pk', 'batter_start'],
    'T06': ['pitcher_stint'],
}
PREDICTIONS = [f'p_{name}_M2' for name in ('reach','strikeout','runs','first_swing','first_ff','walk')]
PREDICTIONS += ['p_start','U','U_mean5','next_matched_M2','next_matched_M3','next_matched_M4','next_matched_M5',
                'future_reach_h1','future_reach_h3','future_reach_h5']


def save(out, name, values):
    pd.DataFrame(values).to_csv(out / (name + '.csv'), index=False, mode='x')


def audit_previous(repo, out):
    ledger = []
    for manifest in ('artifact_manifest.csv','supplement_d01/artifact_manifest.csv'):
        for row in pd.read_csv(repo / K2 / manifest).to_dict('records'):
            relative = Path(row['path'])
            allowed = (relative.as_posix().startswith(K2+'/') or
                       relative.parent.name in {'docs','scripts','tests','config'} and
                       any(tag in relative.name for tag in ('phase_k_n2','phase_kn2')))
            if not allowed or relative.is_absolute() or '..' in relative.parts:
                raise PermissionError(relative)
            file = repo / relative
            if sha(file) != row['sha256'] or file.stat().st_size != row['bytes']:
                raise ValueError(f'Prior artifact changed: {relative}')
            ledger.append(row)
    save(out, 'prior_artifact_check', ledger)
    return {r['path']:r['sha256'] for r in ledger}


def intake(repo, base, out):
    artifacts = audit_previous(repo, out)
    train, tables = load(base, out)
    frame = build(train, tables, out)
    previous = repo / K2 / 'forward_predictions.csv.gz'
    expected = artifacts[f'{K2}/forward_predictions.csv.gz']
    if sha(previous) != expected:
        raise ValueError('Unexpected K-N2 prediction file.')
    saved = pd.read_csv(previous, usecols=KEY + ['game_date','block'] + PREDICTIONS)
    if len(saved) != len(frame) or set(saved.game_pk) != set(train.game_pk) or saved.duplicated(KEY).any():
        raise ValueError('K-N2 forecast keys are incompatible with sealed train.')
    f = frame.merge(saved, on=KEY+['game_date','block'], how='left', validate='one_to_one', indicator=True)
    if not f.pop('_merge').eq('both').all():
        raise ValueError('PA keys, dates, and blocks must match.')
    if not np.allclose(f.U, f.reach-f.p_start, equal_nan=True):
        raise ValueError('Origin U differs from observed reach minus prior probability.')
    f['origin_ok'] = f.eligible & flag(f.pa_end_state_confirmed) & f.outs_after.between(0,3) & f.runner_state_after.notna() & f.gap_post.notna()
    f['scored'] = f.runs.gt(0).astype(float).where(f.runs.notna())
    f['first_take'] = 1-f.first_swing
    add_clocks(f)
    return f, tables


def add_clocks(f):
    defense = f.groupby(['game_pk','fielding_team'], sort=False)
    first = defense.cumcount().eq(0)
    prev_end = defense.pitcher_end.shift()
    prev_start = defense.pitcher_start.shift()
    split = first | f.pitcher_start.ne(prev_end) | prev_start.ne(prev_end)
    # A mixed PA stays in the chronological ledger; the successor gets a new stint.
    stint_counter = split.astype(int).groupby([f.game_pk,f.fielding_team],sort=False).cumsum()
    f['pitcher_stint'] = f.groupby([f.game_pk,f.fielding_team,stint_counter],sort=False).ngroup()
    f['game_ordinal'] = f.groupby('game_pk',sort=False).cumcount()
    f['unknown_edge'] = f.groupby('game_pk',sort=False).at_bat_number.diff().fillna(1).ne(1)
    f['gap_epoch'] = f.unknown_edge.astype(int).groupby(f.game_pk,sort=False).cumsum()
    f['completed_in_half'] = flag(f.is_completed).astype(int).groupby(f.half_id,sort=False).transform('sum')
    f['previous_defending_pitcher'] = prev_end
    f['half_first'] = f.groupby('half_id',sort=False).cumcount().eq(0)


def shift(f, clock, series, lag, allow_gap=False):
    values = f[series] if isinstance(series,str) else series
    keys = [f[key] for key in CLOCKS[clock]]
    moved = values.groupby(keys,sort=False).shift(lag)
    if not allow_gap:
        old = f.gap_epoch.groupby(keys,sort=False).shift(lag)
        moved = moved.where(old.eq(f.gap_epoch))
    if clock == 'T01':
        h = f.half_inning_pa_index.groupby(keys,sort=False).shift(lag)
        moved = moved.where(f.half_inning_pa_index.sub(h).eq(lag))
    return moved


def target_index(f, clock, h, allow_gap=False):
    return shift(f,clock,pd.Series(f.index,index=f.index),-h,allow_gap)


def lookup(f, indices, key):
    return pd.Series(f[key].reindex(indices.to_numpy()).to_numpy(),index=f.index)


def history(f, clock):
    u, z = {}, {}
    for i in range(10):
        direction = 1
        if clock=='T02':
            team = shift(f,clock,'batting_team',i)
            direction = pd.Series(np.where(team.eq(f.batting_team),1,-1),index=f.index)
        if clock in ('T04','T06'):
            direction = -1
        u[i] = shift(f,clock,'U',i)*direction
        recent = shift(f,clock,'reach',i)
        z[i] = recent if clock not in ('T02','T04','T06') else recent*direction
    values = pd.DataFrame(u)
    recorded = values.copy()
    prefix = recorded.notna().cummin(axis=1)
    u5 = recorded.iloc[:,:5]
    return dict(lags=u5, means={w:values.iloc[:,:w].mean(axis=1).where(values.iloc[:,:w].count(axis=1).eq(w)) for w in WINDOWS},
                positive=u5.clip(lower=0).sum(axis=1,min_count=5)/5,
                negative=u5.clip(upper=0).sum(axis=1,min_count=5)/5,
                z5=pd.DataFrame(z).iloc[:,:5].sum(axis=1,min_count=5)/5, z1=z[1], z0=z[0],
                partial=recorded.iloc[:,:5].where(prefix.iloc[:,:5]).mean(axis=1),
                length=prefix.iloc[:,:5].sum(axis=1))


def first_next_half(f):
    return pd.Series(pd.MultiIndex.from_frame(f[['game_pk','half_inning_index']].assign(half_inning_index=f.half_inning_index+1)).map(
        pd.Series(f.index[f.half_first],index=pd.MultiIndex.from_frame(f.loc[f.half_first,['game_pk','half_inning_index']]))),index=f.index,dtype=float)


def reason_counts(f, clock, h, origin, target, out_reason):
    raw = target_index(f,clock,h,True)
    game = target_index(f,'T02',h,True)
    absent = raw.isna()
    if clock in ('T05','T06'):
        # Distinguish missing personal opportunities with the game still in progress.
        stop = np.where(game.isna(),'game_end_or_insufficient_game_PA','identity_or_stint_ended')
    elif clock=='T01':
        stop = np.where(game.isna(),'game_end_or_insufficient_game_PA','half_ended_or_number_gap')
    elif clock in ('T03','T04'):
        stop = np.where(game.isna(),'game_end_or_insufficient_game_PA','team_opportunities_ended')
    else:
        stop = np.repeat('game_end_or_insufficient_game_PA',len(f))
    y=lookup(f,target,'reach')
    labels=np.select([absent, target.isna(), y.isna()],
                     [stop,'number_gap','recorded_future_outcome_ineligible'],default='observed')
    for label,n in pd.Series(labels[origin]).value_counts().items():
        out_reason.append(dict(clock=clock,h=h,reason=label,n=n,origins=int(origin.sum())))


def kn2_audit(f, out, repo):
    quality = pd.read_csv(out/'input_quality.csv').iloc[0]
    baseline = pd.read_csv(repo/K2/'baseline_metrics.csv').query("target=='reach' and model=='M2' and block==0").iloc[0]
    scopes = f.block.ge(3)
    mask0 = f.eligible & f.post_ok & scopes
    legacy = f[KEY+['half_id','half_inning_pa_index','U']].copy()
    histories(legacy,['half_id'],'U',[5])
    pred = f[['next_matched_M2','next_matched_M3','next_matched_M4','next_matched_M5']].notna().all(axis=1)
    rows=[]; flow=[]; profile=[]
    def audit(label,mask,saved,denominator,explanation):
        counts=int(mask.sum()) if isinstance(mask,pd.Series) else int(mask)
        sample=f[mask] if isinstance(mask,pd.Series) else f
        if counts!=saved:
            raise ValueError(f'K-N2 {label}: {counts} != {saved}')
        rows.append(dict(metric=label,n=counts,saved=saved,games=sample.game_pk.nunique(),first=sample.game_date.min(),
                         last=sample.game_date.max(),population=denominator,rule=explanation))
    audit('sequence_PA',len(f),129289,'B1–B5 all PA','physical train')
    audit('physical_pitches',quality.physical_pitch_rows,500792,'B1–B5 J pitch rows','B/S/X excluding automatic')
    audit('outcome_eligible',f.eligible,103808,'B1–B5 all PA','K-N2 outcome gate')
    eval_mask=scopes & f.p_reach_M2.notna() & f.reach.notna()
    audit('baseline_reach',eval_mask,63008,'B3–B5 outcome','forward baseline')
    audit('patch_only',f.eligible&flag(f.official_pbp_checked),24185,'B1–B5 outcomes','patch flag approach, distinct population')
    value=metrics(f.loc[eval_mask,'reach'].to_numpy(),f.loc[eval_mask,'p_reach_M2'].to_numpy())
    value.update(calibration_summary(f.loc[eval_mask,'reach'].to_numpy(),f.loc[eval_mask,'p_reach_M2'].to_numpy()))
    for name in ('log_loss','brier','calibration_slope','calibration_intercept'):
        if not np.isclose(value[name],baseline[name]):
            raise ValueError(f'Baseline {name} did not reproduce')
    for h,expected in [(1,3655),(3,532),(5,47)]:
        observed = targets(f,'reach',h).notna()
        selection = mask0 & observed & legacy.U_mean5.notna()
        if h==1 and not selection.equals(scopes & pred):
            raise ValueError('K-N2 paired forecast rows do not reproduce.')
        audit(f'legacy_h{h}',selection,expected,'B3–B5 eligible and active post state','same half h + prior complete five U')
        stages = [scopes,scopes&f.eligible,mask0,mask0&f.U.notna(),mask0&legacy.U_mean5.notna(),selection]
        labels = ('evaluation_rows','eligible','active_post_confirmed','have_U','five_consecutive_U','future_result_observed')
        for label,stage in zip(labels,stages):
            flow.append(dict(h=h,stage=label,n=int(stage.sum()),games=f.loc[stage,'game_pk'].nunique()))
        for label,stage in [('all_origins',mask0),('outcome_observed',observed&mask0),('history_and_outcome',selection)]:
            sample=f.loc[stage]
            profile.append(dict(h=h,group=label,n=len(sample),mean_half_pa=sample.completed_in_half.mean(),
                two_out=int(sample.outs_after.eq(2).sum()),two_out_rate=sample.outs_after.eq(2).mean(),
                average_gap=sample.gap_post.mean(),runner_states=sample.base_post.nunique(),
                batters=sample.batter_start.nunique(),pitchers=sample.pitcher_start.nunique()))
    low = scopes & f.p_start.lt(.25)
    succes = low & f.reach.eq(1)
    swing = targets(f,'first_swing',1).notna()
    following_ids = targets(f,'batter_start',1).notna()&targets(f,'pitcher_start',1).notna()
    nine = succes & mask0 & swing & following_ids
    audit('p_lt_25',low,int(low.sum()),'B3–B5 available prior probability','p<.25')
    audit('success_given_low_p',succes,int(succes.sum()),'B3–B5 p<.25','observed reach')
    audit('success_post_state',succes&mask0,int((succes&mask0).sum()),'B3–B5 p<.25 and reach','valid origin post state')
    audit('D01_low_p_followup',nine,9,'B3–B5 p<.25 and reach + valid post state','next same-half first swing and IDs observed')
    failures={
        'not_core':~flag(f.core_analysis_eligible),
        'not_complete':~flag(f.is_completed),
        'record_conflict_or_manual':flag(f.official_result_or_identity_conflict)|flag(f.needs_manual_review),
        'mixed_actor':~f.clean_actor,
        'terminal_event_unknown':~f.events.isin(KNOWN),
        'missing_or_uncertain_post':~flag(f.pa_end_state_confirmed)|f.outs_after.isna()|f.runner_state_after.isna(),
        'three_outs':f.outs_after.eq(3),
        'no_prior_probability':f.p_start.isna(),
        'not_in_B3_B5':~scopes,
        'not_five_U':legacy.U_mean5.isna()
    }
    flags = pd.DataFrame(failures)
    overlap=[]
    for a in flags:
        for b in flags:
            overlap.append(dict(reason=a,other=b,all_PA=int((flags[a]&flags[b]).sum()),
                                eval_PA=int((flags[a]&flags[b]&scopes).sum())))
    save(out,'kn2_reproduction',rows)
    save(out,'kn2_flow',flow)
    save(out,'kn2_selection_profile',profile)
    save(out,'kn2_overlapping_exclusions',overlap)
    save(out,'kn2_recomputed_baseline',[value])
