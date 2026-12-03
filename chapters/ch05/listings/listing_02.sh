cd labs/gcplab_ext
python -m venv .venv && . .venv/bin/activate
pip install numpy==2.1.3 scikit-learn==1.5.2 pandas==2.2.3 pytest==8.3.3
OMP_NUM_THREADS=2 python -m gcplab_ext.credit.run_lab     # writes runs/ch05a_credit_lab.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_credit.py
