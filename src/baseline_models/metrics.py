"""Re-estimate state RE and empirical LI inside each outer training period."""
import numpy as np
import pandas as pd


def state_keys(frame):
    q = pd.DataFrame(index=frame.index)
    q['base'] = frame.base_out_state
    q['phase'] = pd.cut(frame.inning, [0, 3, 6, 9, np.inf], labels=['early', 'middle', 'late', 'extra']).astype(str)
    q['diff'] = frame.score_diff.clip(-5, 5).astype(int).astype(str)
    q['parent'] = q.phase + '|' + q['diff'] + '|' + frame.outs_before.astype(int).astype(str)
    q['fine'] = frame.inning.clip(upper=10).astype(int).astype(str) + '|' + frame.inning_topbot + '|' + q['diff'] + '|' + q.base
    return q


class StateMetrics:
    def fit(self, frame):
        self.fit_games_ = sorted(frame.game_pk.unique().tolist())
        self.max_date_ = frame.game_date.max()
        k = state_keys(frame)
        re_mask = frame.is_completed.eq(1) & frame.inning.le(9) & frame.half_inning_end_reason.eq('three_outs') & frame.Y_current_half_inning_remaining_runs.notna()
        labels = frame.loc[re_mask, 'Y_current_half_inning_remaining_runs']
        self.re_ = labels.groupby(k.loc[re_mask, 'base']).mean()
        self.re_fallback_ = float(labels.mean())
        li_mask = frame.is_completed.eq(1) & frame.wpa_batting.notna() & frame.we_after_confirmed_flag.eq(True)
        absolute = frame.loc[li_mask, 'wpa_batting'].abs()
        self.mean_ = float(absolute.mean())
        self.parent_ = absolute.groupby(k.loc[li_mask, 'parent']).mean()
        self.fine_ = absolute.groupby(k.loc[li_mask, 'fine']).agg(['mean', 'size'])
        if not self.mean_ > 0 or not np.isfinite(self.re_fallback_):
            raise ValueError('Insufficient metric reference data')
        return self

    def transform(self, frame):
        p = frame.copy()
        k = state_keys(p)
        p['re_before'] = k.base.map(self.re_).fillna(self.re_fallback_)
        n = k.fine.map(self.fine_['size']).fillna(0)
        local = k.fine.map(self.fine_['mean']).fillna(0)
        parent = k.parent.map(self.parent_).fillna(self.mean_)
        p['li_before'] = (n * local + 30 * parent) / (n + 30) / self.mean_
        p['li_nested_low_sample'] = n.lt(30)
        return p


def nested_metrics(train, target):
    """Train rows cross-fitted by existing metric game folds; target from all train."""
    if set(train.game_pk) & set(target.game_pk):
        raise ValueError('Metric target games must be disjoint')
    blocks = []
    provenance = []
    for f in sorted(train.fold_id.unique()):
        fit = train[train.fold_id.ne(f)]
        held = train[train.fold_id.eq(f)]
        assert not set(fit.game_pk) & set(held.game_pk)
        mapper = StateMetrics().fit(fit)
        blocks.append(mapper.transform(held))
        provenance.append(dict(stage='inner_metric_crossfit', excluded_metric_fold=int(f), fit_games=fit.game_pk.nunique(), target_games=held.game_pk.nunique(), fit_max_date=fit.game_date.max(), overlap_games=0))
    mapper = StateMetrics().fit(train)
    provenance.append(dict(stage='outer_metric_target', excluded_metric_fold=-1, fit_games=train.game_pk.nunique(), target_games=target.game_pk.nunique(), fit_max_date=train.game_date.max(), target_min_date=target.game_date.min(), overlap_games=0))
    return pd.concat(blocks).sort_index(), mapper.transform(target), mapper, provenance
