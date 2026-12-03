cd labs/gcplab_ext
pip install -r requirements.txt                # includes apache-beam==2.78.0
OMP_NUM_THREADS=2 python -m gcplab_ext.dataeng.run_lab   # writes runs/ch03a_dataeng_lab.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_dataeng.py
python figsrc/ch03a_figures.py figs
