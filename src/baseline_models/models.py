"""Fold-fitted preprocessing and reproducible candidate estimators."""
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.dummy import DummyClassifier, DummyRegressor
from .design import CATEGORICAL, SETS, SEED, assert_features


def make_model(spec, kind):
    cols = SETS[spec['feature_set']]
    assert_features(cols)
    cats = [c for c in cols if c in CATEGORICAL]
    nums = [c for c in cols if c not in cats]
    transformers = []
    if nums:
        transformers.append(('numeric', Pipeline([('impute', SimpleImputer(strategy='median', add_indicator=True, keep_empty_features=True)), ('scale', StandardScaler())]), nums))
    if cats:
        transformers.append(('category', Pipeline([('impute', SimpleImputer(strategy='constant', fill_value='__missing__')), ('encode', OneHotEncoder(handle_unknown='infrequent_if_exist', min_frequency=20, max_categories=64, sparse_output=False, dtype=np.float32))]), cats))
    pre = ColumnTransformer(transformers, remainder='drop')
    family = spec['family']
    if family == 'dummy':
        est = DummyClassifier(strategy='prior') if kind == 'binary' else DummyRegressor(strategy='mean')
    elif family == 'linear':
        est = LogisticRegression(C=float(spec['param']), solver='lbfgs', max_iter=500, tol=1e-5, random_state=SEED) if kind == 'binary' else PoissonRegressor(alpha=float(spec['param']), max_iter=500, tol=1e-6)
    else:
        cls = HistGradientBoostingClassifier if kind == 'binary' else HistGradientBoostingRegressor
        opts = dict(max_iter=80, learning_rate=.08, max_leaf_nodes=int(spec['param']), min_samples_leaf=50, l2_regularization=10., max_bins=64, early_stopping=False, random_state=SEED)
        if kind == 'count':
            opts['loss'] = 'poisson'
        est = cls(**opts)
    return Pipeline([('preprocessing', pre), ('estimator', est)])


def predict(model, x, kind):
    pred = model.predict_proba(x)[:, 1] if kind == 'binary' else model.predict(x)
    if not np.isfinite(pred).all() or (pred < 0).any() or (kind == 'binary' and (pred > 1).any()):
        raise ValueError('Invalid prediction')
    return pred


def model_frame(frame, spec):
    x = frame.copy()
    if spec['metric_mode'] == 'fixed_sensitivity':
        x['re_before'], x['li_before'] = x.re_fixed, x.li_fixed
    return x[SETS[spec['feature_set']]]
