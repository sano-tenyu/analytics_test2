"""Frozen outcomes, whitelist, candidate grid and selection rule."""
SEED = 20261204
VERSION = 'G1_nested_forward'
KEY = ['game_pk', 'at_bat_number']
OUTCOMES = {
    'Y1': dict(column='Y_current_pa_reached', kind='binary', priority='secondary', definition='Current PA: hits + nonintentional walk + HBP; research reach, not official OBP'),
    'Y2': dict(column='Y_next_3pa_score_flag', kind='binary', priority='primary_A', definition='Current PA is first of 3 completed PA of same team within game; may cross offensive half innings; interval scoreboard runs > 0'),
    'Y3': dict(column='Y_next_5pa_runs_interval', kind='count', priority='secondary', definition='Current PA is first of 5 completed PA of same team within game; interval scoreboard run increment; may cross halves'),
    'Y4': dict(column='Y_current_half_inning_score_flag', kind='binary', priority='primary_B', definition='Runs from first observation before current PA through actual end of current offensive half > 0'),
    'Y5': dict(column='Y_next_offensive_inning_score_flag', kind='binary', priority='secondary', definition='Same team next offensive half runs > 0; absent offensive half is missing, not zero'),
}
S0 = ['inning', 'inning_topbot', 'score_diff', 'outs_before', 'runner_state']
S1 = S0 + ['batting_we_before', 're_before', 'li_before']
S2 = S1 + ['stand', 'p_throws', 'is_home_batting', 'pitcher_pitch_count_before', 'venue_id', 'bat_score_before', 'fld_score_before']
SETS = {'S0': S0, 'S1': S1, 'S2': S2, 'S3': S2 + ['batter_start', 'pitcher_start'], 'RE': ['re_before'], 'none': ['inning']}
CATEGORICAL = ['inning_topbot', 'runner_state', 'stand', 'p_throws', 'venue_id', 'batter_start', 'pitcher_start']
ALLOWED = set(S0 + S1 + S2 + SETS['S3'])
SELECTION_RULE = 'Nested forward CV only; mean fold LogLoss for binary / MAE for count; candidates within 0.001 binary or 0.005 count of best prefer fewer S features, then linear, then shallow tree. Fixed-metric sensitivity excluded.'


def assert_features(columns):
    bad = set(columns) - ALLOWED
    if bad:
        raise ValueError('Forbidden state feature: ' + ','.join(sorted(bad)))


def candidates(kind):
    rows = [dict(model_id='dummy', feature_set='none', family='dummy', param=0, metric_mode='nested')]
    for s in ['S0', 'S1', 'S2', 'S3']:
        rows += [dict(model_id='linear_' + s, feature_set=s, family='linear', param=1., metric_mode='nested'),
                 dict(model_id='hist_' + s, feature_set=s, family='hist', param=7, metric_mode='nested')]
    rows += [dict(model_id='linear_S2_regularized', feature_set='S2', family='linear', param=.1 if kind == 'binary' else 10., metric_mode='nested'),
             dict(model_id='hist_S2_leaf15', feature_set='S2', family='hist', param=15, metric_mode='nested'),
             dict(model_id='re_only', feature_set='RE', family='linear', param=1., metric_mode='nested'),
             dict(model_id='linear_S1_fixed_metrics', feature_set='S1', family='linear', param=1., metric_mode='fixed_sensitivity')]
    return rows
