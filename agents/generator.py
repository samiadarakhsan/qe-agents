"""
Test Generation Agent.

Design choice: this agent also has no execution access — it only emits
text (test code as a string) which the orchestrator writes to disk in a
sandboxed directory. The agent never calls subprocess/exec itself. This
keeps "can this component run arbitrary code" scoped to exactly one place
in the system (the Executor's sandbox), which is the thing you actually
want to lock down and audit, rather than spread across every LLM call.

Favors maintainability over volume: one parametrized test per scenario
using a shared `client` fixture (conftest.py), not copy-pasted requests
calls. Negative/boundary scenarios get explicit, named assertions instead
of a generic "assert response.ok" so failures are diagnosable from the
test name alone.
"""
import json
from anthropic import Anthropic
from agents._llm_utils import extract_text, parse_json_response

client_llm = Anthropic()

SYSTEM_PROMPT = """You are a senior QE engineer writing pytest tests against \
a running FastAPI service at BASE_URL (available as the `base_url` fixture). \
Use the `requests` library. Conventions:
- One test function per scenario, named test_<scenario_id>_<short_desc>.
- Use precise assertions (check status code AND relevant body fields), never \
  bare `assert response.ok`.
- For boundary/negative scenarios, assert the SPECIFIC expected failure mode, \
  not just "it errors."
- No sleep()-based waits. No hidden global state between tests.
- Do not import subprocess, os.system, socket, or perform any filesystem or \
  network access other than calling the API under test via `requests`.
Return ONLY a JSON list of {"scenario_id": str, "code": str} objects — the \
`code` field is a complete, syntactically valid standalone test function \
(plus any needed imports at file scope, repeated per item, dedup happens \
downstream). No prose, no markdown fences."""


def generate(test_plan: dict) -> list[dict]:
    ambiguity_note = ""
    if test_plan.get("ambiguities"):
        ambiguity_note = (
            "\n\nResolved ambiguities (human-approved assumed defaults -- treat "
            "each 'assumed_default' below as the CORRECT, intended behavior when "
            "writing assertions for any scenario it applies to, rather than "
            "asserting whatever a permissive/happy-path guess would accept):\n"
            f"{json.dumps(test_plan['ambiguities'], indent=2)}"
        )
    user_msg = (
        "Test plan scenarios:\n"
        f"{json.dumps(test_plan['scenarios'], indent=2)}"
        f"{ambiguity_note}\n\n"
        "Generate pytest test code for each scenario."
    )
    resp = client_llm.messages.create(
        model="claude-sonnet-5",
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    if resp.stop_reason == "max_tokens":
        raise ValueError(
            "Generator response was truncated at the max_tokens limit before "
            "completing valid JSON -- raise max_tokens further or shrink the "
            "test plan's scenario count."
        )
    text = extract_text(resp).strip()
    return parse_json_response(text, "Generator")
