cd 04-code/gcplab
python -m gcplab.promptops.repo_check            # structural + inventory
python -m gcplab.promptops.gate baseline prompts/noc_type.yaml
python -m gcplab.promptops.gate check prompts/candidates/noc_type@1.1.0.yaml
python -m gcplab.promptops.gate check prompts/candidates/noc_type@1.2.0.yaml
python -m gcplab.promptops.drift                 # needs Agent Platform; deletes what it creates
pytest tests/test_ch15.py -q
