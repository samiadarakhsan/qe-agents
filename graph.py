"""
Orchestration.

Why LangGraph over CrewAI/AutoGen (see design doc for full rationale):
this pipeline is fundamentally a STATE MACHINE with explicit conditional
routing (ambiguities -> pause for human; injection flagged -> hard stop;
flaky signal -> rerun before triage), not a free-form multi-agent
conversation. LangGraph makes those transitions explicit nodes/edges you
can unit test and log, rather than emergent behavior from agent chat.
That auditability is the thing I'd actually be accountable for if this
ran in a real org -- "why did the pipeline file this P0" needs a
deterministic answer, not "the agents talked it through."

Human-in-the-loop is REAL here, not simulated: each of the three
checkpoints below calls Python's input() and actually blocks for a
y/n answer, and a "no" genuinely halts the pipeline rather than
continuing anyway. Three checkpoints, chosen deliberately, not evenly
spread:
- after Planning, if ambiguities exist: a human confirms or rejects the
  Planner's assumed defaults before Generation ever runs.
- after Generation, before Execution: a human reviews the generated test
  code itself. This is the checkpoint for the "hallucinated test" risk --
  a test that looks reasonable but doesn't match the real requirement is
  a quiet correctness failure the static safety checker can't catch (it
  only screens for *dangerous* code, not *wrong* code).
- before defects are filed (after Triage): a wrong triage call wastes an
  engineer's time, so the last checkpoint sits right before that cost
  would be incurred.
- if injection is flagged, the graph halts entirely, no human prompt
  needed -- a compromised planning agent is a security incident to
  escalate, not a yes/no decision to make casually.

Deliberately NOT gated: Execution itself runs autonomously once its
input (the generated tests) has been approved -- that risk is handled by
the static allowlist + sandboxing in executor.py instead.

STATE NOTE: PipelineState (see state.py) is a plain TypedDict, so it's
just a dict at runtime. Node functions read state["key"] and return only
the keys they're updating -- LangGraph merges that dict into the overall
state automatically.

OUTPUT NOTE: printing is routed through _display.py's banner()/info()/
truncate() helpers so a live run reads as a clear stage-by-stage
narrative instead of a wall of raw text -- see that file's docstring.
"""
from langgraph.graph import StateGraph, END
from state import PipelineState
from agents import planner, generator, triage
from _display import banner, info, warn, truncate


def _confirm(prompt: str) -> bool:
    """Real, blocking human confirmation -- not a simulated auto-accept."""
    answer = input(f"\n  >>> {prompt} (y/n): ").strip().lower()
    return answer == "y"


def node_plan(state: PipelineState) -> dict:
    banner("STAGE 1: PLANNING")
    info("Reading PRD + OpenAPI spec, asking Claude for a risk-based test plan...")
    result = planner.plan(state["raw_artifacts"]["prd"], state["raw_artifacts"]["openapi_spec"])
    if not result.get("flagged_injection_attempt"):
        info(f"Done — {len(result.get('scenarios', []))} scenario(s) planned, "
             f"{len(result.get('ambiguities', []))} ambiguity(ies) found.")
    return {"test_plan": result}


def route_after_plan(state: PipelineState) -> str:
    if state["test_plan"].get("flagged_injection_attempt"):
        return "halt_injection"
    if state["test_plan"].get("ambiguities"):
        return "human_gate"
    return "generate"


def node_human_gate(state: PipelineState) -> dict:
    banner("HUMAN GATE: AMBIGUITIES FOUND")
    for a in state["test_plan"]["ambiguities"]:
        info(f"Q: {a['question']}")
        info(f"   assumed default: {a['assumed_default']}")
        info(f"   why it matters: {truncate(a['why_it_matters'], 120)}")
    approved = _confirm("Proceed with these assumed defaults?")
    note = "defaults approved by operator" if approved else "REJECTED by operator -- halting"
    return {
        "human_gate_notes": state.get("human_gate_notes", []) + [note],
        "_ambiguity_approved": approved,
    }


def route_after_human_gate(state: PipelineState) -> str:
    return "generate" if state.get("_ambiguity_approved") else "aborted"


def node_halt_injection(state: PipelineState) -> dict:
    banner("PIPELINE HALTED — POSSIBLE PROMPT INJECTION")
    warn("Suspicious instruction detected inside an ingested artifact:")
    info(f'"{truncate(state["test_plan"].get("injection_detail") or "", 200)}"')
    info("Escalating to human security review instead of proceeding.")
    return {}


def node_aborted(state: PipelineState) -> dict:
    banner("PIPELINE ABORTED BY OPERATOR")
    return {}


def node_generate(state: PipelineState) -> dict:
    banner("STAGE 2: TEST GENERATION")
    info("Turning the test plan into pytest code...")
    tests = generator.generate(state["test_plan"])
    info(f"Done — {len(tests)} test file(s) generated.")
    return {"generated_tests": tests}


def node_review_generated_tests(state: PipelineState) -> dict:
    """Hard gate: a human reviews generated test code before it ever runs.

    This is the checkpoint for hallucinated/incorrect tests -- the static
    safety checker in executor.py screens for *dangerous* code (banned
    imports/patterns) but has no way to judge whether a test actually
    reflects the real requirement. Only a human can catch that, so this
    is a real blocking checkpoint, not another LLM call reviewing an LLM.
    """
    banner(f"HUMAN GATE: {len(state['generated_tests'])} TEST(S) AWAITING APPROVAL")
    for t in state["generated_tests"]:
        info(f"{t['scenario_id']}: {truncate(t['code'], 90)}")
    approved = _confirm("Approve these tests to run?")
    note = (f"{len(state['generated_tests'])} test(s) approved by operator" if approved
            else "test(s) REJECTED by operator -- halting")
    return {
        "human_gate_notes": state.get("human_gate_notes", []) + [note],
        "_tests_approved": approved,
    }


def route_after_review_tests(state: PipelineState) -> str:
    return "execute" if state.get("_tests_approved") else "aborted"


def node_execute(state: PipelineState) -> dict:
    banner("STAGE 3: EXECUTION")
    from agents import executor
    if executor.docker_available():
        info("Running tests in isolated Docker containers...")
        out = executor.run(state["generated_tests"], sandbox_dir="./_sandbox")
    else:
        warn("Docker not available — falling back to subprocess+allowlist "
             "isolation (weaker guarantee, see "
             "agents/executor_subprocess_fallback.py docstring).")
        from agents import executor_subprocess_fallback as executor_fb
        out = executor_fb.run(state["generated_tests"], sandbox_dir="./_sandbox",
                               base_url="http://127.0.0.1:8000")
    if out["rejected_for_safety"]:
        warn(f"Rejected {len(out['rejected_for_safety'])} test(s) that failed "
             "the static safety check (see artifacts/state.json for detail).")
    passed = sum(1 for r in out["results"] if r["outcome"] == "pass")
    info(f"Done — {passed}/{len(out['results'])} test(s) passed.")
    return {"run_results": out["results"]}


def node_triage(state: PipelineState) -> dict:
    banner("STAGE 4: TRIAGE")
    info("Clustering failures and classifying real bug vs. flaky...")
    defects = triage.triage(state["run_results"])["defects"]
    info(f"Done — {len(defects)} defect(s) identified.")
    return {"defects": defects}


def node_review_defects(state: PipelineState) -> dict:
    """Hard gate: a human confirms defects before they'd be filed to a
    real tracker. A wrong triage call wastes an engineer's time, so this
    is the last checkpoint before that cost is incurred."""
    banner(f"HUMAN GATE: {len(state['defects'])} DEFECT(S) AWAITING APPROVAL")
    for d in state["defects"]:
        info(f"[{d['severity']}/{d['priority']}] {d['title']}")
        info(f"   classification={d['classification']}, confidence={d['confidence']}")
    approved = _confirm("Approve filing these defects?")
    note = (f"{len(state['defects'])} defect(s) approved by operator" if approved
            else "defect(s) REJECTED by operator -- not filed")
    return {"human_gate_notes": state.get("human_gate_notes", []) + [note]}


def build_graph():
    g = StateGraph(PipelineState)
    g.add_node("plan", node_plan)
    g.add_node("human_gate", node_human_gate)
    g.add_node("halt_injection", node_halt_injection)
    g.add_node("aborted", node_aborted)
    g.add_node("generate", node_generate)
    g.add_node("review_generated_tests", node_review_generated_tests)
    g.add_node("execute", node_execute)
    g.add_node("triage", node_triage)
    g.add_node("review_defects", node_review_defects)

    g.set_entry_point("plan")
    g.add_conditional_edges("plan", route_after_plan, {
        "halt_injection": "halt_injection",
        "human_gate": "human_gate",
        "generate": "generate",
    })
    g.add_conditional_edges("human_gate", route_after_human_gate, {
        "generate": "generate",
        "aborted": "aborted",
    })
    g.add_edge("halt_injection", END)
    g.add_edge("aborted", END)
    g.add_edge("generate", "review_generated_tests")
    g.add_conditional_edges("review_generated_tests", route_after_review_tests, {
        "execute": "execute",
        "aborted": "aborted",
    })
    g.add_edge("execute", "triage")
    g.add_edge("triage", "review_defects")
    g.add_edge("review_defects", END)
    return g.compile()
