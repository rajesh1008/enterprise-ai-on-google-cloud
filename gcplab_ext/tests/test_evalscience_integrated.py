import json, shutil
from pathlib import Path
import pytest
from gcplab_ext.evalscience.integrated import *
ROOT=Path(__file__).resolve().parents[1]/'fixtures/evalscience'
CASES,LABELS=load(ROOT)
@pytest.mark.parametrize('c',CASES,ids=[c['id'] for c in CASES])
def test_contract(c):assert ADAPTERS[c['domain']](c)==LABELS[c['id']]
@pytest.mark.parametrize('key',['cases','labels'])
def test_freeze(tmp_path,key):
    for k in HASHES:shutil.copy(ROOT/f'integrated_v1_{k}.json',tmp_path)
    p=tmp_path/f'integrated_v1_{key}.json';p.write_bytes(p.read_bytes()+b' ')
    with pytest.raises(ValueError,match='frozen'):load(tmp_path)
def pair_fixture():return [('a','k1','i1',0,1),('a','k1','i2',0,1),('a','k2','i3',1,0),('b','k3','i4',0,1),('b','k4','i5',1,1)]
def test_cluster_weighting():
    r=stratified_clusters(pair_fixture(),{'a':.5,'b':.5});assert r['delta']==.25 and r['clusters']=={'a':2,'b':2}
def test_repeat_cluster_not_independent():
    p=pair_fixture();r=stratified_clusters(p,{'a':.5,'b':.5});p.append(('a','k1','i6',0,1));assert stratified_clusters(p,{'a':.5,'b':.5})==r
@pytest.mark.parametrize('rows',[[],[('a','k','i',0,1)],[('a','k','i',0,1),('a','j','i',1,0)],[('a','k','i',0,1),('b','k','j',1,0)]])
def test_cluster_invalid(rows):
    with pytest.raises(ValueError):stratified_clusters(rows,{'a':.5,'b':.5})
def test_zero_variance_inconclusive():assert stratified_clusters([('a','x','i',1,1),('a','y','j',1,1)],{'a':1})['decision'].startswith('INCONCLUSIVE')
def test_delay():assert delay_bounds([1,0,None])=={'n':3,'known':2,'coverage':2/3,'lower':1/3,'upper':2/3,'complete_case':.5}
def test_delay_all_unknown():assert delay_bounds([None])['complete_case'] is None
@pytest.mark.parametrize('out,severe,expected',[([1]*99+[0],True,'ROLLBACK'),([1]*80+[None]*20,False,'HOLD_LABELS'),([1]*86+[0]*4+[None]*10,False,'HOLD_QUALITY'),([1]*100,False,'ELIGIBLE_FOR_REVIEW')])
def test_canary(out,severe,expected):assert decision(out,severe,.97)['action']==expected
def test_demo():
    a=demo(ROOT);b=demo(ROOT);assert a==b and a['contracts_passed']==12 and a['judge_flips']==4 and a['cluster_method_fixture']['noninferior'] and not a['cluster_method_fixture']['equivalent']
