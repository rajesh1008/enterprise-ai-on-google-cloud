"""Data-only logistic inference format; no executable object deserialisation.
Only the fixed Chapter 5A logistic pipeline is supported. No GBM fallback.
"""
import json
import math
from types import SimpleNamespace
import numpy as np
from scipy.special import expit
from .features import FEATURE_NAMES, spec_hash

MAX_BYTES = 65536

def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('duplicate JSON key')
        out[k] = v
    return out

def _bad_constant(_):
    raise ValueError('nonfinite JSON constant')

def _number(v):
    if type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 1e8:
        raise ValueError('invalid numeric parameter')
    return float(v)

def _vector(v, n):
    if type(v) is not list or len(v) != n:
        raise ValueError('invalid vector shape')
    return np.asarray([_number(x) for x in v])

def _keys(d, keys):
    if type(d) is not dict or set(d) != set(keys):
        raise ValueError('unexpected schema')

def _encode_model(m):
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    if type(m) is not Pipeline or list(m.named_steps) != ['standardscaler', 'logisticregression']:
        raise ValueError('unsupported pipeline; no executable fallback')
    s, lr = m.named_steps.values()
    if type(s) is not StandardScaler or type(lr) is not LogisticRegression or list(lr.classes_) != [0, 1] or list(m.feature_names_in_) != FEATURE_NAMES:
        raise ValueError('unsupported logistic contract')
    return dict(mean=s.mean_.tolist(), scale=s.scale_.tolist(), coef=lr.coef_[0].tolist(), intercept=float(lr.intercept_[0]))

class LogisticData:
    def __init__(self, d):
        _keys(d, ['mean','scale','coef','intercept'])
        n = len(FEATURE_NAMES)
        self.mean = _vector(d['mean'], n); self.scale = _vector(d['scale'], n); self.coef = _vector(d['coef'], n); self.intercept = _number(d['intercept'])
        if np.any(self.scale < 1e-12): raise ValueError('invalid scale')
        self.named_steps = {'standardscaler': SimpleNamespace(mean_=self.mean, scale_=self.scale), 'logisticregression': SimpleNamespace(coef_=self.coef[None,:])}
    def predict_proba(self, x):
        if list(getattr(x,'columns',[])) != FEATURE_NAMES: raise ValueError('feature order mismatch')
        x = np.asarray(x, dtype=float)
        if x.ndim != 2 or not np.isfinite(x).all() or np.any(np.abs(x)>1e8): raise ValueError('invalid feature input')
        p = expit(((x-self.mean)/self.scale) @ self.coef + self.intercept)
        return np.column_stack((1-p,p))

class PlattData:
    def __init__(self, d):
        _keys(d,['slope','intercept']); self.slope = _number(d['slope']); self.intercept = _number(d['intercept'])
    def transform(self,p):
        p=np.asarray(p,dtype=float)
        if not np.isfinite(p).all() or np.any((p<0)|(p>1)): raise ValueError('invalid probability')
        return expit(self.slope*np.log(np.clip(p,1e-6,1-1e-6)/(1-np.clip(p,1e-6,1-1e-6)))+self.intercept)

def encode(bundle):
    from .train import PlattCalibrator
    from sklearn.linear_model import LogisticRegression
    _keys(bundle,['model','calibrator','reason_model','feature_spec_hash','feature_names'])
    c=bundle['calibrator']
    if type(c) is not PlattCalibrator or type(c.lr) is not LogisticRegression or list(c.lr.classes_) != [0,1]: raise ValueError('unsupported calibrator')
    d=dict(format='halcyon-logistic-v1',feature_names=bundle['feature_names'],feature_spec_hash=bundle['feature_spec_hash'],model=_encode_model(bundle['model']),reason_model=_encode_model(bundle['reason_model']),calibrator=dict(slope=float(c.lr.coef_[0,0]),intercept=float(c.lr.intercept_[0])))
    blob=json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode(); decode(blob); return blob

def decode(blob):
    if len(blob)>MAX_BYTES: raise ValueError('oversize model')
    d=json.loads(blob,object_pairs_hook=_pairs,parse_constant=_bad_constant)
    _keys(d,['format','feature_names','feature_spec_hash','model','reason_model','calibrator'])
    if d['format']!='halcyon-logistic-v1' or d['feature_names']!=FEATURE_NAMES or d['feature_spec_hash']!=spec_hash(): raise ValueError('unsupported model format or feature contract')
    return dict(model=LogisticData(d['model']),reason_model=LogisticData(d['reason_model']),calibrator=PlattData(d['calibrator']),feature_names=d['feature_names'],feature_spec_hash=d['feature_spec_hash'])
