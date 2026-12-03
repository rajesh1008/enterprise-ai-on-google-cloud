cd labs/gcplab_ext
pip install -r requirements.txt                       # no new dependencies for this chapter
OMP_NUM_THREADS=2 python -m gcplab_ext.kg.run_lab     # writes runs/ch21a_kg_lab.json and runs/ch21a_evidence_CL06.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_kg.py
python figsrc/ch21a_figures.py figs
