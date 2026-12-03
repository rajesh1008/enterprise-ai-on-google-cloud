#!/usr/bin/env python3
"""Run the verified companion tests for Chapter 30: Architecture Anti-Patterns, Professional Mastery and Future Directions."""
import subprocess, sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTS = ['halcyon_enterprise_platform/test_halcyon_e2e.py', 'gcplab_ext/tests/test_platform_assurance.py']

def main() -> int:
    cmd = [sys.executable, "-m", "pytest", "-q", *[str(REPO_ROOT / t) for t in TESTS]]
    env = dict(**__import__("os").environ)
    env["PYTHONPATH"] = f"{REPO_ROOT / 'gcplab_ext'}:{REPO_ROOT}"
    return subprocess.call(cmd, cwd=str(REPO_ROOT), env=env)

if __name__ == "__main__":
    raise SystemExit(main())
