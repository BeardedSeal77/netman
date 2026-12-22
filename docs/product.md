# Product

What netman is, what it is not, and the words used throughout these docs.

## What it is

netman is three pieces:

| Piece | Runs on | Language | Role |
|---|---|---|---|
| **netman core** | TrueNAS (container) | Python | The portal, the API and the engine. Owns all state. The only place a human interacts with the fleet. |
| **the bus** | TrueNAS (container) | NATS JetStream | Durable messaging between core and agents: queues, consumers, acks, redelivery. |
| **netman-agent** | each managed machine | C# / .NET | A Windows service running as SYSTEM. Executes commands, enforces policies, reports telemetry and inventory. |

Wake-on-LAN is the one capability that needs no agent: the core sends the magic
packet itself, because the target machine is off.

Diagram: [system-context.mmd](diagrams/system-context.mmd).

## What it is not

- **Not internet-facing.** It is reached over Tailscale only.
- **Not multi-tenant.** One owner, one fleet.
- **Not a phone MDM.** Phones and tablets are out of scope.
- **Not a remote shell.** Agents execute typed commands from a fixed catalogue,
  not arbitrary scripts (pending [Q-005](questions.md)).
- **Not a monitoring system of record.** Telemetry is kept for days, for live
  views and simple alerts, not for long-term capacity planning.

## Capabilities

Each capability is a vertical slice (see
[architecture/vertical-slices.md](architecture/vertical-slices.md)) and has its
own feature document in [features/](features/).

| Capability | Agent needed | Phase |
|---|---|---|
| Wake-on-LAN | no | 0 |
| Enrollment | yes | 1 |
| Presence and telemetry | yes | 1 |
| Inventory | yes | 1 |
| Service control | yes | 2 |
| CPU affinity policy | yes | 2 |
| App management (winget) | yes | 3 |
| Startup management | yes | 3 |
| Process and network monitoring | yes | 3 |
| Fleet rollouts | yes | 4 |
| Agent self-update | yes | 4 |

## Naming

| Thing | Name |
|---|---|
| The platform | netman |
| The portal, API and engine | netman core |
| The on-machine agent | netman-agent |
| The message bus | not named yet: "the bus" until the owner picks a name ([Q-001](questions.md)) |

## Glossary

| Term | Meaning |
|---|---|
| **Agent** | One installed netman-agent, bound to one device, with its own identity. |
| **Device** | A machine netman knows about, enrolled or not (WOL works without an agent). |
| **Command** | One typed action for one agent, such as `service.restart`. Has a state machine. |
| **Result** | The agent's report of how a command ended: ok, error, rejected or cancelled. |
| **Policy** | A desired state, such as "the WSL VM runs on the E-cores". |
| **Assignment** | One policy applied to one agent. Has a state machine. |
| **Rollout** | One action across many agents, in waves. A saga over child commands. |
| **Slice** | One capability, built top to bottom: UI, API, slice service, messages, agent handler. |
| **Presence** | Whether an agent is connected right now, from a short-TTL key it refreshes. |
| **Outbox** | The core's table of messages waiting to be published, written in the same transaction as the state change. |
| **Dedup store** | The agent's local record of command ids it has started or finished, which makes redelivery safe. |
| **Wire contract** | The message envelopes and schemas core and agent agree on, versioned. |
| **Kill switch** | Disabling an agent: its bus credential is suspended and it stops acting. |
