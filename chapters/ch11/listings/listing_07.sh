cd 04-code/gcplab
set -a; . /path/to/your/gcp.env; set +a     # your project; never commit it
export GCPLAB_MODEL=gemini-3.1-flash-lite
python deploy/four_agents_runtime.py        # creates 4 runtimes, queries, deletes
python deploy/revisions_traffic_lab.py      # r1 -> r2, 50/50 split, rollback, delete
python deploy/s03_fix_runtime.py            # instruction 1.1 on the same 8 letters
python -m gcplab.runtime.run_offline        # cost table and placement check
pytest tests/test_ch16.py -q
