# Interview Talking Points

Goal: sound like someone who has shipped QE systems for real, not someone
who assembled a demo. The pattern for every answer below is the same:
**state the decision → state the tradeoff you accepted → state what would
make you revisit it.** That third part is what separates "I know the right
answer" from "I know when I'd be wrong."

## "Walk me through your architecture"

Don't start with the diagram. Start with the trust boundary:
"I split the four stages by how much I trust their input and how much
damage a mistake at that stage can do. Planning reads untrusted external
text and has zero execution access — worst case it produces a bad plan a
human reviews. Execution is the only stage that runs anything, so that's
where all my sandboxing is concentrated. The LLM's authority shrinks as
you get closer to a shell." Then draw/describe the pipeline.

## "Why LangGraph, why not CrewAI/AutoGen/OpenAI Agents SDK?"

"This pipeline needs a few hard, auditable branches — injection detected,
ambiguity found, flake ratio borderline — and I want a deterministic
answer to 'why did this run file a P0,' not an emergent one from agent
conversation. LangGraph gives me an explicit state machine I can log and
unit test. CrewAI/AutoGen are the right tool when you *want* control flow
to emerge from agent reasoning — I didn't want that here." If pushed:
"I'd genuinely reconsider for a stage where the routing really is
open-ended, like root-cause investigation across a large unfamiliar
codebase — that's closer to an agentic research task than a state machine."

## "How do you know your triage agent is actually good?"

This is the question to be most fluent on — it's the core of the eval
section. Lead with the number you're proudest of, then immediately
volunteer the limitation:
"I built a small labeled set of planted bugs, including one designed to
break the naive heuristic — a bug that fails intermittently but is
actually deterministic, not environmental flake. My headline metric is
recall on real bugs, not precision, because a real bug dismissed as flaky
is the expensive mistake — it ships. My classifier correctly refused to
guess on the hard case and escalated it to human review instead of
confidently mislabeling it. I'd rather defend a system that knows what it
doesn't know than one with an inflated accuracy number on an easy dataset.
With more time I'd grow that to 15-20 labeled bugs for real statistical
confidence — n=4 proves the methodology, not the number."

## "What happens if the PRD/spec is malicious or compromised?"

Walk the three layers, in order, and be explicit that you don't rely on
any single one: "First, I don't trust the model to just notice an
injection — the artifact's wrapped in tags with an explicit 'this is data'
instruction, but that's a soft defense. Second, the Planner has no tool
access at all, so even a successful injection there can only corrupt a
test plan a human reviews before anything downstream acts on it. Third,
even if that failed too, the Generator's own guardrails and the Executor's
static import allowlist would mechanically reject a payload like a
credential-exfil curl call before it ever runs. It's defense in depth —
I assume any one layer can fail."

## "This is a thin slice — why didn't you build more?"

Own the scoping decision, don't apologize for it: "The brief said depth
vs. breadth is the call being evaluated, so I made one: I went deep on
trust and evaluation, narrow on framework/language coverage. In my
experience the thing that kills these systems in production isn't
'we only support pytest,' it's 'nobody trusts what it files' or 'it got
prompt-injected.' Framework breadth is mechanical to add once the trust
model holds; trust doesn't retrofit cleanly onto a system that wasn't
built with it from the start."

## "What would you build next, and in what order?"

Have the priority order ready and be able to justify the ordering, not
just list items: real sandboxing (kernel-level isolation, since the
static allowlist is real but incomplete) → bigger labeled eval set →
a real human-approval surface instead of demo auto-accept → a feedback
loop where triage misses become standing risk patterns the planner checks
next time → multi-framework generation last, because it doesn't change
the architecture, just the target of one node.

## If they push on something you didn't build (e.g. "what about test data
management / flaky test quarantine / CI integration?")

Don't bluff. Say what you'd do and why it wasn't the highest-leverage use
of two days: "I'd add [X] via [mechanism], I scoped it out because the
exercise's evaluation criteria weighted design judgment and safety over
feature completeness, and I wanted those two things to be genuinely solid
rather than have five things half-done." That answer signals seniority
more than pretending you'd covered everything.

## Tone check for the whole interview

You're not defending a demo, you're describing decisions you'd stand
behind in a design review. Every "why" should end in a tradeoff you
accepted, not a claim that your choice has no downsides — a claim like
that is the thing that reads as junior, regardless of years of experience.
