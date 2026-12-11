"""Read original tables; do not expose final test outcomes to modeling."""
from pathlib import Path
import hashlib
import pandas as pd
import numpy as np
from .design import KEY, OUTCOMES, SETS, CATEGORICAL
from .safe_input import SafeInputs


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write_csv(frame, folder, name):
    file = Path(folder) / (name + '.csv')
    tmp = file.with_suffix('.tmp')
    frame.to_csv(tmp, index=False, float_format='%.12g')
    tmp.replace(file)


class Source:
    def __init__(self, root):
        self.root = Path(root)
        self.base = self.root / 'research_pa_2026_build'
        self.e2 = self.base / 'supplement_build_20261127'
        self.rebuilt = self.e2 / 'rebuilt_data/research_pa_2026_build'
        self.split_path = self.base / 'metric_build_20261127/game_split_2026.csv'
        self.split = pd.read_csv(self.split_path)
        self.manifest = []
        self.hashes = {str(self.split_path): digest(self.split_path)}
        self.outcome_games = set()
        self.safe_inputs = SafeInputs(self.split_path)

    def read(self, path, columns, partition, outcome=False):
        if partition not in ['train', 'validation']:
            raise ValueError('Test rows/outcomes are forbidden in phase G')
        path = Path(path)
        cols = list(dict.fromkeys(['game_pk'] + columns))
        safe_path, sealed = self.safe_inputs.resolve(path, partition)
        header = pd.read_csv(safe_path, nrows=0).columns
        absent = set(cols) - set(header)
        if absent:
            raise ValueError(f'{path.name}: missing required columns {absent}')
        games = set(self.split.loc[self.split.dataset_split.eq(partition), 'game_pk'])
        chunks = []
        total = 0
        types = {c: str for c in cols if c in ['runner_state', 'base_out_state']}
        for chunk in pd.read_csv(safe_path, usecols=cols, chunksize=10000, dtype=types, low_memory=False):
            total += len(chunk)
            if not chunk.game_pk.isin(games).all():
                raise ValueError("Unauthorized game in sealed partition")
            chunks.append(chunk.copy())
        frame = pd.concat(chunks, ignore_index=True)
        if outcome:
            self.outcome_games.update(frame.game_pk)
        self.hashes[str(path)] = sealed["source_sha256"]
        self.hashes[str(safe_path)] = sealed["files"][partition]["sha256"]
        self.manifest.append(dict(source=str(path.relative_to(self.root)), partition=partition, rows_source_quality_only=sum(sealed["counts"].values()), rows_used=len(frame), games=frame.game_pk.nunique(), columns=';'.join(cols), dtypes=';'.join(f'{c}:{t}' for c, t in frame.dtypes.items()), outcome=outcome))
        return frame

    def load(self, partition):
        state_cols = list(dict.fromkeys(KEY + SETS['S3'] + ['game_date', 'game_type', 'is_completed', 'half_inning_index', 'base_out_state', 'multi_batter_pa', 'multi_pitcher_pa', 'nonzero_start_count_flag', 'state_reference_pitch_number']))
        state_cols = [c for c in state_cols if c not in ['re_before', 'li_before']]
        p = self.read(self.rebuilt / 'state_build_20261127/current_state_S_2026.csv', state_cols, partition)
        ycols = KEY + [d['column'] for d in OUTCOMES.values()] + ['Y_current_half_inning_remaining_runs', 'future_window_complete_3pa', 'future_window_complete_5pa', 'future_half_window_complete_3pa', 'future_half_window_complete_5pa', 'Y_next_3pa_contains_ineligible', 'Y_next_5pa_contains_ineligible']
        files = [
            (self.rebuilt / 'future_outcome_build_20261127/future_outcome_Y_2026.csv', ycols, True),
            (self.e2 / 'analysis_eligibility_2026.csv', KEY + ['core_analysis_eligible', 'core_exclusion_reasons', 'position_player_pitching_any_in_pa', 'eligible_pa_outcome'], False),
            (self.e2 / 're24_pa_rebuilt_2026.csv', KEY + ['re_before', 'fold_id'], False),
            (self.base / 'metric_build_20261127/li_pa_2026.csv', KEY + ['li_before', 'li_low_sample_flag', 'li_extrapolation_flag'], False),
            (self.e2 / 'we_wpa_supplemented_2026.csv', KEY + ['wpa_batting', 'we_after_confirmed_flag'], True),
            (self.rebuilt / 'history_build_20261127/past_history_H_2026.csv', KEY + ['history_window_complete_3pa', 'history_window_complete_5pa'], False),
        ]
        for path, cols, is_y in files:
            q = self.read(path, cols, partition, is_y)
            if q.duplicated(KEY).any():
                raise ValueError('Duplicated PA key: ' + str(path))
            new = [c for c in q if c not in p or c in KEY]
            p = p.merge(q[new], on=KEY, how='left', validate='one_to_one')
        half = self.read(self.rebuilt / 'future_outcome_build_20261127/half_inning_outcome_2026.csv', ['game_pk', 'half_inning_index', 'half_inning_end_reason'], partition, True)
        p = p.merge(half, on=['game_pk', 'half_inning_index'], how='left', validate='many_to_one')
        p['dataset_split'] = partition
        p['runner_state'] = p.runner_state.str.zfill(3)
        for c in CATEGORICAL:
            p[c] = p[c].map(lambda x: str(x) if pd.notna(x) else np.nan)
        p['re_fixed'] = p.re_before
        p['li_fixed'] = p.li_before
        p = p.sort_values(['game_date'] + KEY).reset_index(drop=True)
        assert p[KEY].duplicated().sum() == 0
        return p


def eligible(p, name):
    definition = OUTCOMES[name]
    result = p.core_analysis_eligible.eq(True) & p.is_completed.eq(1) & p[definition['column']].notna()
    # Follow E2 core eligibility without silently removing all multi-player PA.
    # Such PA remain research outcomes; starting player identity may change later.
    return result


def forward_folds(split):
    train = split[split.dataset_split.eq('train')].copy()
    dates = np.array(sorted(train.game_date.unique()))
    boundaries = [0, int(.4 * len(dates)), int(.6 * len(dates)), int(.8 * len(dates)), len(dates)]
    train['g_fold'] = -1
    for f in range(1, 4):
        train.loc[train.game_date.isin(dates[boundaries[f]:boundaries[f + 1]]), 'g_fold'] = f
    train['role'] = np.where(train.g_fold.eq(-1), 'initial_training_no_oof', 'forward_oof')
    return train
