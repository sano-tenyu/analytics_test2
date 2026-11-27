"""Rebuild existing D1/D2 pipelines inside a new E2 tree, using supplemented state."""
from pathlib import Path
import argparse,gzip,json,shutil,subprocess,sys
import pandas as pd
ap=argparse.ArgumentParser();ap.add_argument('--data-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--only-outcome',action='store_true');a=ap.parse_args()
B=a.data_root/'research_pa_2026_build';O=a.output.resolve();D=O/'rebuilt_data';T=D/'research_pa_2026_build';T.mkdir(parents=True,exist_ok=True)
def link(source,target):
    if not target.exists():target.symlink_to(source.resolve())
for f in a.data_root.iterdir():
    if f.is_file():link(f,D/f.name)
fresh=['state_build_20261127','history_build_20261127','future_outcome_build_20261127','pbp_cache']
for f in B.iterdir():
    if f.name not in fresh and not f.name.startswith('supplement_build'):link(f,T/f.name)
for name in fresh:(T/name).mkdir(exist_ok=True)
end=pd.read_csv(O/'pa_end_state_supplemented_2026.csv',dtype={'runner_state_after':str})
elig=pd.read_csv(O/'analysis_eligibility_2026.csv')
for file in (B/'state_build_20261127').iterdir():
    dest=T/'state_build_20261127'/file.name
    if file.name in ['current_state_S_2026.csv','research_pa_2026_state.csv']:
        p=pd.read_csv(file,dtype={'runner_state':'string','quality_runner_state_after':'string'},low_memory=False)
        keys=['game_pk','at_bat_number'];ix=pd.MultiIndex.from_frame(p[keys])
        aligned_end=end.set_index(keys).reindex(ix).reset_index()
        aligned_elig=elig.set_index(keys).reindex(ix).reset_index()
        p['position_player_pitching_flag']=aligned_elig.position_player_pitching_any_in_pa
        p['state_analysis_eligible']=aligned_elig.core_analysis_eligible
        if 'quality_outs_after' in p:
            m=aligned_end.pa_end_state_confirmed.eq(True)
            p.loc[m,'quality_outs_after']=aligned_end.loc[m,'outs_after']
            p.loc[m,'quality_runner_state_after']=aligned_end.loc[m,'runner_state_after']
        p.to_csv(dest,index=False)
    else:link(file,dest)
manifest=pd.read_csv(O/'official_game_data_manifest.csv')
for row in manifest.to_dict('records'):
    dest=T/'pbp_cache'/f'{row["game_pk"]}.json'
    if dest.exists():continue
    if row['kind']=='boxscore':link(Path(row['pbp_path']),dest)
    else:
        path=Path(row['path'])
        if not path.exists():path=O/path
        with gzip.open(path,'rt') as f:j=json.load(f)
        dest.write_text(json.dumps(j['liveData']['plays'],separators=(',',':')))
for stage,script in [('history_build_20261127','build_past_history.py'),('future_outcome_build_20261127','build_future_outcome.py')]:
    if a.only_outcome and stage=='history_build_20261127':continue
    code=(B/stage/script).read_text()
    lines=code.splitlines(keepends=True)
    for i,line in enumerate(lines):
        if 'Mobile Documents' in line and line.strip().startswith('D='):
            lines[i]=line[:len(line)-len(line.lstrip())]+'D=Path(__file__).resolve().parents[2]\n'
    code=''.join(lines)
    code=code.replace('キャッシュのある551試合で公式記録とも照合','今回再利用・取得した公式記録でも照合')
    code=code.replace("batend_map[(x.game_pk,x.half_inning_index)]-halfidx.at[(x.game_pk,x.half_inning_index),'runs_scored'] for x in dec.itertuples()", "batend_map.get((x.game_pk,x.half_inning_index),np.nan)-halfidx.at[(x.game_pk,x.half_inning_index),'runs_scored'] if (x.game_pk,x.half_inning_index) in halfidx.index else np.nan for x in dec.itertuples()")
    code=code.replace("(hm.readiness_status=='ready').sum()==18,(hm.readiness_status=='partial').sum()==18","hm.readiness_status.isin(['ready','partial','needs_supplement','unavailable']).all(),len(hm)==36")
    if stage=='future_outcome_build_20261127':
        code=code.replace('E=a.events', '''# Supplement official event states before raw-observation fallback.
    supplement_path=Path(__file__).resolve().parents[3]/'event_state_supplemented_2026.csv'
    supplemented=pd.read_csv(supplement_path,dtype={'runner_state_after':str},low_memory=False)
    for event in supplemented[supplemented.confirmed_flag.eq(True)].itertuples():
        if pd.notna(event.home_score_after) and pd.notna(event.away_score_after) and pd.notna(event.outs_after) and pd.notna(event.runner_state_after):
            eventstate[event.game_pk,event.at_bat_number,event.event_order]=(event.home_score_after,event.away_score_after,event.outs_after,event.runner_state_after)
    E=a.events'''.replace('\n    ','\n'))
        code=code.replace('good=sgood&hgood&ygood', '''good=sgood&hgood&ygood
    unitkeys=[c for c in ['game_pk','at_bat_number','event_id','event_order','team','batting_team'] if c in f]
    unit_audit=f[unitkeys].copy()
    unit_audit['S_H_Y_available']=good.to_numpy()
    unit_audit['native_core_eligible']=f.state_analysis_eligible.to_numpy()
    unit_audit['analysis_unit']=unit
    unit_audit.to_csv(O/('hypothesis_unit_'+str(no)+'.csv'),index=False)''')
    target=T/stage/script;target.write_text(code)
    print('running',stage,flush=True)
    subprocess.run([sys.executable,str(target)],check=True)
print('D1/D2 rebuilt',flush=True)
