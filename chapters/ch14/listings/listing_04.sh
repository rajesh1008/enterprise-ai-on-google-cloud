cd 04-code/gcplab
set -a; . /path/to/your/gcp.env; set +a       # your project; never commit it
python -m gcplab.hitl.run_lab proposals       # 52 real proposals + 8 canaries -> 60-item queue
python -m gcplab.hitl.run_lab reviewers       # Gemini reviewer, three screens
python -m gcplab.hitl.run_lab claude          # needs ANTHROPIC_API_KEY
python -m gcplab.hitl.run_lab adk             # ADK confirmation: pause, reject, confirm
python -m gcplab.hitl.run_lab monitor         # rules AB-1..AB-6 on synthetic logs
python -m gcplab.hitl.run_lab sla             # queue service levels by staffing
pytest tests/test_ch18.py -q
