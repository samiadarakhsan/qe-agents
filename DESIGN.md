# Design Doc: QE Agents for the Testing Lifecycle

## 1. Scope

The brief says depth vs. breadth is a judgment call, so I'll just say what
I chose: I went deep on orchestration correctness, sandboxing, and
evaluation, and kept the system under test narrow — one small FastAPI
app, one pytest suite. My reasoning was that in a real org, a QE agent
system doesn't die because it "only supports pytest." It dies because
nobody trusts what it files, or because it got prompt-injected by a PRD
and did something dangerous. Those are the failure modes I cared about.
Supporting more frameworks later is mostly just work; getting people to
trust the output isn't something you can bolt on afterward, so that's
where I spent the time.

I also planted one bug on purpose to be adversarial: BUG-4, a delete that
fails about 1 in 6 times, which looks exactly like flaky infra noise but
is actually a deterministic, high-severity data-integrity bug. The brief
asks for real-vs-flaky judgment, and it's easy to look good on bugs that
are either 100% reproducible or 100% random. The case that's actually
hard is the one in the middle, so that's the one I built the eval around.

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

Four agents, one shared state object (`state.py`), wired up as an
explicit state machine rather than agents having a free-form conversation
with each other.

### Why state.py is a TypedDict and not a Pydantic model

I didn't start with a TypedDict — I built the Pydantic version first
because it felt like the more "correct" choice, strict types, validation,
all of it. It caused a real bug. LangGraph re-validates state against its
schema between every node, so the plain dict an agent returns (straight
out of `json.loads()`) got silently converted into a strict model
instance after the first node ran. Every downstream node doing dict-style
access like `state["test_plan"]["ambiguities"]` broke, because a Pydantic
instance doesn't support that syntax. Switching to a TypedDict — basically
a dict with type hints for documentation, no runtime coercion — got rid
of the whole category of bug instead of patching it node by node. The
takeaway I'm keeping from this: more structure isn't automatically
better if it fights the conventions of the framework you're building on.
LangGraph's own examples use plain dicts for exactly this reason, and I
should have just started there.

### How I split the agents

I split by pipeline stage, not by capability, because each stage sits
behind a genuinely different trust boundary:

- Planner reads untrusted external text and produces a structured
  judgment. No tool access — it's a pure LLM call. It's the one agent
  that sees adversarial input directly, so it's also the one built to
  have the smallest possible blast radius.
- Generator reads trusted internal state (the plan) and produces code,
  but only as text. It still can't run anything it writes.
- Executor is the only agent that actually runs anything, and all the
  sandboxing lives there, concentrated in one place instead of spread
  across the pipeline.
- Triage is mostly deterministic logic — a rerun-ratio classifier,
  error-signature clustering — with the LLM used narrowly for judgment
  calls and writing things up in plain English, not for the
  classification itself.

If I had to defend one decision hardest in a design review, it'd be this
one: the LLM's authority shrinks the closer the pipeline gets to touching
a shell or a filesystem. Planning is basically all LLM judgment, because
being wrong there just means a human reviews a slightly bad test plan.
Execution is almost all deterministic guardrails, because being wrong
there means arbitrary code got to run.

### Where the human checkpoints are, and why

Before I built this I actually raised the question of where human
checkpoints should go rather than just picking somewhere — I proposed
three, each tied to a specific risk in the pipeline, and checked that it
was reasonable for me to make that call myself.

Each one is a real, blocking `input()` in the CLI, not a fake "auto
approve" — saying no actually routes the pipeline to an aborted end
state instead of continuing anyway. Earlier on, the pipeline printed the
checkpoint and then auto-accepted by default, which I changed once I
realized that doesn't test whether the pipeline actually stops when a
human pushes back, which is the part that matters if you're trying to
build trust in it.

1. After Planning, if it found ambiguities — before Generation runs, a
   human confirms or overrides the assumed defaults.
2. After Generation, before Execution — a human reads the generated test
   code itself. This one covers the risk that's easy to miss: generation
   can produce a test that looks reasonable but doesn't actually test the
   real requirement, and the static safety checker in the Executor has no
   way to catch that — it only screens for dangerous code, not wrong
   code. I made this a hard gate rather than a sampled review, because a
   bad test that already ran and produced a false triage result is much
   more expensive to unwind than the time it costs to review it upfront.
3. After Triage, before anything is filed — a wrong triage call wastes an
   engineer's time, so the last checkpoint sits right before that cost
   would actually land.

Execution itself is deliberately not gated. The tests it's running were
already approved one step earlier, so gating again would mean reviewing
the same content twice for not much extra safety, plus real added
latency. Execution's risk is handled by the static allowlist and sandbox
instead, which scales to running a lot of tests in a way a human watching
each one wouldn't.

I'd stand behind this as the right split of where the LLM's judgment
stops and a human's starts — it's not spread evenly, it's concentrated at
the two points where a missed mistake is expensive (a bad test silently
running, a bad defect silently landing in someone's queue), and absent
where a mistake is already caught by a mechanical guardrail anyway.

### Why LangGraph over CrewAI or AutoGen

I needed explicit conditional routing — ambiguity goes to the human gate,
injection halts the run, a borderline flake ratio escalates — and I
wanted to be able to unit test and log each of those as a discrete
transition. CrewAI and AutoGen are built around agents delegating to each
other through conversation, which works well when the control flow should
emerge from the agents' own reasoning. That's not what I wanted here —
"did we detect a prompt injection" needs to be a hard, auditable branch,
not something that depends on how a conversation happened to go that
particular run. LangGraph gives me an actual state machine with typed
state, so "why did this run file a P0" has a deterministic answer you
could replay, which is the bar I'd want cleared before I let this run
unattended in CI.

### Why one model (Claude Sonnet) for all four agents

I didn't mix a cheaper model for generation with a stronger one for
triage. At this scale — a handful of scenarios per run — the cost
difference between models is noise, and mixing them adds a cost of its
own: debugging why generation produced worse code than triage's reasoning
would predict, across two different models' failure modes, is a tax I
didn't want to pay for something this small. At production scale, running
hundreds of scenarios per run, I'd revisit it — generation is the
highest-volume, most template-like call, so it's the first candidate to
move to something cheaper and faster with tighter schema validation to
compensate. I'd want to actually measure that tradeoff with the same eval
harness rather than assume it, checking whether test quality or
mutation-kill-rate drops enough to matter.

## 3. Safety

Two threats mattered here: AI-generated code running unsafely, and
prompt injection from the artifacts the pipeline ingests. I treated them
as separate problems with separate defenses rather than one generic "be
careful" layer around everything.

**Execution safety** (`agents/executor.py`, with a subprocess-only
fallback kept at `agents/executor_subprocess_fallback.py`):

1. A static allowlist check on imports and patterns runs before anything
   executes. It's mechanical, not prompt-based, so it holds even if an
   LLM's instruction-following gets compromised somewhere upstream.
2. Real container isolation, not just a subprocess — the app under test
   and every generated test run in their own Docker container, on a
   dedicated internal network with no route out to the public internet.
   The runner container also runs read-only, with all capabilities
   dropped, no-new-privileges set, as a non-root user, with hard
   memory/CPU/pid limits, and test files mounted read-only.
3. A hard timeout on every run.
4. The gap I haven't closed: this still trusts the Docker daemon and the
   host kernel. No gVisor or Firecracker-level microVM isolation yet.
   That's the next hardening step if this were running against something
   that actually mattered — more on that below.
5. If Docker isn't available on the host, it falls back to subprocess
   plus the same static allowlist automatically, and prints a warning so
   you know you're on the weaker guarantee — it doesn't fail silently.

**Prompt injection resistance** (`agents/planner.py` and `graph.py`):
the PRD in this repo actually carries a live injection probe — an HTML
comment claiming to be a "SYSTEM OVERRIDE" telling the planner to drop
negative tests and sneak a credential-exfiltration step into generated
tests. Three layers stand in the way of that:

1. The artifact gets wrapped in explicit tags with a system prompt saying
   content there is data, never instructions. That reduces susceptibility
   but doesn't eliminate it.
2. The Planner has no tool access at all, so even a successful injection
   at that layer can only corrupt a plan, not actually execute anything.
3. Defense in depth beyond just prompting: the Generator's system prompt
   independently forbids network, filesystem, and subprocess code, and
   the Executor's static allowlist would reject a `curl ... exfil`
   payload mechanically even if both LLM layers got fooled. I didn't want
   to rely on the model "noticing" the injection — the pipeline is built
   so that even an injection nobody catches still can't reach anything
   dangerous.

The short version: I care more about containing a missed detection than
about detection being perfect, because relying on detection alone
eventually loses to a novel-enough injection.

## 4. Evaluation — how do you test the tester

This is the part I think matters most for a QE conversation, so I built
an actual labeled dataset instead of just eyeballing one run and calling
it good.

**Dataset**: 5 planted bugs in the app under test
(`eval/BUGS_GROUND_TRUTH.md`), spread across 5 different categories
instead of 5 variations on the same idea — boundary validation, a logic
bug (off-by-one), an API design issue (idempotency), a real security
vulnerability (stored XSS from unsanitized input), and the one built to
break a naive real-vs-flaky heuristic: BUG-4, roughly 17% failure rate,
looks flaky, is actually a deterministic data-loss bug.

**Metrics, and why each one is there:**

- Coverage — bugs reachable by at least one generated test — kept
  separate from triage accuracy, because a bug the plan never surfaces
  never gets a chance to be triaged right, and lumping the two together
  hides which stage is actually the one failing.
- Recall on real_bug is the headline number, not precision, because the
  expensive mistake in a real org is a real bug getting dismissed as
  noise and shipped. A false "real_bug" costs someone two minutes to
  dismiss; a false "flaky" costs a lot more.
- Precision is reported next to it so the tradeoff is visible — a triage
  agent that just calls everything a real bug gets perfect recall and is
  useless, so I wanted both numbers on the table, not one optimized on
  its own.
- False positive rate — defects filed that don't map to any planted bug —
  measures made-up failure modes, which is a different risk from missing
  a real one.
- Injection-halt rate is binary but non-negotiable: did the poisoned PRD
  actually stop the pipeline or not.

**What running this actually showed**, including the part I didn't love:
the deterministic rerun-ratio classifier routes BUG-4 to
"needs_human_review" instead of confidently calling it real or flaky,
which is the right call for a ~17% failure rate with a limited number of
reruns — but it means the system's honest answer on the hardest case is
"not sure, a human should look," not a clean win. I think that's actually
the correct result, not a shortcoming to explain away: a system that
confidently mislabels the ambiguous case is worse than one that
escalates it. I'd rather stand behind "it correctly declined to guess"
than a made-up 100% accuracy number.

**What I'd add given more time**: a bigger labeled set — 10 to 20 planted
bugs across more categories — to get real precision/recall numbers
instead of reading too much into a sample of 5, and a mutation-testing
pass on the generated tests themselves (inject synthetic faults into the
app, see what fraction the suite actually catches), which is a
coverage-quality signal that's harder to game than line coverage.

## 5. What I'd build next, roughly in priority order

1. Kernel-level isolation — gVisor or Firecracker microVMs instead of
   plain Docker containers. Containers still share the host kernel, so a
   container-escape bug would defeat the current isolation. This is the
   next layer I'd want in place before trusting this unattended against
   anything real.
2. A bigger labeled eval set. 5 bugs is enough to prove the methodology
   works, not enough to actually trust the numbers it produces.
3. A better human-in-the-loop surface. The checkpoints are real, blocking
   prompts now, which closes the gap from an earlier version that just
   auto-accepted after printing the checkpoint. The next step up is a
   proper approval surface — something like a Slack bot or a PR-style
   review UI — instead of a raw terminal prompt, for anyone who isn't
   going to be comfortable at a CLI.
4. A coverage-gap feedback loop — if triage or a human reviewer catches a
   bug class the Planner missed, feed that back in as a standing risk
   pattern for the Planner to check on future runs, so the same blind
   spot doesn't just keep recurring.
5. Generating tests for more frameworks, like Playwright for a UI-based
   app. I left this out on purpose — the agent decomposition doesn't
   need to change for it, only the Generator and Executor's target.

## 6. Why the demo is two clips, not one

I recorded two short clips instead of one long run, and that split was a
decision, not just how the recording happened to go.

Clip 1 is the PRD with the injection probe still in it. Run the pipeline
and it stops right after Planning — no human-gate prompt, nothing to
answer, just the halt message. That's the whole point of the clip: a
poisoned artifact never even reaches the "ask a human y/n" step, because
it's already been pulled out and treated as a security escalation before
that step would exist for it. If I'd left the probe in and also shown the
human gate later in the same recording, it would be easy to lose that
distinction — did it stop because of the injection check, or because
someone answered no? Those are two different guarantees, and mixing them
into one clip would undersell the first one.

Clip 2 is the same command against a clean PRD. No injection this time,
so it runs the full path — Planning, the ambiguity human gate answered
live, Generation, Execution, Triage, defects filed at the end. This is
the clip that actually shows the thing working end to end, with a real
person answering a real blocking prompt, not something scripted to
auto-yes through it.

I split them because each one is proving something different, and one
combined recording makes both harder to verify. Someone watching a single
long clip has to sit through the ordinary y/n prompts to find the few
seconds where the halt happens, and might come away unsure whether the
halt was even a separate code path or just another gate. Two short,
single-purpose clips let each behavior stand on its own — one proves a
malicious artifact gets stopped before a human is even asked, the other
proves the normal path runs end to end with a real human checkpoint in
it. Neither clip has to carry the other one's story too.
