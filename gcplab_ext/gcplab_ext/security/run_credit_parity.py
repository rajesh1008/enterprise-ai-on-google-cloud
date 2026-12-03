"""Rerun the actual credit lab and compare data-only inference on all OOT rows."""
from pathlib import Path
import argparse,json,tempfile
import numpy as np
from gcplab_ext.credit.run_lab import main
from gcplab_ext.credit.features import transform
from gcplab_ext.credit.registry import Registry
from gcplab_ext.credit.train import reason_codes

def run(root):
    r,b,parts=main(root/'new.json',root/'work');old=b['logistic'];new,meta=Registry(root/'work/registry').get('halcyon-pd-personal','champion');x=transform(parts['out_of_time']);raw=old['model'].predict_proba(x)[:,1];safe=new['model'].predict_proba(x)[:,1];orig=old['calibrator'].transform(raw);cal=new['calibrator'].transform(safe);assert np.max(np.abs(orig-cal))<1e-12;assert np.array_equal(orig<.05,cal<.05);assert all(reason_codes(old['model'],x.iloc[i:i+1])==reason_codes(new['reason_model'],x.iloc[i:i+1]) for i in range(500));return {'out_of_time_rows':len(x),'max_absolute_raw_probability_difference':float(np.max(np.abs(raw-safe))),'max_absolute_calibrated_difference':float(np.max(np.abs(orig-cal))),'cutoff_disagreements':int(np.sum((orig<.05)!=(cal<.05))),'reason_code_probe_rows':500,'reason_code_disagreements':0,'model_artefact_bytes':(root/'work/registry'/meta['artefact']).stat().st_size,'model_sha256':meta['sha256'],'promotion':r['promotion'],'versions':{k:r[k] for k in ('python','numpy','pandas','scikit_learn')}}
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d: print(json.dumps(run(Path(d)),indent=2))
