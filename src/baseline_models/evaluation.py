"""Proper prediction scores, calibration and game-cluster bootstrap."""
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, brier_score_loss, roc_auc_score, average_precision_score, mean_absolute_error, mean_squared_error, mean_poisson_deviance
from .design import SEED


def scores(y, prediction, kind, weights=None):
    y = np.asarray(y, dtype=float)
    p = np.asarray(prediction, dtype=float)
    if kind == 'binary':
        p = np.clip(p, 1e-12, 1 - 1e-12)
        result = dict(log_loss=log_loss(y, p, labels=[0, 1], sample_weight=weights), brier=brier_score_loss(y, p, sample_weight=weights), roc_auc=roc_auc_score(y, p, sample_weight=weights) if len(np.unique(y)) == 2 else np.nan, pr_auc=average_precision_score(y, p, sample_weight=weights))
        bins = np.minimum((p * 10).astype(int), 9)
        w = np.ones(len(y)) if weights is None else np.asarray(weights)
        result['ece_10_equal_width'] = sum(abs(np.average(p[bins == b], weights=w[bins == b]) - np.average(y[bins == b], weights=w[bins == b])) * w[bins == b].sum() / w.sum() for b in np.unique(bins) if w[bins == b].sum() > 0)
    else:
        result = dict(mae=mean_absolute_error(y, p, sample_weight=weights), rmse=np.sqrt(mean_squared_error(y, p, sample_weight=weights)), poisson_deviance=mean_poisson_deviance(y, np.maximum(p, 1e-12), sample_weight=weights))
    result['mean_prediction'] = np.average(p, weights=weights)
    result['mean_observed'] = np.average(y, weights=weights)
    result['bias_prediction_minus_observed'] = result['mean_prediction'] - result['mean_observed']
    return result


def calibration(y, prediction):
    d = pd.DataFrame(dict(y=y, prediction=prediction))
    d['bin'] = np.minimum((d.prediction * 10).astype(int), 9)
    return d.groupby('bin').agg(n=('y', 'size'), observed=('y', 'mean'), predicted=('prediction', 'mean')).reset_index()


def bootstrap(frame, kind, repetitions=300):
    games, ix = np.unique(frame.game_pk, return_inverse=True)
    rng = np.random.default_rng(SEED)
    result = []
    for _ in range(repetitions):
        multiplicities = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games))
        w = multiplicities[ix]
        active = w > 0
        result.append(scores(frame.y_true.to_numpy()[active], frame.prediction_model.to_numpy()[active], kind, w[active]))
    table = pd.DataFrame(result)
    return {k: v for c in table for k, v in [(c + '_ci_low', table[c].quantile(.025)), (c + '_ci_high', table[c].quantile(.975))]}
