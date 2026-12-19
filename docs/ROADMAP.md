# netman — Roadmap

From a Wake-on-LAN dashboard to a self-hosted fleet manager. See
[ARCHITECTURE.md](ARCHITECTURE.md) for the design and [AGENT.md](AGENT.md) for the
agent.

## Phase 0 — WOL / device dashboard ✅ (current)

- Stdlib Python dashboard: device list, reachability dot, WOL button.
- Deployed via Portainer (Git repo) on TrueNAS, host networking.

## Phase 1 — Agent enroll + telemetry

- C# Windows agent: enroll with the controller, heartbeat, push CPU/RAM/net/disk.
- Controller: agent registry + telemetry store + API.
- Web UI: live device cards backed by **real agent status** (not just ping).

## Phase 2 — Command execution

- Service control (start/stop/restart/start-type).
- **CPU affinity / priority policy** — the WSL E-core pin returns as a managed
  policy (apply, and lift it to free all cores for a long sim).
- WOL wired through the controller UI alongside agent actions.

## Phase 3 — App & startup management

- App management via `winget`: install / uninstall / upgrade / list.
- Startup management (Autoruns-style subset): Run keys, Startup folder, scheduled
  tasks — view / enable / disable.
- Process & network monitoring views.

## Phase 4 — Fleet policies & scheduling

- Apply settings/policies across many machines at once.
- Scheduled actions and basic alerting (offline, resource thresholds).
- Agent self-update.

## Cross-cutting — Security (every phase)

Tailscale-only; enrollment tokens + revocable agent identity; mutually
authenticated agent ↔ controller; authorized, audited commands; a working kill
switch. The agent runs as SYSTEM, so this is not optional — see the security
sections in [ARCHITECTURE.md](ARCHITECTURE.md) and [AGENT.md](AGENT.md).
