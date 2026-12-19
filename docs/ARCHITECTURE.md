# netman — Architecture

netman started as a Wake-on-LAN / device dashboard. Its target is a self-hosted
**fleet management system** — "our own Intune" / RMM — for a small, personally
owned set of machines. This document describes where it's going; see
[ROADMAP.md](ROADMAP.md) for what's built versus planned.

## Two components

```
        ┌─────────────────────────────────────────────┐
        │  Controller + Web UI  (netman)               │
        │  Python, runs on the always-on TrueNAS box   │
        │  • device/agent registry                     │
        │  • command queue + results                   │
        │  • telemetry store + dashboards              │
        │  • WOL sender (LAN broadcast)                │
        └───────────────▲───────────────▲─────────────┘
                        │ outbound,      │
                        │ over Tailscale │
        ┌───────────────┴──────┐ ┌───────┴──────────────┐
        │  Agent (Windows)     │ │  Agent (Windows)     │   … per machine
        │  C# .NET service,    │ │  C# .NET service     │
        │  runs as SYSTEM      │ │                      │
        └──────────────────────┘ └──────────────────────┘
```

- **Controller** — the existing `netman` Python app, extended with an API, a
  device/agent registry, a command queue and telemetry storage. It is the only
  place a human interacts with the fleet.
- **Agent** — a privileged service on each managed machine. It enrolls with the
  controller, sends telemetry, and executes commands the controller queues for it.
  The Windows agent is **C# / .NET** (see [AGENT.md](AGENT.md)); Linux hosts can
  run an equivalent agent speaking the same protocol.

## Communication model

- The **agent always connects outbound** to the controller (WebSocket, or
  long-poll as a fallback). Consequences:
  - no inbound firewall holes or port-forwards on managed machines,
  - works behind NAT,
  - the controller never has to "reach into" a machine.
- Transport runs **over Tailscale** between agent and controller — encrypted,
  identity-bound, and off the public internet.
- The controller holds a **per-agent command queue**. The agent pulls commands,
  executes them, and reports results/acks. Telemetry is pushed on a heartbeat.
- **WOL is the one controller-side action** (it targets machines that are *off*,
  so no agent is running) — the controller sends the magic packet on the LAN.

## Security model (non-negotiable)

The agent runs as **SYSTEM** and can install/uninstall software, change startup
items, and start/stop services — i.e. it is **full remote administration of the
fleet**. If the controller is compromised, every machine is. Therefore:

- **Tailscale-only. Never exposed to the public internet.**
- **Enrollment** uses a one-time token; each agent then holds a persistent,
  revocable identity/credential.
- **Agent ↔ controller is mutually authenticated** (token or mTLS).
- **Commands are authorized and auditable** — every command and its result is
  logged with who/what/when on both ends.
- **Least privilege where practical**, and a clear kill switch (disable/revoke an
  agent from the controller).

This is legitimate self-administration of personally owned machines; it simply has
to be built security-first from day one, not bolted on later.

## Data model (sketch)

| Entity | Purpose |
|---|---|
| `device` | A machine: name, MACs, IPs, Tailscale name, WOL info |
| `agent` | An enrolled agent instance bound to a device: identity, last-seen, version |
| `telemetry` | Time-stamped samples: CPU %, RAM, net I/O, disk, uptime |
| `command` | A queued action for an agent: type, args, state, result, timestamps |
| `policy` | A desired-state setting applied to one or many agents (e.g. CPU affinity) |

## Relationship to the current app

Today netman is **Phase 0**: a stdlib Python dashboard that pings devices and sends
WOL. The reachability dot becomes **real agent status** once agents report in, and
WOL stays a controller-side capability. Nothing in this document changes how the
current WOL dashboard is deployed (see the main [README](../README.md)).
