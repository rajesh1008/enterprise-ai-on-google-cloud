cd labs/gcplab_ext
pip install -r requirements.txt                              # core: no new dependencies
python -m gcplab_ext.agentsys.run_lab                        # E1-E8; writes runs/ch27a_agentsys_lab.json
python -m pytest -q tests/test_agentsys.py tests/test_agentsys_static.py
python figsrc/ch27a_figures.py figs

# protocol arms, in a separate environment
python -m venv .venv-agentsys && . .venv-agentsys/bin/activate
pip install -r requirements-agentsys.txt                    # mcp, a2a-sdk, langgraph, google-adk, pinned
python -m gcplab_ext.agentsys.arms.run_arms                  # writes runs/ch27a_protocol_arms.json
python -m pytest -q tests/test_agentsys_arms.py
