# netman documentation

netman began as a Wake-on-LAN dashboard. It is becoming a self-hosted **fleet
manager** for a small set of personally owned machines: one portal that can wake,
watch and administer every machine, through a slim agent on each one and a
message bus between them.

These docs describe the target design. [roadmap.md](roadmap.md) says what is
built and what is planned.

## Reading order

| # | Document | What it covers |
|---|---|---|
| 1 | [business.md](business.md) | Why netman exists: requirements, objectives, KPIs, obligations |
| 2 | [product.md](product.md) | What netman is: scope, non-goals, components, glossary |
| 3 | [architecture/overview.md](architecture/overview.md) | The whole system on one page |
| 4 | [architecture/state-machines.md](architecture/state-machines.md) | The engine: Command, Agent, Policy and Rollout state machines |
| 5 | [architecture/vertical-slices.md](architecture/vertical-slices.md) | How capabilities are built, top to bottom |
| 6 | [architecture/messaging.md](architecture/messaging.md) | The bus: streams, subjects, consumers, acks, the wire contract |
| 7 | [architecture/security.md](architecture/security.md) | Threat model, identity, permissions, audit, kill switch |
| 8 | [architecture/data-model.md](architecture/data-model.md) | The core database, the system of record |
| 9 | [services/core.md](services/core.md) | Service: netman core (Python portal, API and engine) |
| 10 | [services/agent.md](services/agent.md) | Service: netman-agent (C# Windows service) |
| 11 | [services/bus.md](services/bus.md) | Service: the bus (NATS JetStream on TrueNAS) |
| 12 | [features/](features/) | One document per capability (each is a vertical slice) |
| 13 | [decisions.md](decisions.md) | Rulings made, with who and why |
| 14 | [questions.md](questions.md) | Open choices waiting on the owner |
| 15 | [roadmap.md](roadmap.md) | Phases, with exit criteria |

## Features

| Feature | Phase | Document |
|---|---|---|
| Wake-on-LAN | 0 (built) | [features/wake-on-lan.md](features/wake-on-lan.md) |
| Enrollment | 1 | [features/enrollment.md](features/enrollment.md) |
| Presence and telemetry | 1 | [features/presence-and-telemetry.md](features/presence-and-telemetry.md) |
| Inventory | 1 | [features/inventory.md](features/inventory.md) |
| Service control | 2 | [features/service-control.md](features/service-control.md) |
| CPU affinity policy | 2 | [features/cpu-affinity-policy.md](features/cpu-affinity-policy.md) |
| App management | 3 | [features/app-management.md](features/app-management.md) |
| Startup management | 3 | [features/startup-management.md](features/startup-management.md) |
| Process and network monitoring | 3 | [features/process-and-network-monitoring.md](features/process-and-network-monitoring.md) |
| Fleet rollouts | 4 | [features/fleet-rollouts.md](features/fleet-rollouts.md) |
| Agent self-update | 4 | [features/agent-self-update.md](features/agent-self-update.md) |

## Diagrams

Every diagram is a Mermaid source file in [diagrams/](diagrams/) (`.mmd`). The
`.mmd` file is the single source; documents link to it rather than copying it.
Open one with any Mermaid viewer (the VS Code Mermaid extension, or paste it into
mermaid.live).

| Diagram | Shows |
|---|---|
| [system-context.mmd](diagrams/system-context.mmd) | Who talks to whom, and in which direction |
| [deployment.mmd](diagrams/deployment.mmd) | Where each piece runs |
| [vertical-slices.mmd](diagrams/vertical-slices.mmd) | Slices over shared infrastructure |
| [command-state.mmd](diagrams/command-state.mmd) | Command state machine |
| [agent-lifecycle-state.mmd](diagrams/agent-lifecycle-state.mmd) | Agent lifecycle state machine |
| [policy-state.mmd](diagrams/policy-state.mmd) | Policy assignment state machine |
| [rollout-saga-state.mmd](diagrams/rollout-saga-state.mmd) | Fleet rollout saga |
| [bus-topology.mmd](diagrams/bus-topology.mmd) | Streams, subjects, consumers, KV |
| [enrollment-sequence.mmd](diagrams/enrollment-sequence.mmd) | Enrolling a machine |
| [command-sequence.mmd](diagrams/command-sequence.mmd) | One command end to end |
| [redelivery-sequence.mmd](diagrams/redelivery-sequence.mmd) | The crash window and idempotency |
| [data-model.mmd](diagrams/data-model.mmd) | Core database entities |
| [core-architecture.mmd](diagrams/core-architecture.mmd) | Core: ports and adapters |
| [agent-architecture.mmd](diagrams/agent-architecture.mmd) | Inside the agent |
| [roadmap.mmd](diagrams/roadmap.mmd) | Phases |

## How these docs are organised

The layout follows the knowledge-base structure of DevTools, the owner's project
system: **business, then product, then each service, then each feature**, with
**decisions** (rulings, with who and why) and **questions** (open choices for the
owner) kept apart. When netman is registered in DevTools, these documents are
imported into its knowledge base and DevTools becomes the record. From then on,
this folder is a read-only export.

## Ground rules

- **This repository is public.** No real MAC addresses, IP addresses, hostnames,
  tokens or credentials appear in these docs. Real values live in the deploy
  environment only.
- **The docs state the goal; the code is the truth; the roadmap is the gap.**
