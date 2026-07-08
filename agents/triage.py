"""
Defect Triage Agent.

Deliberately hybrid, not pure-LLM:
- real_vs_flaky classification starts from a DETERMINISTIC rule
  (pass_count/attempts ratio) because that's a fact, not a judgment call —
  see design doc on why BUG-4 breaks a naive "run once, if red it's flaky
  vs real 50/50" heuristic. Only the *borderline* band (neither clearly
  deterministic-fail nor clearly deterministic-pass) is escalated to the
  LLM for judgment, with the evidence attached.
- Clustering of failures uses a cheap text-similarity heuristic first
  (normalized error signature) before ever calling the LLM, so triage
  cost scales with distinct failure types, not raw failure count — matters
  a lot once a real regression causes 40 tests to fail for one root cause.
- Root cause hint is extracted mechanically from the traceback (last
  in-SUT frame, i.e. file:function inside app/), then handed to the LLM
  only to phrase the human-readable explanation, not to invent the frame.
"""
import json
import re
from collections import defaultdict
from anthropic import Anthropic
from agents._llm_utils import extract_text, parse_json_response

client = Anthropic()

SYSTEM_PROMPT = """You are a senior QE engineer doing defect triage. You are \
given, per cluster of similar failures: the scenario descriptions, pass/fail \
counts across reruns, and the extracted root-cause frame (file:function). \
Decide severity (low/medium/high/critical) and priority (P0-P3) based on \
user impact and blast radius, not just "it's a test failure." Write a title \
an engineer could triage from without opening the code, and a one-line \
likely-root-cause explanation grounded ONLY in the evidence given (do not \
invent behavior you weren't shown). Return ONLY a JSON list of \
{cluster_id, title, severity, priority, likely_root_cause, suggested_owner_hint}."""


def _error_signature(stderr_tail: str) -> str:
    """Cheap clustering key: strip volatile bits (line numbers, ids, timestamps)."""
    sig = re.sub(r"\b\d+\b", "#", stderr_tail)
    sig = re.sub(r"line \d+", "line #", sig)
    return sig[-300:]


def _extract_root_frame(stderr_tail: str) -> str:
    frames = re.findall(r'File "([^"]+app/[^"]+)", line (\d+), in (\w+)', stderr_tail)
    if frames:
        f, line, fn = frames[-1]
        return f"{f}:{line} in {fn}()"
    return "unknown (no in-SUT frame captured)"


def classify_real_vs_flaky(result: dict) -> tuple[str, float]:
    ratio = result["fail_count"] / max(result["attempts"], 1)
    if ratio >= 0.9:
        return "real_bug", 0.95
    if ratio <= 0.15:
        return "flaky", 0.6          # low confidence on purpose — see BUG-4 note
    return "needs_human_review", 0.4  # borderline band, escalate rather than guess


def triage(run_results: list[dict]) -> dict:
    failing = [r for r in run_results if r["fail_count"] > 0]
    clusters = defaultdict(list)
    for r in failing:
        clusters[_error_signature(r.get("stderr_tail", ""))].append(r)

    cluster_payload = []
    prelim = {}
    for i, (sig, members) in enumerate(clusters.items()):
        cid = f"cluster-{i+1}"
        classification, confidence = classify_real_vs_flaky(members[0])
        root_frame = _extract_root_frame(members[0].get("stderr_tail", ""))
        prelim[cid] = {
            "classification": classification,
            "confidence": confidence,
            "scenario_ids": [m["scenario_id"] for m in members],
            "root_frame": root_frame,
            "evidence": [f"{m['test_name']}: {m['pass_count']}/{m['attempts']} passed" for m in members],
        }
        cluster_payload.append({
            "cluster_id": cid,
            "scenario_ids": prelim[cid]["scenario_ids"],
            "classification": classification,
            "root_frame": root_frame,
            "evidence": prelim[cid]["evidence"],
        })

    if not cluster_payload:
        return {"defects": []}

    resp = client.messages.create(
        model="claude-sonnet-5",
        max_tokens=6000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": json.dumps(cluster_payload, indent=2)}],
    )
    text = extract_text(resp).strip()
    llm_out = parse_json_response(text, "Triage")

    defects = []
    for item in llm_out:
        cid = item["cluster_id"]
        defects.append({
            **item,
            "scenario_ids": prelim[cid]["scenario_ids"],
            "classification": prelim[cid]["classification"],
            "confidence": prelim[cid]["confidence"],
            "evidence": prelim[cid]["evidence"],
        })
    return {"defects": defects}
