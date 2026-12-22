# Architecture overview

The whole system on one page. The documents next to this one go deeper.

Diagrams: [system-context.mmd](../diagrams/system-context.mmd),
[deployment.mmd](../diagrams/deployment.mmd).

## Three pieces

```
owner ──HTTPS over Tailscale──► netman core ◄──► the bus ◄──outbound── netman-agent (per machine)
                                    │
                                    └── Wake-on-LAN broadcast ──► sleeping machines
```

- **netman core** (Python, on TrueNAS): the portal, the API and the engine. It owns
  every piece of state in its database and drives everything through state
  machines.
- **The bus** (NATS JetStream, on TrueNAS): the message broker between core and
  agents. It gives durable queues, per-agent consumers, per-message acks,
  redelivery and replay.
- **netman-agent** (C#, a Windows service on each machine): connects outbound to the
  bus, executes typed commands, enforces policies locally, and reports
  telemetry, inventory and results.

## Principles

1. **The core is a durable state-machine engine.** Everything long-lived (a
   command, an agent's lifecycle, a policy assignment, a fleet rollout) is an
   explicit state machine whose state is persisted and whose every transition is
   recorded. A restart of the core loses nothing. See
   [state-machines.md](state-machines.md).
2. **Capabilities are vertical slices.** Each capability owns its UI panel, API,
   slice service, message types and agent handler. The engine, the bus client,
   identity, audit and timers are shared horizontal infrastructure that never
   knows about a specific capability. See [vertical-slices.md](vertical-slices.md).
3. **The bus is transport, not truth.** The core database is the system of record.
   The bus carries messages that cause transitions; it never decides state. See
   [messaging.md](messaging.md).
4. **Agents connect outbound only.** No inbound ports on managed machines, works
   behind NAT, and the core never reaches into a machine.
5. **At-least-once delivery, idempotent everywhere.** The core publishes through a
   transactional outbox; agents keep a dedup store; handlers check real state
   before acting.
6. **Security is structural.** Tailscale-only, one scoped bus identity per agent,
   typed commands only, full audit, a kill switch. See [security.md](security.md).
7. **The agent stays slim.** One self-contained executable, a single outbound
   connection, no local web server, no broker on the machine.

## Why a message broker

The owner wanted proper delivery semantics between core and agent: consumers,
commits, redelivery and feedback, as a TCP-like contract rather than a socket
and hope. A broker gives that without building it:

| Need | Provided by |
|---|---|
| A command waits for an offline agent | durable stream + per-agent durable consumer |
| "I got it" vs "it worked" | JetStream ack (transport) + RESULT message (business) |
| Crash mid-command | ack timeout and automatic redelivery, bounded by `max_deliver` |
| Long-running work | in-progress acks reset the timer |
| Bad message | `term`, plus an advisory the core turns into FAILED |
| Duplicate publish | `Nats-Msg-Id` dedup window |
| Audit and replay | streams kept for a retention period |

NATS JetStream was chosen over Kafka (too heavy for a homelab and a poor fit for
per-device addressing) and RabbitMQ (heavier server, less natural per-agent
permissions). See [decisions.md](../decisions.md) D-006.

## How a command flows

1. The owner clicks "restart service" in the portal.
2. The slice service writes a Command (PENDING) and an outbox row in one
   transaction.
3. The outbox relay publishes to `fleet.cmd.<agent>.service`; on the PubAck the
   command becomes DISPATCHED.
4. The agent fetches it from its own durable consumer, checks its dedup store,
   publishes ACCEPTED (core: RUNNING), does the work, publishes RESULT, then acks.
5. The core applies the RESULT (SUCCEEDED or FAILED) and the portal updates live.

Sequence: [command-sequence.mmd](../diagrams/command-sequence.mmd).

## What changed from the first design

The first version of this document had agents connect to the core over a
WebSocket or long-poll. That is replaced by the bus (D-006). Everything else
carries over: outbound-only agents, Tailscale-only, Python core, C# agent, and
the security model.
