"""A file-backed model registry with stages and promotion gates.

It mirrors the shape of Model Registry on Gemini Enterprise Agent Platform (model ->
versions -> aliases) closely enough to teach the control, without needing a project.
A version moves candidate -> validated -> champion only through `promote`, which
evaluates written gates and records who signed. Nothing is ever overwritten.
"""
from __future__ import annotations
import hashlib
import json
import re
from .safe_format import encode, decode, MAX_BYTES
import time
from pathlib import Path

GATES = {
    "oot_auc_min": 0.70,          # discrimination floor on out-of-time data
    "oot_ece_max": 0.010,         # calibration ceiling (absolute PD points)
    "air_min": 0.80,              # adverse impact ratio floor (four-fifths heuristic)
    "score_psi_max": 0.10,        # dev -> out-of-time score stability
    "skew_check": "pass",         # training/serving parity on a fixed probe set
    "validator_signoff": True,    # independent model validation (second line)
}


class Registry:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "registry.json"
        if not self.index.exists():
            self.index.write_text(json.dumps({"models": {}}, indent=2))

    def _load(self):
        return json.loads(self.index.read_text())

    def _save(self, d):
        self.index.write_text(json.dumps(d, indent=2, sort_keys=True))

    def register(self, name: str, artefact, metadata: dict) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", name):
            raise ValueError("invalid registry name")
        blob = encode(artefact)
        digest = hashlib.sha256(blob).hexdigest()
        d = self._load()
        versions = d["models"].setdefault(name, {"versions": [], "aliases": {}})["versions"]
        version = f"v{len(versions) + 1}"
        path = self.root / f"{name}-{version}-{digest[:12]}.json"
        with path.open("xb") as f:
            f.write(blob)
        versions.append({"version": version, "artefact": path.name, "sha256": digest,
                         "stage": "candidate", "metadata": metadata, "history": [
                             {"event": "registered", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]})
        self._save(d)
        return version

    def get(self, name: str, ref: str):
        d = self._load()["models"][name]
        version = d["aliases"].get(ref, ref)
        v = next(x for x in d["versions"] if x["version"] == version)
        filename = v["artefact"]
        expected = f"{name}-{version}-{v['sha256'][:12]}.json"
        if filename != expected or Path(filename).name != filename or not filename.endswith(".json"):
            raise ValueError("legacy or unexpected artefact refused; retrain or export from trusted training environment")
        path = self.root / filename
        if path.is_symlink(): raise ValueError("symlink refused")
        with path.open("rb") as f:
            blob = f.read(MAX_BYTES + 1)
        if hashlib.sha256(blob).hexdigest() != v["sha256"]:
            raise RuntimeError(f"artefact hash mismatch for {name}:{version}")
        return decode(blob), v

    def evaluate_gates(self, evidence: dict) -> list[str]:
        failures = []
        if evidence["oot_auc"] < GATES["oot_auc_min"]:
            failures.append(f"oot_auc {evidence['oot_auc']} < {GATES['oot_auc_min']}")
        if evidence["oot_ece"] > GATES["oot_ece_max"]:
            failures.append(f"oot_ece {evidence['oot_ece']} > {GATES['oot_ece_max']}")
        if evidence["air"] < GATES["air_min"]:
            failures.append(f"adverse impact ratio {evidence['air']} < {GATES['air_min']}")
        if evidence["score_psi"] > GATES["score_psi_max"]:
            failures.append(f"score PSI {evidence['score_psi']} > {GATES['score_psi_max']}")
        if evidence["skew_check"] != GATES["skew_check"]:
            failures.append("training/serving skew check failed")
        if not evidence.get("validator_signoff"):
            failures.append("no independent validation sign-off")
        return failures

    def promote(self, name: str, version: str, to_stage: str, evidence: dict, signed_by: str) -> dict:
        d = self._load()
        m = d["models"][name]
        v = next(x for x in m["versions"] if x["version"] == version)
        failures = self.evaluate_gates(evidence) if to_stage == "champion" else []
        event = {"event": f"promote:{to_stage}", "signed_by": signed_by, "evidence": evidence,
                 "failures": failures, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        v["history"].append(event)
        if not failures:
            v["stage"] = to_stage
            if to_stage == "champion":
                prev = m["aliases"].get("champion")
                if prev:
                    m["aliases"]["previous-champion"] = prev
                m["aliases"]["champion"] = version
        self._save(d)
        return {"promoted": not failures, "failures": failures}
