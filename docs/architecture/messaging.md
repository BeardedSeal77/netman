# Messaging: the bus and the wire contract

Core and agents talk only through the bus: **NATS with JetStream**, running on the
TrueNAS host. This document defines the streams, subjects, consumers, ack
semantics, the message envelopes, and how bus events map onto state-machine
transitions.

Diagrams: [bus-topology.mmd](../diagrams/bus-topology.mmd),
[command-sequence.mmd](../diagrams/command-sequence.mmd),
[redelivery-sequence.mmd](../diagrams/redelivery-sequence.mmd).

> Values marked *(spike)* are starting points to confirm in the Phase 0.5 spike
> (see [roadmap.md](../roadmap.md)).

## Concepts, mapped from Kafka

| Kafka | JetStream |
|---|---|
| Topic / partition | Stream, capturing a set of subjects |
| Consumer group + offset | Durable consumer, which remembers what it delivered and what was acked |
| Offset commit | Per-message ack |
| Re-read after a crash | Redelivery after `ack_wait`, bounded by `max_deliver` |
| Idempotent producer | `Nats-Msg-Id` header + the stream's duplicate window |
| Seek and replay | Read a stream from a sequence number or a time |

Per-message acks suit commands better than offset commits: one slow or failing
command does not block the commands queued behind it.

## Subjects

`<agent>` is the agent's id. An agent can only publish and subscribe to subjects
carrying its own id (see [security.md](security.md)).

| Subject | Direction | Purpose |
|---|---|---|
| `fleet.cmd.<agent>.<slice>` | core → agent | Commands, one subject suffix per slice |
| `fleet.ctl.<agent>` | core → agent | Control: CANCEL, DISABLE |
| `fleet.res.<agent>` | agent → core | ACCEPTED, PROGRESS, RESULT, ENFORCED, DRIFT |
| `fleet.tel.<agent>.<group>` | agent → core | Telemetry samples (`cpu`, `mem`, `net`, `disk`, `self`) |
| `fleet.inv.<agent>.<kind>` | agent → core | Inventory snapshots (`os`, `hw`, `apps`, `services`, `startup`, `capabilities`) |
| `fleet.enroll` | agent → core | Enrollment request and reply (no stream) |
| `$KV.presence.<agent>` | agent → core | Presence key, refreshed on a heartbeat |

## Streams

| Stream | Subjects | Retention | Why |
|---|---|---|---|
| `CMD` | `fleet.cmd.*.>` | **work-queue** (deleted when acked), max age 7 days *(spike)* | A command waits for an offline agent, and is gone once done. The core database keeps the record. |
| `CTL` | `fleet.ctl.*` | work-queue, max age 1 day | Cancels and kill switch reach an agent that reconnects. |
| `RESULTS` | `fleet.res.*` | limits, max age 30 days | The core consumes it; also a replayable trail. |
| `TELEMETRY` | `fleet.tel.*.>` | limits, max age 7 days, size cap | The core can catch up after a restart. |
| `INVENTORY` | `fleet.inv.*.>` | limits, **1 message per subject** | The latest snapshot of each kind per agent. |
| KV `presence` | key per agent | bucket TTL 45 s *(spike)* | A key that expires means the agent is gone. |

All streams use file storage on a TrueNAS dataset and a duplicate window of
2 minutes *(spike)*.

## Consumers

| Consumer | On stream | Filter | Kind | Key settings *(spike)* |
|---|---|---|---|---|
| `agent_<agent>` | CMD | `fleet.cmd.<agent>.>` | durable pull | explicit ack, `ack_wait` 60 s, `max_deliver` 5, `max_ack_pending` 4 |
| `ctl_<agent>` | CTL | `fleet.ctl.<agent>` | durable pull | explicit ack |
| `core_results` | RESULTS | all | durable pull | explicit ack |
| `core_telemetry` | TELEMETRY | all | durable pull | explicit ack, batch fetch |
| `core_inventory` | INVENTORY | all | durable pull | explicit ack, deliver last per subject on start |

The core creates each agent's consumers at enrollment; agents never create or
delete consumers. Work-queue streams need non-overlapping consumer filters, which
per-agent filters guarantee.

`max_ack_pending` 4 lets one agent run a few commands at once, so a long winget
install does not block a service restart. The agent still serialises work that
cannot run in parallel (winget is single-instance).

## Two levels of feedback

| Level | Means | Carried by | Moves the command |
|---|---|---|---|
| Transport | "the bus has it" / "I took responsibility for it" | PubAck, JetStream ack | to DISPATCHED (PubAck) |
| Business | "I started" / "it worked" / "it failed" | ACCEPTED, PROGRESS, RESULT messages | to RUNNING, SUCCEEDED, FAILED, ... |

Both are needed. A JetStream ack alone cannot say the service failed to start.

## Ack vocabulary (agent side)

| Ack | When the agent sends it |
|---|---|
| **ack** (double ack: wait for the server's confirmation) | after its RESULT was published and confirmed |
| **in-progress** | periodically during long work, to reset `ack_wait` |
| **nak** with delay | temporarily cannot run it (winget busy, a precondition not met yet) |
| **term** | never worth retrying (after publishing a REJECTED result) |

## Mapping to the Command state machine

| Bus event | Transition |
|---|---|
| Outbox relay receives the PubAck | PENDING → DISPATCHED |
| ACCEPTED on `fleet.res.<agent>` | DISPATCHED → RUNNING |
| PROGRESS | RUNNING → RUNNING (recorded) |
| RESULT `ok` / `error` / `cancelled` | RUNNING → SUCCEEDED / FAILED / CANCELLED |
| RESULT `rejected` | DISPATCHED → REJECTED |
| Advisory `$JS.EVENT.ADVISORY.CONSUMER.MAX_DELIVERIES.CMD.agent_<agent>` | DISPATCHED → FAILED (undeliverable) |
| Deadline timer (core) | DISPATCHED or RUNNING → TIMED_OUT |

## Delivery guarantees

Delivery is **at-least-once** in both directions. Exactly-once *effects* come from
four mechanisms working together:

1. **Transactional outbox (core).** The state change and the message to publish are
   written in one database transaction. A relay publishes outbox rows after
   commit, with `Nats-Msg-Id` set to the command id, and marks them published on
   the PubAck. A crash between commit and publish only delays the publish.
2. **Stream dedup.** A relay retry inside the duplicate window is dropped by the
   stream.
3. **Agent dedup store.** The agent records each command id as STARTED, then DONE
   with its RESULT, before acking. A redelivered DONE command gets its stored
   RESULT re-published and is acked, without running again.
4. **Handlers check real state first.** A command redelivered while STARTED (the
   agent crashed mid-work) is re-run by a handler that first looks at reality: is
   the service already running, is the app already installed?

On the core side, applying an event is idempotent by (command id, event kind,
attempt).

## The wire contract (version 1)

Every message is JSON, UTF-8, with headers:

| Header | Value |
|---|---|
| `Nats-Msg-Id` | command id (commands), or event id (agent events) |
| `netman-contract` | contract version, `1` |
| `netman-type` | the message type, such as `service.restart` |

### Command (core → agent)

```json
{
  "v": 1,
  "id": "6f1c9a52-8c0e-4d0b-9b8e-3a1f2d7c4e10",
  "type": "service.restart",
  "agent": "9b2d4c1e-...",
  "issued_at": "2026-12-22T10:00:00Z",
  "deadline": "2026-12-22T10:05:00Z",
  "issued_by": "owner",
  "payload": { "name": "Spooler" }
}
```

### Agent event (agent → core, on `fleet.res.<agent>`)

```json
{
  "v": 1,
  "event_id": "c3d1...",
  "kind": "RESULT",
  "command_id": "6f1c9a52-8c0e-4d0b-9b8e-3a1f2d7c4e10",
  "attempt": 1,
  "at": "2026-12-22T10:00:04Z",
  "body": {
    "status": "ok",
    "exit_code": 0,
    "output": "Service restarted (truncated to 64 KB)",
    "error": null,
    "started_at": "2026-12-22T10:00:01Z",
    "finished_at": "2026-12-22T10:00:04Z"
  }
}
```

| `kind` | `body` |
|---|---|
| `ACCEPTED` | `{}` |
| `PROGRESS` | `{ "pct": 40, "message": "downloading" }` |
| `RESULT` | `status` one of `ok`, `error`, `rejected`, `cancelled`; `reason` when rejected: `unknown_type`, `unsupported_version`, `unauthorised`, `disabled`, `expired` |
| `ENFORCED` | `{ "assignment_id": "...", "policy_version": 3 }` |
| `DRIFT` | `{ "assignment_id": "...", "observed": { ... }, "corrected": false }` |

### Telemetry sample (agent → core)

```json
{ "v": 1, "agent": "9b2d...", "at": "2026-12-22T10:00:00Z",
  "group": "cpu", "metrics": { "total_pct": 21.4, "per_core_pct": [26, 3, 20] } }
```

### Versioning

- The contract version is an integer. A breaking change raises it.
- An agent advertises the versions and slices it supports in
  `fleet.inv.<agent>.capabilities`.
- The core only sends what the agent advertised. An agent receiving an unknown
  type or version replies RESULT `rejected` and terms the message.
- JSON schemas for every type live next to the code (location pending
  [Q-004](../questions.md)) and are tested on both sides.
