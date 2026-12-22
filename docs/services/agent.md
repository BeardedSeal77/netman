# Service: netman-agent

The privileged service on each managed machine. It connects outbound to the bus,
executes typed commands, enforces policies locally, and reports telemetry,
inventory and results. This document covers the Windows agent.

Diagram: [agent-architecture.mmd](../diagrams/agent-architecture.mmd).

## Why C# / .NET

| Need | C# / .NET | Python |
|---|---|---|
| Run as a Windows service | Native (`BackgroundService` + Service Control Manager) | needs pywin32 or a wrapper |
| Services, registry, startup items, affinity, perf counters | Native Win32 / WMI APIs | via pywin32 and `psutil`, clunkier |
| Packaging | One self-contained `.exe` | PyInstaller: heavier, more antivirus friction |
| Bus client | `NATS.Net` (official, JetStream + KV) | `nats-py` |

Decided in [decisions.md](../decisions.md) D-002. A Linux agent is open
([Q-010](../questions.md)): .NET also runs on Linux, so one codebase may serve both.

## Design goals

- **Slim.** One outbound connection, no listener, no web server, no embedded
  broker. Idle CPU under 1%; idle memory target in [Q-008](../questions.md).
- **Works offline.** Policies keep being enforced when the core or the bus is down.
  Commands simply wait in the stream.
- **Safe to redeliver.** Dedup store plus handlers that check real state first.
- **Does only typed work.** Unknown types are rejected; there is no shell command.

## Inside the agent

| Component | Responsibility |
|---|---|
| Host | .NET Generic Host as a Windows service; start, stop, graceful shutdown |
| Connection manager | `NATS.Net` connection over TLS, reconnect with backoff, loads the protected credential |
| Command dispatcher | Fetches from `agent_<id>`; validates envelope, contract version, deadline and capability; checks the dedup store; routes to a handler; sends ACCEPTED, in-progress acks, RESULT, then the ack |
| Control listener | Fetches from `ctl_<id>`: CANCEL (cancellation token to the running handler), DISABLE (stop fetching commands) |
| Handlers | One per slice: `ServiceHandler`, `PolicyHandler`, `WingetHandler`, `StartupHandler`, `MonitorHandler`, `UpdateHandler` |
| Policy enforcers | Long-running local loops per active policy, such as `AffinityEnforcer` |
| Telemetry collectors | Performance counters and WMI, sampled on an interval |
| Inventory scanner | OS, hardware, apps, services, startup items, own capabilities; on start, on change, and on `inventory.refresh` |
| Presence | Puts `presence.<id>` every 15 s *(spike)* |
| Dedup store | Local, small (SQLite or LiteDB file): command id → STARTED or DONE + stored RESULT; pruned after 14 days |

## Command handling, step by step

1. Fetch the next message from `agent_<id>`.
2. Parse the envelope. Unknown type or unsupported version: publish RESULT
   `rejected`, `term`.
3. Deadline already passed: RESULT `rejected` (`expired`), `term`.
4. Dedup store says DONE: re-publish the stored RESULT, ack, stop.
5. Mark STARTED. Publish ACCEPTED.
6. Run the handler with a cancellation token. Send an in-progress ack every
   `ack_wait / 3` while it runs.
7. Record DONE + RESULT in the dedup store.
8. Publish RESULT and wait for its PubAck.
9. Ack the command (double ack).

A handler that is temporarily unable to run (winget already busy) returns
"retry later": the dispatcher sends `nak` with a delay instead of a RESULT.

## Policies

Policies are pushed as `policy.apply` commands carrying the full desired state
and its version. The agent stores active policies locally, starts an enforcer per
policy, and reports `ENFORCED` or `DRIFT` on `fleet.res.<id>`. Suspensions carry
an end time the agent tracks itself, so a lifted policy comes back even if the
core is unreachable. Removing or suspending a policy **restores** the original
state; it does not just stop enforcing. See
[features/cpu-affinity-policy.md](../features/cpu-affinity-policy.md).

## Files

| Path | Holds | ACL |
|---|---|---|
| `C:\Program Files\netman-agent\netman-agent.exe` | The binary | Administrators write, everyone read |
| `C:\ProgramData\netman-agent\config.json` | Bus URL, agent id, intervals | SYSTEM + Administrators |
| `C:\ProgramData\netman-agent\credential.bin` | Bus credential, DPAPI machine scope | SYSTEM + Administrators |
| `C:\ProgramData\netman-agent\state\` | Dedup store, active policies | SYSTEM + Administrators |
| `C:\ProgramData\netman-agent\logs\` | Rolling local log of every command | SYSTEM + Administrators |

## Build and install

- `dotnet publish -c Release -r win-x64 --self-contained -p:PublishSingleFile=true`
  (trimming to be tried for size; see Q-008).
- Install: copy the exe, create the service (`sc.exe create` or `New-Service`),
  start type Automatic, Service Control Manager recovery set to restart on failure,
  then `netman-agent.exe enroll --token <token> --bus <url>` once.
- Uninstall: stop and delete the service, then remove both folders. Revoke the
  agent in the portal.
- Self-update (Phase 4): see [features/agent-self-update.md](../features/agent-self-update.md).
