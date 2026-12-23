"""Independent PA reference metric recalculation and separate event-state RE."""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path('src').resolve()))
from phase_j.data import load_cache,save_cache
from phase_k.data import attach_targets,restore_now_metadata
from phase_j.temporal import add_axes,future_pointers,labels
from history_models.data import calculate
from baseline_models.design import KEY

ROOT=Path('output/phase_k_r3_2_r_reconstruction_20261219')
DATA=ROOT/'05_reconstructed_datasets_v2'
K=Path('output/phase_k_m_indicator_validation_20261216')
J=Path('output/phase_j_temporal_intervention_behavior_20261216')
MET=ROOT/'06_metric_recalculation/v2'
SHY=ROOT/'07_shy_reconstruction/v2'

def read(name,**kwargs):return pd.read_csv(DATA/(name+'.csv.gz'),low_memory=False,**kwargs)
def write(d,p):d.to_csv(p,index=False)

def keys(d):
    phase=np.select([d.inning<=3,d.inning<=6,d.inning<=9],['early','middle','late'],default='extra')
    diff=d.score_diff.clip(-5,5).astype(int).astype(str)
    parent=pd.Series(phase,index=d.index)+'|'+diff+'|'+d.outs_before.astype(int).astype(str)
    fine=d.inning.clip(upper=10).astype(int).astype(str)+'|'+d.inning_topbot+'|'+diff+'|'+d.base_out_state
    return parent,fine

def reference(d):
    eligible=d.is_completed.eq(1)&d.inning.le(9)&d.half_inning_end_reason.eq('three_outs')&d.Y_current_half_inning_remaining_runs.notna()
    rr=d.loc[eligible,['base_out_state','Y_current_half_inning_remaining_runs']]
    re=rr.groupby('base_out_state').Y_current_half_inning_remaining_runs.agg(['size','mean','std'])
    fallback=rr.Y_current_half_inning_remaining_runs.mean()
    parent,fine=keys(d)
    good=d.is_completed.eq(1)&d.wpa_batting.notna()&d.we_after_confirmed_flag.eq(True)
    wpa=d.loc[good,'wpa_batting'].abs()
    parent_mean=wpa.groupby(parent[good]).mean()
    fine_stats=wpa.groupby(fine[good]).agg(['mean','size'])
    return re,fallback,parent_mean,fine_stats,wpa.mean()

def apply(d,ref):
    re,fallback,parent_mean,fine_stats,overall=ref
    parent,fine=keys(d)
    before=d.base_out_state.map(re['mean']).fillna(fallback)
    n=fine.map(fine_stats['size']).fillna(0)
    weighted=n*fine.map(fine_stats['mean']).fillna(0)+30*parent.map(parent_mean).fillna(overall)
    li=weighted/(n+30)/overall
    after=d.re_end_key.map(re['mean']).mask(d.re_terminal,0)
    delta=(d.runs_in_pa+after-before).where(d.re_allowed)
    return before,li,after,delta

def calculate_metrics(train,valid,stage):
    tables=[]; rows=[]
    for split,d in [('train',train),('validation',valid)]:
        p=d.copy()
        before=pd.Series(np.nan,index=p.index);li=before.copy();after=before.copy();delta=before.copy()
        folds=sorted(p.fold_id.unique()) if split=='train' else [None]
        for fold in folds:
            fit=train.loc[train.fold_id.ne(fold)] if fold is not None else train
            mask=p.fold_id.eq(fold) if fold is not None else pd.Series(True,index=p.index)
            target=p.loc[mask]
            assert not set(fit.game_pk)&set(target.game_pk)
            ref=reference(fit)
            ref[0].reset_index().assign(stage=stage,split=split,fold=fold).to_csv(MET/f'{stage}_{split}_{fold}_RE_reference.csv',index=False)
            values=apply(target,ref)
            for series,value in zip([before,li,after,delta],values):series.loc[mask]=value
        for name,new in [('re_before',before),('li_before',li)]:
            old=p[name];both=old.notna()&new.notna()
            rows.append(dict(stage=stage,split=split,metric=name,total=len(p),observed=int(both.sum()),mismatch=int((abs(old[both]-new[both])>1e-10).sum()),max_abs=float(abs(old[both]-new[both]).max()),mean_abs=float(abs(old[both]-new[both]).mean())))
        q=p[KEY].copy();q['re_before_old']=p.re_before;q['li_before_old']=p.li_before;q['RE_before']=before;q['LI_before']=li;q['RE_after']=after;q['RE24']=delta
        q.to_csv(MET/f'{stage}_{split}_PA_metrics.csv.gz',index=False)
        p['re_before']=before;p['li_before']=li
        for n in [1,3,5]:
            p[f'h_re24_{n}']=pd.concat([p[f'ptr_team_{j}'].map(delta) for j in range(1,n+1)],axis=1).sum(axis=1,min_count=n)
        tables.append(p)
    return tables,rows

def main():
    MET.mkdir(exist_ok=True); SHY.mkdir(exist_ok=True)
    venue=pd.read_csv(ROOT/'02_venue_repair/venue_reconstructed.csv').set_index('game_pk')
    assert venue.venue_id.notna().all()
    train,valid=load_cache(J/'J1/prepared_final.joblib')
    allowed=set(venue.index);assert set(train.game_pk)|set(valid.game_pk)==allowed
    # Independent reproduction of the frozen PA metrics, keeping same fold reference definition.
    calculated,comparison=calculate_metrics(train,valid,'independent_existing')
    events=read('pitcher_appearance_events')
    assert set(events.game_pk)==allowed
    assert events.event_id.is_unique
    eventpa=events.loc[events.pa_terminal].set_index(KEY)
    assert eventpa.index.is_unique
    coverage=[]
    for split,d in zip(['train','validation'],calculated):
        matched=pd.MultiIndex.from_frame(d[KEY]).isin(eventpa.index)
        olddone=d.is_completed.eq(1).to_numpy()
        coverage.append(dict(split=split,rows=len(d),old_completed=int(olddone.sum()),new_event_completed=int(matched.sum()),old_only=int((olddone&~matched).sum()),new_only=int((~olddone&matched).sum())))
        delta=d.loc[olddone!=matched,KEY+['is_completed','events']].copy()
        delta['pbp_completed']=matched[olddone!=matched]
        delta.to_csv(SHY/f'{split}_completion_disagreement.csv',index=False)
    write(pd.DataFrame(coverage),SHY/'completion_comparison.csv')
    assert all(x['old_only']==0 and x['new_only']==0 for x in coverage), 'Unresolved completed-PA definition discrepancy'
    # Retain legacy PA definition for model comparability; flag discrepancies instead of treating all PBP plays as PA.
    # Reconstruct models' existing S/H/Y on the existing Statcast-supported PA universe.
    # Existing J completion/labels are checked against the corrected event series above.
    newframes=[]
    for split,p in zip(['train','validation'],calculated):
        d,r,now=restore_now_metadata(load_cache(K/f'{split}_decorated.joblib'))
        allowed_split=set(venue.index[venue.dataset_split.eq(split)])
        assert set(p.game_pk)==allowed_split and set(r.game_pk)==allowed_split
        p=attach_targets(p,d)
        old_p=p.copy()
        p=calculate(p);p=p.loc[:,~p.columns.duplicated(keep='last')]
        pointers=future_pointers(p);future=labels(p,pointers)
        y_audit=[]
        for h,y in future.items():
            for target in ['reach','strikeout','score','runs']:
                col=f'J_Y_{target}_{h}'; old=old_p[col]; new=y[target]; match=old.eq(new)|(old.isna()&new.isna()); y_audit.append({'column':col,'different':int((~match).sum())}); p[col]=new
            p[f'J_target_{h}']=y.target_at_bat_number
            p[f'J_samehalf_{h}']=y.same_half
            p[f'J_samepitcher_{h}']=y.same_pitcher_stint
        pd.DataFrame(y_audit).to_csv(SHY/f'{split}_future_rebuild_comparison.csv',index=False)
        history_cols=[c for c in p if c.startswith('h_') and c in old_p]
        pd.DataFrame([{'column':c,'different':int((~(p[c].eq(old_p[c])|(p[c].isna()&old_p[c].isna()))).sum())} for c in history_cols]).to_csv(SHY/f'{split}_history_rebuild_comparison.csv',index=False)
        for table in [p,r,now]:
            table['venue_id']=table.game_pk.map(venue.venue_id).astype(int).astype(str)
            table['venue_name']=table.game_pk.map(venue.venue_name)
        # Update event-level stale pre-out fields only in corrected physical pitch rows.
        pp=events.loc[events.statcast_matched,KEY+['pitch_number','outs_before']].copy()
        pp['pitch_number']=pp.pitch_number.astype(int)
        assert not pp.duplicated(KEY+['pitch_number']).any()
        correct=pp.set_index(KEY+['pitch_number']).outs_before
        idx=pd.MultiIndex.from_frame(r[KEY+['pitch_number']]);change=correct.reindex(idx).to_numpy()
        good=~pd.isna(change)&(change!=r.outs_when_up.to_numpy())
        pd.DataFrame({'game_pk':r.loc[good,'game_pk'],'at_bat_number':r.loc[good,'at_bat_number'],'pitch_number':r.loc[good,'pitch_number'],'old_outs':r.loc[good,'outs_when_up'],'corrected_outs':change[good]}).to_csv(SHY/f'{split}_pitch_outs_changes.csv',index=False)
        r.loc[good,'outs_when_up']=change[good]
        idx2=pd.MultiIndex.from_frame(now[KEY+['pitch_number']]);now_change=correct.reindex(idx2).to_numpy()
        mask=~pd.isna(now_change)&(now_change!=now.outs_before.to_numpy());now.loc[mask,'outs_before']=now_change[mask]
        save_cache((p,r,now),SHY/f'{split}_reconstructed.joblib')
        # Full materialization in sealed cache; PA and pitch projections for inspection.
        p[KEY+['game_date','venue_id','venue_name','is_completed','re_before','li_before']].to_csv(SHY/f'{split}_PA_state.csv.gz',index=False)
        newframes.append((p,r,now))
    # Event-based standard RE at PA start, computed only from regular completed half-innings.
    e=events.sort_values(['game_pk','event_order']).copy()
    e['fold_id']=e.game_pk.map(train.groupby('game_pk').fold_id.first())
    e['dataset_split']=e.game_pk.map(venue.dataset_split)
    for when in ['before','after']:
        e[f'key_{when}']=e[f'outs_{when}'].astype(str)+'_'+e[[f'runner_{b}_{when}' for b in [1,2,3]]].notna().astype(int).astype(str).agg(''.join,axis=1)
    terminal=e.groupby('half_id',sort=False).last()
    end_runs=terminal.home_after+terminal.away_after
    e['remaining_runs']=e.half_id.map(end_runs)-e.home_before-e.away_before
    e['normal_complete']=e.inning.le(9)&e.half_id.map(terminal.outs_after).eq(3)
    first=e.loc[e.pa_terminal,KEY].merge(e.groupby(KEY,sort=False).head(1),on=KEY,validate='one_to_one')
    eligible=first.normal_complete&first.state_replay_confirmed&first.outs_before.lt(3)&first.remaining_runs.ge(0)&first.dataset_split.eq('train')
    e['event_RE_before']=np.nan;e['event_RE_after']=np.nan
    for fold in [0,1,2,3,4,None]:
        fit=first.loc[eligible & (first.fold_id.ne(fold) if fold is not None else True)]
        target=e.fold_id.eq(fold) if fold is not None else e.dataset_split.eq('validation')
        assert not set(fit.game_pk)&set(e.loc[target,'game_pk'])
        state=fit.groupby('key_before').remaining_runs.agg(['size','mean','std'])
        state.to_csv(MET/f'event_RE_reference_{fold}.csv')
        e.loc[target,'event_RE_before']=e.loc[target,'key_before'].map(state['mean'])
        e.loc[target,'event_RE_after']=e.loc[target,'key_after'].map(state['mean']).mask(e.loc[target,'outs_after'].eq(3),0)
    # Unknown state/extra innings are set aside for the event-standard RE applicability.
    good=e.state_replay_confirmed&e.inning.le(9)&e.outs_before.lt(3)
    e.loc[~good,['event_RE_before','event_RE_after']]=np.nan
    e['event_RE24']=e.runs_scored+e.event_RE_after-e.event_RE_before
    e['WPA_independent']=e.home_WE_after-e.home_WE_before
    e['WPA_difference']=e.WPA_independent-e.home_WPA_pitch
    e[['game_pk','event_id','half_id','at_bat_number','event_order','dataset_split','key_before','key_after','event_RE_before','event_RE_after','event_RE24','WPA_independent','WPA_difference','home_WE_before','home_WE_after','attack_RE24_pa']].to_csv(MET/'event_metrics_recalculated.csv.gz',index=False)
    comparison.append(dict(stage='event',split='both',metric='WPA',total=len(e),observed=int(e.WPA_independent.notna().sum()),mismatch=int((e.WPA_difference.abs()>1e-10).sum()),max_abs=e.WPA_difference.abs().max(),mean_abs=e.WPA_difference.abs().mean()))
    write(pd.DataFrame(comparison),MET/'metric_comparison.csv')
    print(pd.DataFrame(comparison).to_string(index=False));print(pd.DataFrame(coverage).to_string(index=False),flush=True)
if __name__=='__main__':main()
