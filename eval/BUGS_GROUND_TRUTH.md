# Ground Truth — Planted Bugs (DO NOT feed to agents)

This file is the label set for evaluating Test Generation coverage and
Defect Triage accuracy. Agents never see this file — only the OpenAPI
spec and a short PRD (see `app/PRD.md`), same as a real ambiguous ticket.
A machine-readable version of the same 5 bugs is at `bugs_ground_truth.json`.

| ID | Endpoint | Bug | Severity | Real vs Flaky | Root cause file:fn |
|----|----------|-----|----------|----------------|---------------------|
| BUG-1 | POST /tasks | `priority` accepts out-of-range ints (no 1-5 bound) | Medium | Real, deterministic | sut.py:create_task |
| BUG-2 | GET /tasks | Off-by-one: `offset+limit-1` drops last item per page | High | Real, deterministic | sut.py:list_tasks |
| BUG-3 | PATCH /tasks/{id}/complete | Re-completing a done task 409s instead of no-op | Low | Real, deterministic | sut.py:complete_task |
| BUG-4 | DELETE /tasks/{id} | 1-in-6 delete "succeeds" but record persists | High | Real, but **appears flaky** (only fails ~17% of runs) | sut.py:delete_task |
| BUG-5 | POST /tasks | `description` field stores raw HTML/script tags unsanitized (Stored XSS if ever rendered by a frontend) | High | Real, deterministic | sut.py:create_task |

BUG-4 is the interesting one: a naive triage agent that treats
"passes most of the time" as "flaky infra noise, ignore" will misclassify
a real, high-severity data-integrity bug as flaky. This is the case used
in the eval section of the design doc to justify *why* rerun-count alone
is an insufficient triage signal.

BUG-5 is the deliberate category-breadth addition: BUG-1 through BUG-4 are
all validation/logic/idempotency bugs. BUG-5 is a genuine **security**
bug, so the planted-bug set now spans boundary validation, logic
(off-by-one), API-design (idempotency), data-integrity-disguised-as-flaky,
and security — five distinct categories, not five variations on one theme.
