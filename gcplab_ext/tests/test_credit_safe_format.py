import json
import numpy as np
import pytest
from test_credit import sample_bundle
from gcplab_ext.credit.safe_format import encode, decode
from gcplab_ext.credit.data import generate
from gcplab_ext.credit.features import transform
from gcplab_ext.credit.registry import Registry
from gcplab_ext.credit.train import reason_codes

@pytest.fixture(scope='module')
def bundle():return sample_bundle()
def test_numeric_parity(bundle):
    x=transform(generate(n=500,seed=9));safe=decode(encode(bundle));p=bundle['model'].predict_proba(x)[:,1];q=safe['model'].predict_proba(x)[:,1];np.testing.assert_allclose(p,q,rtol=0,atol=1e-12);np.testing.assert_allclose(bundle['calibrator'].transform(p),safe['calibrator'].transform(q),rtol=0,atol=1e-12);assert reason_codes(bundle['reason_model'],x.iloc[:1])==reason_codes(safe['reason_model'],x.iloc[:1])
@pytest.mark.parametrize('mutate',[lambda d:d|{'format':'unknown'},lambda d:d|{'extra':1},lambda d:d|{'feature_names':d['feature_names'][::-1]},lambda d:d|{'feature_spec_hash':'wrong'},lambda d:d|{'model':d['model']|{'scale':[0]*len(d['feature_names'])}},lambda d:d|{'model':d['model']|{'coef':[1]}}])
def test_invalid_schema(bundle,mutate):
    with pytest.raises(ValueError):decode(json.dumps(mutate(json.loads(encode(bundle)))).encode())
@pytest.mark.parametrize('blob',[b'not JSON',b'{"format":1,"format":2}',b'{"a":NaN}',b'x'*65537,b'\x80\x05.'])
def test_invalid_bytes(blob):
    with pytest.raises(ValueError):decode(blob)
def test_legacy_refused(bundle,tmp_path):
    reg=Registry(tmp_path);v=reg.register('m',bundle,{});idx=json.loads(reg.index.read_text());rec=idx['models']['m']['versions'][0];rec['artefact']='legacy.pkl';reg.index.write_text(json.dumps(idx));(tmp_path/'legacy.pkl').write_bytes(b'not executed')
    with pytest.raises(ValueError):reg.get('m',v)
def test_unsupported_model(bundle):
    with pytest.raises(ValueError):encode(bundle|{'model':object()})
