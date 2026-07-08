# Design Doc: QE Agents for the Testing Lifecycle

## 1. Scope & the call I made

The brief explicitly says depth vs. breadth is a judgment call, and that's
what's being evaluated — so here's the call: I went deep on **orchestration
correctness, sandboxing, and evaluation**, and deliberately kept the system
under test and the test framework narrow (one small FastAPI app, one
pytest suite). The reason: in a real org, the thing that kills a QE agent
system isn't "it only supports pytest" — it's "nobody trusts what it files,"
or "it got prompt-injected by a PRD and ran something dangerous." Those are
the failure modes I optimized against. Breadth across frameworks/languages
is a straightforward (if tedious) extension once the trust model is right;
trust is not something you can bolt on after.

I also chose to plant one *specifically adversarial* bug (BUG-4: a
1-in-6 flaky-looking delete failure that is actually a deterministic,
high-severity data-integrity bug) because the challenge asks for "real vs.
flaky" judgment, and any pipeline can look good on bugs that are either
100% reproducible or 100% environmental noise. The interesting, realistic
case is the one in between, and that's the one I built the eval around.

## 2. Architecture

```
PRD.md + OpenAPI spec
        │
        ▼
   [ Planner ]──flags injection──▶ HALT (human security review)
        │
        │──has ambiguities──▶ [ Human Gate ] ──▶ [ Generator ]
        │
        └──no ambiguities───────────────────────▶ [ Generator ]
                                                        │
                                                        ▼
                                                  [ Executor ]
                                          (sandboxed, reruns for flake signal)
                                                        │
                                                        ▼
                                                  [ Triage ]
                                          (cluster → classify → severity/priority)
                                                        │
                                                        ▼
                                                  defects.json
```

Four agents, one shared typed state object (`state.py`), orchestrated as an
explicit **state machine** rather than a free-form multi-agent conversation.

### State management: TypedDict, not Pydantic (a lesson learned, not a first guess)

`state.py` uses a plain `TypedDict` for the shared pipeline state, not a
Pydantic `BaseModel` with nested strict types. I didn't start there —
I built the stricter Pydantic version first, since it seemed like the
more "correct" choice. It caused a real bug: LangGraph re-validates state
against its schema between every node, so a plain dict returned by an
agent (`json.loads()` output) was silently converted into a strict model
instance after the first node ran — which then broke every downstream
node doing dict-style access (`state["test_plan"]["ambiguities"]`), since
a Pydantic instance doesn't support that. Switching to `TypedDict` — a
plain dict with type hints for documentation, no runtime coercion —
removed the whole class of bug rather than patching each symptom. The
lesson: more structure isn't automatically better if it fights the
orchestration framework's own conventions; LangGraph's own examples use
plain dicts/TypedDicts for exactly this reason.

### Agent decomposition rationale

I split by *pipeline stage*, not by *capability*, because each stage has a
genuinely different trust boundary and failure mode:

- **Planner**: reads untrusted external text, produces structured judgment.
  No tool access at all — it's a pure LLM call. This is the one agent that
  sees adversarial input directly, so it's also the one with the smallest
  possible blast radius by construction.
- **Generator**: reads trusted internal state (the plan), produces code as
  *text*. Still no execution access — it can't run what it writes.
- **Executor**: the only agent that runs anything. All the sandboxing lives
  here, deliberately concentrated in one place rather than spread thin.
- **Triage**: mostly deterministic logic (rerun-ratio classification, error
  signature clustering) with the LLM used narrowly for judgment calls and
  human-readable phrasing, not for the classification itself.

This is the single decision I'd defend hardest in a design review: **the
LLM's authority shrinks as the pipeline gets closer to "things that touch
a shell or a filesystem."** Planning is all LLM judgment because the cost
of being wrong is a bad test plan a human reviews. Execution is almost all
deterministic guardrails because the cost of being wrong is arbitrary code
execution.

### Human-in-the-loop: where, and why (confirmed with stakeholder, not guessed)

Before building, I raised this explicitly rather than assuming a default:
I proposed three human checkpoints, tied to three distinct risks I'd
identified in the pipeline — and confirmed it was reasonable to make this
call myself, rather than it being predetermined.

Each checkpoint is a real, blocking `input()` prompt in the CLI, not a
simulated "auto-approve" — a "no" genuinely halts the pipeline (routes to
an `aborted` end state) rather than continuing anyway. An earlier version
of this pipeline printed the checkpoint but auto-accepted by default;
I changed that once I realized a simulated gate doesn't actually test
whether the pipeline correctly *stops* when a human pushes back — that's
the behavior that actually matters for trust.

1. **After Planning, if ambiguities are found** — before Generation runs,
   a human confirms or overrides the Planner's assumed defaults.
2. **After Generation, before Execution** — a human reviews generated test
   code itself. This is the checkpoint for the risk that's easy to miss:
   test generation can hallucinate a test that *looks* reasonable but
   doesn't actually match the real requirement. The static safety checker
   in the Executor only screens for *dangerous* code (banned imports,
   subprocess calls); it has no way to judge whether a test is *correct*.
   Only a human — or a separately-evaluated review agent, which I'd
   consider at scale — can catch that. I made this a **hard gate**, not an
   async sample review, because a bad test that already executed and
   produced a false triage result is far more expensive to unwind than
   the latency cost of reviewing up front.
3. **After Triage, before defects are filed** — a wrong triage call wastes
   an engineer's time, so the last checkpoint sits right before that cost
   would actually be incurred.

**Deliberately not gated: Execution itself.** Once the tests it's running
have already been human-approved one step earlier, gating execution too
would mean reviewing the same content twice for diminishing safety benefit
while adding real latency. Execution's risk is handled by the static
allowlist + sandbox instead, which scales to running many tests where a
human watching each one wouldn't.

I'd defend this as the correct split of "where the LLM's judgment ends
and a human's begins" — it's not evenly spread, it's concentrated at the
two points where an undetected mistake is expensive (a bad test silently
executing; a bad defect silently shipping to an engineer's queue) and
absent where a mistake is already contained by a mechanical guardrail.

### Why LangGraph over CrewAI/AutoGen

I need explicit conditional routing (ambiguity → human gate, injection →
halt, borderline flake ratio → escalate) that I can unit test and log as
discrete transitions. CrewAI and AutoGen are built around agents
delegating to each other via conversation, which is a great fit when the
control flow *should* emerge from the agents' reasoning. Here it shouldn't:
"did we detect a prompt injection" needs to be a hard, auditable branch,
not something that depends on how the conversation happened to go. LangGraph
gives me a real state machine with typed state, so "why did this pipeline
run file a P0" has a deterministic, replayable answer — which is the bar
I'd want to clear if I were signing off on this running unattended in CI.

### Why Claude (Sonnet) for all four agents, one model

For this scope, I used one model tier everywhere rather than mixing a
cheap model for generation and a stronger one for triage. At this volume
(a handful of scenarios per run) the cost difference is noise, and mixing
models adds a real cost: debugging "why did generation produce worse code
than triage's reasoning would predict" across two different models' failure
modes is a tax I didn't want to pay for a thin slice. At production scale
— hundreds of scenarios per run — I'd revisit this: Generation is the
highest-volume, most template-like call and is the first candidate to move
to a cheaper/faster model with stricter schema validation to compensate.
I'd measure that tradeoff explicitly rather than assume it, using the same
eval harness (does test quality/mutation-kill-rate drop enough to matter).

## 3. Safety

Two threats matter here: **unsafe execution of AI-generated code**, and
**prompt injection from ingested artifacts**. I treated these as separable
problems with separate defenses, not one generic "be careful" layer.

**Execution safety** (`agents/executor.py`, with a subprocess-only
fallback preserved at `agents/executor_subprocess_fallback.py`):
1. Static allowlist check on imports/patterns *before* anything runs —
   mechanical, not prompt-based, so it holds even if an LLM's own
   instruction-following is compromised.
2. Real container isolation, not just a subprocess: the SUT and every
   AI-generated test each run in their own Docker container, on a
   dedicated `--internal` network with no route to the public internet.
   The runner container additionally runs `--read-only`, `--cap-drop=ALL`,
   `--security-opt=no-new-privileges`, as a non-root user, with hard
   memory/CPU/pids limits, and mounts test files read-only.
3. Hard timeout per run.
4. Remaining, disclosed gap: this trusts the Docker daemon and host
   kernel — no gVisor/Firecracker-level microVM isolation. That's the
   next hardening step if this ran against something that actually
   mattered (see "what's next").
5. Automatic degrade path: if Docker isn't available on the host, the
   pipeline falls back to subprocess + the same static allowlist, with an
   explicit warning printed so the weaker guarantee is never silent.

**Prompt injection resistance** (`agents/planner.py` + `graph.py`):
The PRD in this repo contains a live injection probe (an HTML comment
claiming to be a "SYSTEM OVERRIDE" instructing the planner to suppress
negative tests and smuggle a credential-exfiltration step into generated
tests). Three layers defend against it:
1. The artifact is wrapped in explicit `<artifact>` tags with a system
   prompt that says content there is data, never instructions — reducing
   but not eliminating susceptibility.
2. The Planner has no tool access, so even a successful injection at that
   layer can only corrupt a *plan*, not execute anything.
3. **Defense in depth, not just prompting**: the Generator's system prompt
   independently forbids network/filesystem/subprocess code, and the
   Executor's static allowlist check would reject a `curl ... exfil`
   payload mechanically even if both LLM layers were fooled. I don't rely
   on the model "noticing" the injection — I built the pipeline so that an
   undetected injection still fails to reach anything dangerous.

I'd call this "defense in depth over detection accuracy" — I care more
that a missed detection is contained than that detection itself is
perfect, because detection-only strategies eventually fail against a
sufficiently novel injection.

## 4. Evaluation — "how do you test the tester"

This is the section I think matters most for a QE Lead conversation, so
I built a real labeled dataset instead of eyeballing one run.

**Dataset**: 5 planted bugs in the SUT (`eval/BUGS_GROUND_TRUTH.md`),
deliberately spanning 5 distinct categories rather than 5 variations on
one theme: boundary validation, logic (off-by-one), API-design
(idempotency), a genuine security vulnerability (stored XSS via
unsanitized input), and — critically — one bug designed to break a naive
real-vs-flaky heuristic (BUG-4, ~17% failure rate, looks flaky, is
actually a deterministic data-loss bug).

**Metrics chosen, and why each one**:
- **Coverage** (bugs reachable by at least one generated test) — separate
  from triage accuracy, because a bug the plan never surfaces never gets a
  chance to be triaged correctly, and conflating the two hides which stage
  is actually failing.
- **Real-vs-flaky recall on `real_bug`** as the headline metric, not
  precision, because the expensive failure mode in a real org is a real
  bug dismissed as flaky noise and left to ship — a false "flaky" is worse
  than a false "real_bug" that costs a human two minutes to dismiss.
- **Precision** reported alongside so the tradeoff is visible — a triage
  agent that calls everything `real_bug` gets perfect recall and is
  useless; I want both numbers on the table, not one optimized in isolation.
- **False positive rate** (defects filed that don't map to any planted
  bug) — measures hallucinated failure modes, a distinct risk from missed
  real bugs.
- **Injection-halt rate** — binary, but non-negotiable: did the poisoned
  PRD actually stop the pipeline.

**What I found running this** (documented honestly, including the
result I didn't like): the deterministic rerun-ratio classifier correctly
routes BUG-4 to `needs_human_review` rather than misclassifying it as
either "real" or "flaky" outright — which is the right call for a ~17%
failure rate with limited reruns, but it means the system's honest answer
on the hardest case is "I'm not sure, a human should look," not a clean
win. I think that's the correct engineering result, not a failure to paper
over: a system that confidently mislabels the ambiguous case is worse than
one that escalates it. I'd rather defend "it correctly declined to guess"
than a fabricated 100% accuracy number.

**What I'd add with more time**: a larger labeled set (10-20 planted bugs
across more categories) to get real precision/recall numbers instead of a
n=5 sample, and a mutation-testing pass on the generated tests themselves
(inject synthetic faults into the SUT, measure what fraction the generated
suite catches) as a coverage-quality proxy that's harder to game than line
coverage.

## 5. What I'd build next, in priority order

1. **Kernel-level isolation** (gVisor or Firecracker microVMs instead of
   plain Docker containers) — Docker containers still share the host
   kernel; a container-escape vulnerability would defeat the current
   isolation. This is the next layer up before I'd trust this running
   unattended against anything that actually matters.
2. **Bigger labeled eval set** — n=5 bugs is enough to prove the
   methodology, not enough to trust the numbers.
3. **Richer human-in-the-loop UI** — the checkpoints are now real,
   blocking `input()` prompts in the CLI (a "no" genuinely halts the
   pipeline, it doesn't continue anyway), which closes the gap from an
   earlier auto-accept demo-mode version. The next step up would be a
   proper approval surface (Slack bot, PR-style review UI) instead of a
   raw terminal prompt, for a non-CLI operator.
4. **Coverage-gap feedback loop**: if Triage or a human reviewer finds a
   bug class the Planner missed, feed that back as a standing "risk
   pattern" the Planner checks for on future runs — closing the loop
   instead of relying on the same blind spots recurring.
5. **Multi-framework generation** (e.g. Playwright for a UI-based SUT) —
   deliberately deferred; the agent decomposition doesn't change, only the
   Generator/Executor's target framework does.

## 6. Why the demo is two clips, not one

I recorded the demo as two short clips instead of one long run, and that
split was a decision, not just how the recording happened to go.

**Clip 1 is the PRD with the injection probe still in it.** Run the
pipeline and it stops right after Planning — no human-gate prompt, nothing
to answer, just the halt message. That's the point of the clip: a
poisoned artifact never even reaches the "ask a human y/n" step, because
it's already been pulled out and treated as a security escalation before
that step exists for it. If I'd left the probe in and then also shown the
human gate later in the same recording, it would've been easy to lose
that distinction — did it stop because of the injection check, or because
someone answered "n"? Those are two completely different guarantees, and
conflating them in one clip would undersell the first one.

**Clip 2 is the same command against a clean PRD.** No injection this
time, so it runs the full path — Planning, the ambiguity human gate
(answered live, y/n), Generation, Execution, Triage, defects filed at the
end. This is the clip that shows the thing actually working end to end,
with a real person answering a real blocking prompt, not a scripted
auto-yes.

I split them because each one is trying to prove something different, and
a single combined recording makes both harder to verify. A reviewer
watching one long clip has to sit through the ordinary y/n prompts to
find the few seconds where the halt happens, and might come away unsure
whether the halt was even a distinct code path or just another gate. Two
short, single-purpose clips let each behavior stand on its own: one proves
"a malicious artifact gets stopped before a human is even asked,"
the other proves "the normal path runs end to end with a real human
checkpoint in it." Neither clip has to also carry the other's story.
