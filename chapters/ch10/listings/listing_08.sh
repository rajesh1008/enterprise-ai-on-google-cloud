cd 04-code/gcplab
python -m gcplab.handoff.extract --modes prompt_only json_mode schema --repeats 2
python -m gcplab.handoff.free_text          # the note that mentions the need
python -m gcplab.handoff.failure_injection  # the rename, three consumers
python -m gcplab.handoff.adk_flow           # the boundary inside ADK
pytest tests/test_ch14.py -q
