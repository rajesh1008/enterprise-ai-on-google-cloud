"""Chapter 27A static artefacts: parse and check invariants. Nothing is deployed."""
import pathlib
import py_compile
import yaml

G = pathlib.Path(__file__).resolve().parents[1] / "gcp" / "agentsys"


def _steps(block):
    return [(list(s)[0], list(s.values())[0]) for s in block]


def test_workflow_saga_invariants():
    wf = yaml.safe_load((G / "remediation_saga.workflows.yaml").read_text())
    main = _steps(wf["main"]["steps"])
    names = [n for n, _ in main]
    fwd = dict(main)["forward"]["try"]["steps"]
    fwd_names = [list(s)[0] for s in fwd]
    # approval happens inside the compensatable block; the pivot comes after it
    assert "await_approval" in fwd_names and names.index("send_letter") > names.index("forward")
    # after the pivot, only retriable calls
    after = names[names.index("send_letter") + 1:]
    for n in after:
        step = dict(main)[n]
        assert "return" in step or step.get("call") == "mutate_until_done"
    # every mutating call carries a key derived from case and step
    text = (G / "remediation_saga.workflows.yaml").read_text()
    assert "headers: {Idempotency-Key: '${key}'}" in text and text.count("key: '${case + \":") >= 10
    # every compensatable forward step has a compensation
    comp = wf["compensate_all"]["steps"]
    comp_names = {list(s)[0] for s in comp}
    assert {"cra", "hold", "plan"} <= comp_names


def test_static_python_compiles():
    for f in ("outbox_relay.py", "consumer_exactly_once.py", "adk_remediation.py", "a2a_on_agent_runtime.py"):
        py_compile.compile(str(G / f), doraise=True)
