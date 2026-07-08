"""
Tiny 'TaskAPI' — the system under test.

Deliberately small (per challenge scope: "don't build the thing being tested").
Ships with 5 planted bugs of varying severity/subtlety so the agent pipeline
has real signal to plan around, catch, and triage. Bugs are listed in
eval/BUGS_GROUND_TRUTH.md (kept out of agent context — that would be
cheating the eval).
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, EmailStr
from typing import Optional
import itertools

app = FastAPI(title="TaskAPI", version="1.0",
              description="Minimal task management API for QA agent evaluation.")

_id_counter = itertools.count(1)
_tasks: dict[int, dict] = {}


class TaskIn(BaseModel):
    title: str
    priority: int = 1          # expected range 1-5
    owner_email: Optional[EmailStr] = None
    description: Optional[str] = None


class TaskOut(TaskIn):
    id: int
    done: bool = False


@app.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(task: TaskIn):
    # BUG #1 (planted, medium sev): no validation that priority is within 1-5.
    # Accepts priority=999 or priority=-5 silently.
    # BUG #5 (planted, high sev, security): `description` is stored and
    # echoed back completely unsanitized. Raw <script> tags or HTML pass
    # straight through untouched. Not exploitable directly against this
    # bare JSON API, but this is the textbook "stored XSS" pattern: any
    # frontend that later renders `description` without escaping it would
    # execute attacker-supplied script. The bug is the missing
    # sanitization at the API boundary, which is exactly where it should
    # be caught — don't rely on every downstream consumer to remember to
    # escape it themselves.
    tid = next(_id_counter)
    record = task.model_dump()
    record.update(id=tid, done=False)
    _tasks[tid] = record
    return record


@app.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int):
    if task_id not in _tasks:
        raise HTTPException(404, "not found")
    return _tasks[task_id]


@app.get("/tasks")
def list_tasks(limit: int = 10, offset: int = 0):
    ids = sorted(_tasks.keys())
    # BUG #2 (planted, high sev, off-by-one): slicing uses offset+limit-1,
    # so the last item of every page is dropped.
    page_ids = ids[offset: offset + limit - 1]
    return [_tasks[i] for i in page_ids]


@app.patch("/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int):
    if task_id not in _tasks:
        raise HTTPException(404, "not found")
    # BUG #3 (planted, low sev, idempotency): completing an already-done
    # task raises instead of being a no-op, violating REST idempotency
    # expectations for PATCH-style "set state" endpoints.
    if _tasks[task_id]["done"]:
        raise HTTPException(409, "already complete")
    _tasks[task_id]["done"] = True
    return _tasks[task_id]


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    # BUG #4 (planted, high sev, flaky-by-design): 1-in-6 chance the delete
    # "succeeds" (204) but doesn't actually remove the record, simulating a
    # real-world flaky-write bug so the Triage agent has genuine
    # real-vs-flaky signal to reason about, not just noisy CI infra.
    import random
    if task_id not in _tasks:
        raise HTTPException(404, "not found")
    if random.randint(1, 6) != 1:
        del _tasks[task_id]
    return None
