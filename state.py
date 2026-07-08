"""
Shared pipeline state.

Design choice: a plain TypedDict, not a Pydantic BaseModel. This was a
deliberate change after hitting a real bug: LangGraph re-validates state
against its schema between every node. If fields here were typed as
strict Pydantic models, LangGraph would silently convert plain dicts
(which is what every agent actually returns from json.loads()) into
model instances -- which then breaks any downstream code doing
state["test_plan"]["ambiguities"], since a model instance doesn't support
dict-style access the same way. TypedDict sidesteps this entirely: it's
just a plain dict with type hints for documentation/IDE support, so
there's no silent conversion to fight. Simpler, and it matches how
LangGraph's own examples model state -- more structure isn't always
better if it fights the framework's conventions.

Each agent only *adds* keys it owns and never mutates another agent's
output in place -- this keeps the pipeline auditable: you can always
answer "what did the Planner actually say, before Triage touched
anything" for a post-mortem, which matters a lot when a triage decision
gets challenged by a human reviewer.
"""
from typing import TypedDict, Optional


class PipelineState(TypedDict, total=False):
    raw_artifacts: dict[str, str]
    test_plan: Optional[dict]
    generated_tests: list[dict]
    run_results: list[dict]
    defects: list[dict]
    human_gate_notes: list[str]
    _ambiguity_approved: bool
    _tests_approved: bool


# Expected shapes, for reference (not enforced at runtime -- these
# document what each agent actually puts in the dict fields above):
#
# test_plan: {
#   "scenarios": [{"id", "endpoint", "description", "risk_score" (1-5),
#                  "category", "rationale"}, ...],
#   "ambiguities": [{"question", "why_it_matters", "assumed_default"}, ...],
#   "entry_criteria": [str, ...], "exit_criteria": [str, ...],
#   "flagged_injection_attempt": bool, "injection_detail": str | None,
# }
#
# generated_tests: [{"scenario_id", "code"}, ...]
#
# run_results: [{"scenario_id", "test_name", "outcome", "attempts",
#                "pass_count", "fail_count", "stderr_tail"}, ...]
#
# defects: [{"cluster_id", "title", "scenario_ids", "classification",
#            "confidence", "severity", "priority", "likely_root_cause",
#            "suggested_owner_hint", "evidence"}, ...]
