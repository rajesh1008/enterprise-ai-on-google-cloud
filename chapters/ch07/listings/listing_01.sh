cd labs/gcplab_ext
OMP_NUM_THREADS=2 python -m gcplab_ext.serving.run_lab    # writes runs/ch05c_serving_lab.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_serving.py
python figsrc/ch05c_figures.py figs
