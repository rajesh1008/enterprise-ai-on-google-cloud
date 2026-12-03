cd labs/gcplab_ext
pip install -r requirements.txt                        # no new dependencies for this chapter
OMP_NUM_THREADS=2 python -m gcplab_ext.ctx.run_lab     # writes runs/ch17a_context_lab.json and runs/ch17a_manifest_example.json
OMP_NUM_THREADS=2 python -m pytest -q tests/test_ctx.py
python figsrc/ch17a_figures.py figs
