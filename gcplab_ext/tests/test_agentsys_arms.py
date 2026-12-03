"""Chapter 27A protocol arms: skipped unless requirements-agentsys.txt is installed."""
import asyncio
import pytest

pytest.importorskip("mcp")
pytest.importorskip("a2a")
pytest.importorskip("langgraph")
pytest.importorskip("google.adk")
from gcplab_ext.agentsys.arms import run_arms  # noqa: E402


def test_mcp_schema_catches_shape_but_not_semantics_or_duplicates():
    r = asyncio.run(run_arms.mcp_arm())
    d = r["defects"]
    assert r["protocol_version_negotiated"] == "2026-07-28"
    assert d["wrong_type"]["rejected_by_sdk_validation"] == d["wrong_type"]["injected"]
    assert d["foreign_account"]["rejected_by_server_semantics"] == d["foreign_account"]["injected"]
    assert d["duplicate_action"]["accepted"] == d["duplicate_action"]["injected"]
    assert r["same_key_twice"] == ["applied", "replayed"]
    assert r["undeclared_argument_accepted"] is True
    assert r["clean"]["rejected"] == 0


def test_a2a_message_id_dedupe_is_the_executors_job():
    r = run_arms.a2a_arm()
    assert r["executor_without_dedupe"]["amendments_held_by_partner"] == 2
    assert r["executor_dedupes_on_message_id"]["amendments_held_by_partner"] == 1
    assert r["executor_dedupes_on_message_id"]["unsupported_version_error"] == -32009


def test_langgraph_and_adk_rerun_nodes():
    lg = run_arms.langgraph_arm()
    assert lg["unkeyed_refund"]["refund_effects"] == 2 and lg["keyed_refund"]["refund_effects"] == 1
    adk = run_arms.adk_arm()
    assert adk["unkeyed_link"]["write_effects"] == 3 and adk["keyed_link"]["write_effects"] == 1
