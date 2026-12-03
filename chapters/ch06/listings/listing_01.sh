cd labs/gcplab_ext
OMP_NUM_THREADS=2 python -m gcplab_ext.adapt.compare    # writes runs/ch05b_adapt_compare.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_adapt.py
