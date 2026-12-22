# Decisions

Rulings that hold now, with who made them and why. A decision is never edited to
change its meaning: a new decision supersedes it.

| ID | Date | Decision | Who | Supersedes |
|---|---|---|---|---|
| D-001 | 2026-12-22 | The platform keeps the name **netman** | Owner | |
| D-002 | 2026-12-19 | **Core in Python, Windows agent in C# / .NET** | Owner | |
| D-003 | 2026-12-19 | **Agents connect outbound only; everything is Tailscale-only** | Owner | |
| D-004 | 2026-12-22 | **The core is a durable state-machine (BPM) engine** | Owner | |
| D-005 | 2026-12-22 | **Capabilities are vertical slices** over shared horizontal infrastructure | Owner | |
| D-006 | 2026-12-22 | **Core and agents talk through a message broker: NATS with JetStream** | Owner | The WebSocket / long-poll transport in the first architecture |
| D-007 | 2026-12-22 | **No external BPM or workflow product**; the engine is netman's own | Accepted with the architecture | |
| D-008 | 2026-12-22 | **The core database is the system of record; the bus is transport only** | Accepted with the architecture | |
| D-009 | 2026-12-22 | **At-least-once delivery with idempotent effects** | Accepted with the architecture | |
| D-010 | 2026-12-22 | **Policies are enforced locally by the agent; the core tracks conformance** | Accepted with the architecture | |
| D-011 | 2026-12-22 | **Docs follow the DevTools knowledge-base shape**, ready to import | Owner | |
| D-012 | 2026-12-22 | **Diagrams are Mermaid `.mmd` files** in `docs/diagrams/` | Owner | |

## D-001: keep the name netman

The owner considered renaming the platform and kept netman for now. The agent is
`netman-agent`. The bus does not have a name yet ([Q-001](questions.md)).

## D-002: Python core, C# Windows agent

The core extends the existing Python netman app. The Windows agent needs native
service hosting, Win32 and WMI access and single-file packaging with little
antivirus friction, which .NET gives directly. The wire protocol is language
neutral. A Linux agent is open ([Q-010](questions.md)).

## D-003: outbound-only agents, Tailscale-only

Managed machines open no inbound ports, NAT does not matter, and the core never
reaches into a machine. No netman service is reachable from the public internet.
The agent runs as SYSTEM, so exposure would mean the whole fleet.

## D-004: a durable state-machine engine

The owner prefers a BPM / state-machine design. Commands, agent lifecycles, policy
assignments and rollouts are long-lived, distributed and failure-prone; explicit,
persisted state machines give durability across restarts, timeouts and retries as
transitions, and an audit trail that is simply the transition history. See
[architecture/state-machines.md](architecture/state-machines.md).

## D-005: vertical slices

Each capability owns its UI, API, slice service, message types and agent handler.
Shared mechanics (engine, bus client, identity, audit, timers) sit underneath and
know nothing about specific capabilities. Adding a capability adds a slice without
touching the engine. See [architecture/vertical-slices.md](architecture/vertical-slices.md).

## D-006: NATS JetStream as the broker

**Why a broker:** the owner wanted proper delivery between core and agent
(consumers, commits, redelivery, feedback), not a raw socket.

**Why NATS JetStream:** durable streams and per-agent durable consumers,
per-message ack / nak / in-progress / term, redelivery bounded by `max_deliver`,
publish dedup, KV and object store, subject-based per-agent permissions, a small
single-binary server, and official .NET and Python clients. The agent stays slim:
one client library and one outbound connection.

**Rejected:** Kafka (heavy JVM broker; per-partition offsets let one stuck command
block others; per-device addressing has to be faked). **Runner-up:** RabbitMQ
(per-message acks and good .NET support, but a heavier server and less natural
per-agent permissions).

**Supersedes:** agents connecting to the core over WebSocket or long-poll.

To confirm in a Phase 0.5 spike before building on it ([roadmap.md](roadmap.md)).

## D-007: no external BPM product

Camunda, Zeebe or Temporal would add a large operational burden for a handful of
machines. A small engine over the core database (a state column, transition
definitions, an append-only event table, timers as rows) covers the need.

## D-008: database is the record, bus is transport

Asking "what state is this command in?" always goes to the core database. Streams
are buffers and trails. The bus can be rebuilt from nothing without losing state.

## D-009: at-least-once with idempotent effects

Exactly-once delivery is not available end to end. Instead: a transactional outbox
in the core, stream dedup on publish, a dedup store in the agent, handlers that
check real state first, and idempotent event application in the core. See
[architecture/messaging.md](architecture/messaging.md).

## D-010: local policy enforcement

A pinned process can restart at any time, and the core or bus may be down when it
does. The agent therefore holds active policies and enforces them itself,
including ending suspensions on time, and reports conformance. Removing or
suspending a policy restores the original state.

## D-011: DevTools-shaped docs

The owner will register netman in DevTools, where documentation lives in a
knowledge base (business, product, services, features, decisions, questions).
These docs use that shape so they import directly. Once registered, DevTools is
the record and this folder becomes a read-only export.

## D-012: Mermaid `.mmd` diagrams

Diagrams are text, diff well, and render in common viewers. Each diagram is one
`.mmd` file; documents link to it rather than embedding a copy.
