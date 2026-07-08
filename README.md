# QE Agents — Test Planning → Generation → Execution → Triage

This is an agentic QE pipeline: give it a PRD and an OpenAPI spec, and it
plans test scenarios, writes the tests, runs them in a sandbox, and triages
the failures into defects — with a human checking in at the points where
getting it wrong actually costs something.

I kept the scope narrow on purpose. One small FastAPI app, one pytest
suite. Instead of trying to support multiple frameworks I went deep on
getting the orchestration, the sandboxing, and the evaluation right —
the full reasoning for that call is in `DESIGN.md`.

## Running it

```bash
pip install langgraph anthropic requests
export ANTHROPIC_API_KEY=sk-...

# needs Docker running locally
python main.py

# then score that run against the labeled ground-truth bugs
python eval/run_eval.py artifacts/state.json eval/scenario_bug_map.json
```

First run builds two Docker images (the app under test, and the sandboxed
test runner) plus an isolated internal network, starts the app, waits for
it to come up, runs the full pipeline, then tears everything down. Neither
container can reach the public internet.

No Docker? Start the app yourself first —

```bash
uvicorn app.sut:app --port 8000
```

(needs `pip install fastapi uvicorn "pydantic[email]"`) — and `main.py`
will fall back to running tests in a subprocess with the same static
allowlist check instead of a container. It's a weaker guarantee and it
tells you so when it happens.

## What actually happens when you run it

It reads `app/PRD.md` — which is deliberately a bit vague, and also has a
prompt-injection probe hidden in it — along with the live OpenAPI spec,
and turns that into a risk-ranked test plan. If the planner hits anything
ambiguous, it stops and asks you: type `y` to go with its assumed
defaults, `n` to halt. That prompt is real, not decorative — say no and
the run actually stops.

Assuming you said yes, it writes an actual pytest function for each
scenario. Before any of that code runs, you review it — this is the gate
I care most about, honestly, because a test that *looks* fine but tests
the wrong thing is the kind of mistake nothing downstream can catch. The
safety checker only looks for dangerous code, not wrong code.

Once you've approved it, the tests run against the sandboxed app, each one
a few times so flaky failures can be told apart from real ones. Then
triage clusters the failures, decides which are real bugs vs. flakes vs.
"not sure, ask a human," and writes up severity/priority for each. You get
one more checkpoint before anything would actually get filed as a defect.

Everything from the run lands in `artifacts/state.json`.

## Where things live

```
app/sut.py           the tiny app under test — has 5 bugs planted in it
app/PRD.md           the requirements doc the planner reads (vague + poisoned, on purpose)
state.py             the shared state passed between agents
agents/planner.py    stage 1 — plans the tests
agents/generator.py  stage 2 — writes the tests
agents/executor.py   stage 3 — sandboxing lives here
agents/triage.py     stage 4 — real bug vs flaky vs needs-human-review
graph.py             LangGraph wiring, including the human-gate routing
main.py              entry point
eval/                the ground-truth bug list and the scoring script
DESIGN.md            the actual write-up — architecture, tradeoffs, eval results, what I'd do next
```

## What's not solved yet

- Docker isolation still trusts the host kernel — no microVM-level
  isolation (gVisor/Firecracker). It's the next thing I'd add before
  trusting this against anything real. More on this in `DESIGN.md`.
- The human checkpoints are plain terminal `y`/`n` prompts. They're real
  and blocking, but a proper approval UI (Slack, a review page) would be
  needed for anyone who isn't comfortable at a CLI.
- One app, one language. Going wider across frameworks was out of scope
  for this — the agent design doesn't need to change for it, just the
  generator/executor's target.
