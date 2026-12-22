# State machines: the engine

The core is a workflow engine. Every long-lived, multi-step, failure-prone
interaction is an explicit state machine, persisted in the core database, driven
by events. This document defines the four machines and the rules every one of
them follows.

## Why state machines

A command crosses the network to a SYSTEM service, may take seconds or minutes,
may lose its connection halfway, may need a retry or a timeout, and must be
auditable. Imperative "call the agent and wait" code handles none of that well. An
explicit state machine does:

- **Durability.** The current state is a row. A core restart resumes exactly where
  it was.
- **Audit for free.** Every transition appends an event row (from, to, cause,
  detail, time). The audit log is the transition history, not a second system.
- **Timeouts and retries are transitions**, driven by timers, not by blocked
  threads.
- **Illegal moves are impossible.** A RESULT for a CANCELLED command is recorded
  and ignored, not applied.

## Rules every machine follows

1. **One writer.** Only the engine changes a state, and only through a declared
   transition. No code sets `state = 'X'` directly.
2. **Transition and side effect commit together.** A transition that must publish
   a message writes the outbox row in the same database transaction. Publishing
   happens after commit (see [messaging.md](messaging.md)).
3. **Events are idempotent.** Each inbound event carries an id (the command id plus
   the event kind and attempt). Applying the same event twice changes nothing.
4. **Terminal means terminal.** Events arriving after a terminal state are recorded
   as `late` and do not change state.
5. **Every transition records its cause**: `owner`, `agent`, `timer`, `advisory`
   or `system`, plus who for owner actions.
6. **Timers are rows, not sleeps.** A deadline is a column; a timer worker fires
   due timers as events into the same engine.

## 1. Command

Diagram: [command-state.mmd](../diagrams/command-state.mmd).

| State | Meaning | Left by |
|---|---|---|
| PENDING | Created, outbox row written, not yet confirmed on the bus | PubAck, or owner cancel |
| DISPATCHED | Stored durably in the CMD stream, waiting for the agent | ACCEPTED, rejection, cancel, deadline, max-deliveries advisory |
| RUNNING | The agent accepted it and is working | RESULT, cancel confirmed, deadline |
| SUCCEEDED | Terminal: RESULT status ok | |
| FAILED | Terminal: RESULT status error, or undeliverable | |
| REJECTED | Terminal: the agent refused it (unknown type, unsupported contract version, unauthorised, disabled, deadline already passed) | |
| TIMED_OUT | Terminal: the deadline passed before a RESULT | |
| CANCELLED | Terminal: the owner cancelled it and it never ran, or the agent confirmed it stopped | |

Notes:
- **An offline agent is not an error.** A DISPATCHED command waits in the stream
  until the agent reconnects or the deadline passes.
- **TIMED_OUT does not mean it did not run.** The core cannot know. A late RESULT
  is recorded against the timed-out command as `late` so the owner can see what
  actually happened.
- **Cancel** before delivery deletes the message from the stream (the core knows
  its stream sequence from the PubAck). Cancel while RUNNING is a request on the
  control subject; the handler stops if it can and reports `cancelled`.

## 2. Agent lifecycle

Diagram: [agent-lifecycle-state.mmd](../diagrams/agent-lifecycle-state.mmd).

| State | Meaning |
|---|---|
| TOKEN_ISSUED | An enrollment token exists for a device, single use, short TTL |
| EXPIRED | Terminal: the token was never used |
| ENROLLED | The agent has an identity and a bus credential. Sub-states ONLINE and OFFLINE come from the presence key |
| DISABLED | Kill switch: credential suspended, agent stops acting. Reversible |
| REVOKED | Terminal: credential deleted. The machine must enroll again |

Presence is deliberately a sub-state: going OFFLINE does not cancel anything. It
only changes what the portal shows and whether the core alerts.

## 3. Policy assignment

Diagram: [policy-state.mmd](../diagrams/policy-state.mmd).

A policy is a desired state. An assignment is that policy on one agent. The
**agent enforces it continuously and locally** (it keeps working when the core or
the bus is down); the core's machine tracks whether the agent conforms.

| State | Meaning |
|---|---|
| ASSIGNED | Assigned, not yet sent |
| APPLYING | A `policy.apply` command is in flight |
| CONFORMING | The agent reports ENFORCED |
| DRIFTED | The agent reports drift it could not correct |
| ERROR | The apply command failed; retried by backoff or the owner |
| SUSPENDED | Lifted for a while (for example all cores for a simulation). Has an end time the agent also knows, so the policy returns even if the core is unreachable |
| REMOVING | Unassigned; the agent must actively restore the original state, then confirm |

`REMOVING` and `SUSPENDED` both require the agent to **restore** the original state,
not just stop enforcing. This is a lesson from the old WSL CPU pinner: stopping
the watcher left the last affinity mask in place, so the VM stayed on the
E-cores until it was set back by hand.

## 4. Rollout (saga, Phase 4)

Diagram: [rollout-saga-state.mmd](../diagrams/rollout-saga-state.mmd).

A rollout is one action across many agents ("upgrade app X everywhere"). It never
talks to agents itself: it creates child Commands, in waves, and moves on when
every child of a wave is terminal and failures stay under the threshold. Abort
cancels children still PENDING or DISPATCHED; running children finish.

Rollouts are deliberately deferred to Phase 4. Per-entity machines come first.

## Implementation shape

The engine is small and owned by netman. No external BPM product (see
[decisions.md](../decisions.md) D-007).

```python
# Sketch only: the shape of a definition, not final code.
COMMAND = Machine(
    name="command",
    initial="PENDING",
    terminal={"SUCCEEDED", "FAILED", "REJECTED", "TIMED_OUT", "CANCELLED"},
    transitions=[
        T("PENDING",    "DISPATCHED", on="published"),
        T("PENDING",    "CANCELLED",  on="cancel"),
        T("DISPATCHED", "RUNNING",    on="accepted"),
        T("DISPATCHED", "REJECTED",   on="result", when=status("rejected")),
        T("DISPATCHED", "CANCELLED",  on="cancel",  then=delete_from_stream),
        T("DISPATCHED", "TIMED_OUT",  on="deadline"),
        T("DISPATCHED", "FAILED",     on="max_deliveries"),
        T("RUNNING",    "RUNNING",    on="progress"),
        T("RUNNING",    "SUCCEEDED",  on="result", when=status("ok")),
        T("RUNNING",    "FAILED",     on="result", when=status("error")),
        T("RUNNING",    "CANCELLED",  on="result", when=status("cancelled")),
        T("RUNNING",    "TIMED_OUT",  on="deadline"),
    ],
)

# engine.fire(entity_id, event) in ONE database transaction:
#   SELECT ... FOR UPDATE the entity row
#   find the transition for (current state, event); none -> record as ignored/late
#   UPDATE state, INSERT the *_event row, INSERT outbox rows from `then` actions
#   COMMIT
```
