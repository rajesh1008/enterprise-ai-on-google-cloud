"""Run every offline experiment for Chapter 27A and write runs/ch27a_agentsys_lab.json.

    PYTHONPATH=. python -m gcplab_ext.agentsys.run_lab

Standard library plus jsonschema (already in requirements.txt). No network, no
model, no Google Cloud project. Deterministic: two runs give identical files.
"""
from __future__ import annotations
import json
import pathlib
import platform
import sys
from . import dualwrite, concurrency, retries, saga, eventsourcing, contracts, hierarchy, durable


def main(out_dir: str = "runs"):
    result = {
        "chapter": "27A",
        "generated_on": "2026-12-01",
        "python": platform.python_version(),
        "note": "Synthetic. Every rate in 'parameters' or 'rates' is an assumption; every count is measured "
                "from the code. No model, network or Google Cloud service is used.",
        "E1_dual_write": dualwrite.run(),
        "E2_concurrency": concurrency.run(),
        "E3_retries": retries.run(),
        "E4_saga": saga.run(),
        "E5_event_sourcing": eventsourcing.run(),
        "E6_contracts": contracts.run(),
        "E7_hierarchy": hierarchy.run(),
        "E8_durable": durable.run(),
    }
    p = pathlib.Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    f = p / "ch27a_agentsys_lab.json"
    f.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    print(f"wrote {f}")
    return result


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
