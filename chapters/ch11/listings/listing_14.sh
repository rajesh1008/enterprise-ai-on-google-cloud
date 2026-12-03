cd 04-code/gcplab
set -a; . /path/to/your/gcp.env; set +a     # your project; never commit it
python deploy/memory_bank_lab.py            # 2 banks, scan, injection, erasure, delete
python -m gcplab.memory.state               # offline five-store erasure + stray key
pytest tests/test_ch17.py -q
