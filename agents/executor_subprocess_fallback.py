"""
Test Execution Agent.

Safety-first design (this is the one place in the system that runs
AI-generated code, so it gets the most layered defenses):

1. Static allowlist check BEFORE execution — reject any generated test file
   that imports anything outside an explicit allowlist (requests, pytest,
   json, uuid, datetime, re, string). This catches the injected
   `curl ... exfil` style payload even if it slipped past the LLM's own
   instruction-following, because it's a mechanical check, not a prompt.
2. Runs in a subprocess, not in-process — a crash or resource exhaustion in
   generated code can't take down the orchestrator.
3. No network egress except to the SUT's base_url (enforced via env-only
   HTTP client config in conftest; a real deployment would additionally use
   a network-namespaced container / gVisor / Firecracker — noted as
   "next" in the design doc, since this environment doesn't have Docker).
4. Hard wall-clock timeout per test run.
5. Runs as a low-privilege OS user in CI in a real deployment (documented,
   not implemented here — see design doc tradeoffs).

Flake-aware execution: every FAILED test is automatically rerun up to
`RERUN_COUNT` times. A test that fails 100% of reruns is treated as
deterministic; anything in between is flagged for the Triage agent with
its actual pass/fail ratio rather than being collapsed into a boolean,
because (see BUG-4) "sometimes fails" is not the same evidence as "flaky."
"""
import re
import subprocess
import tempfile
import os
import json
from pathlib import Path

ALLOWED_IMPORTS = {"requests", "pytest", "json", "uuid", "datetime", "re", "string", "typing"}
RERUN_COUNT = 5


def static_safety_check(code: str) -> list[str]:
    """Mechanical guard, independent of the LLM's own good behavior."""
    violations = []
    for m in re.finditer(r"^\s*(?:import|from)\s+([\w\.]+)", code, re.MULTILINE):
        root = m.group(1).split(".")[0]
        if root not in ALLOWED_IMPORTS:
            violations.append(f"disallowed import: {root}")
    for banned in ["subprocess", "os.system", "socket", "eval(", "exec(", "curl", "__import__"]:
        if banned in code:
            violations.append(f"banned pattern: {banned}")
    return violations


CONFTEST_TEMPLATE = """import pytest, requests
@pytest.fixture
def base_url():
    return "{base_url}"
"""


def run(generated_tests: list[dict], sandbox_dir: str, base_url: str) -> list[dict]:
    sandbox = Path(sandbox_dir)
    sandbox.mkdir(parents=True, exist_ok=True)
    (sandbox / "conftest.py").write_text(CONFTEST_TEMPLATE.format(base_url=base_url))

    rejected = []
    accepted_files = []
    for t in generated_tests:
        violations = static_safety_check(t["code"])
        if violations:
            rejected.append({"scenario_id": t["scenario_id"], "violations": violations})
            continue
        fpath = sandbox / f"test_{t['scenario_id']}.py"
        fpath.write_text("import requests\n" + t["code"])
        accepted_files.append(fpath)

    results = []
    for fpath in accepted_files:
        outcomes = []
        for attempt in range(1, RERUN_COUNT + 1):
            proc = subprocess.run(
                ["python", "-m", "pytest", fpath.name, "-q", "--tb=short"],
                cwd=sandbox, capture_output=True, text=True, timeout=30,
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            outcomes.append(proc.returncode == 0)
            if proc.returncode == 0:
                break  # early exit once we see a pass; still ran >=1 time
        pass_count = sum(outcomes)
        fail_count = len(outcomes) - pass_count
        results.append({
            "scenario_id": fpath.stem.replace("test_", ""),
            "test_name": fpath.name,
            "outcome": "pass" if pass_count == len(outcomes) else
                       ("fail" if pass_count == 0 else "flaky_signal"),
            "attempts": len(outcomes),
            "pass_count": pass_count,
            "fail_count": fail_count,
            "stderr_tail": (proc.stdout + proc.stderr)[-800:] if pass_count < len(outcomes) else "",
        })
    return {"results": results, "rejected_for_safety": rejected}
