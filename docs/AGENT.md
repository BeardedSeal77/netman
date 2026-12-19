# netman — Machine Agent (C# / .NET)

The agent is the privileged service on each managed machine. It enrolls with the
controller, streams telemetry, and executes commands. This document covers the
Windows agent; see [ARCHITECTURE.md](ARCHITECTURE.md) for the whole system.

## Why C# / .NET (for the Windows agent)

| Need | C# / .NET | Python |
|---|---|---|
| Run as a Windows **service** | **Native** (`BackgroundService` + SCM), no wrapper | needs pywin32 / NSSM wrapper |
| Services, registry/startup, affinity, perf counters | **Native** Win32/WMI APIs | via pywin32 / `psutil` (clunkier for deep mgmt) |
| Packaging | **single self-contained `.exe`** (`dotnet publish -p:PublishSingleFile`) | PyInstaller (heavier, more AV friction) |
| Antivirus friction | Lower | Higher (packed interpreter) |

**Decision:** the Windows agent is **C# / .NET**. The controller stays **Python**
(netman). A Linux agent, if/when needed, can be Python + `psutil` speaking the same
protocol — the wire protocol is language-agnostic.

## Responsibilities

1. **Enroll** with the controller using a one-time token; store a persistent,
   revocable identity.
2. **Heartbeat + telemetry** — push CPU %, RAM, network I/O, disk, uptime on an
   interval.
3. **Pull and execute commands**, reporting result + ack for each.
4. **Report inventory** — OS, hardware, installed apps, services, startup items.

## Capabilities (built up over the phases)

- **Service control** — list / start / stop / restart / set start-type.
- **CPU affinity & priority policy** — the reborn home of the old WSL E-core
  pinner. Instead of a standalone watcher, the agent enforces an affinity/priority
  *policy* (e.g. "keep VmmemWSL on the E-cores, BelowNormal") and can lift it on
  demand (e.g. free all cores for a long simulation).
- **App management** — install / uninstall / upgrade / list via `winget`.
- **Startup management** — view/enable/disable Run keys, Startup folder, and
  scheduled tasks (an Autoruns-style subset).
- **Monitoring** — processes, per-process CPU/RAM, network usage.
- **Wake targets** — the machine's own MAC(s) for the controller's WOL.

## Enrollment flow

```
operator (web UI) ──issues──► one-time enrollment token
agent ──register(token, machine info)──► controller
controller ──issues──► agent identity + credential (revocable)
agent ──heartbeat/telemetry/commands──► controller   (recurring, authenticated)
```

## Command execution

- The agent **pulls** commands from its controller queue over the outbound
  connection; nothing is pushed into the machine from outside.
- Each command is **authorized and logged** on both ends; the agent returns a
  structured result (exit status, output, error).
- Long-running commands stream progress; the agent is **idempotent** where it can
  be (re-applying a policy is safe).

## Security

- Runs as **SYSTEM** — treat it as such. Config and logs live under
  `C:\ProgramData\netman-agent\`.
- **Mutually authenticated** to the controller (token or mTLS); **Tailscale-only**.
- **Full audit log** of every command and policy change.
- **Revocable**: the controller can disable an agent; the agent honors a kill
  switch and stops acting on commands.
- Commands that install/uninstall or change startup are **high-impact** — they are
  authorized server-side and recorded.

## Build & deploy (target)

- `dotnet publish -c Release -r win-x64 --self-contained -p:PublishSingleFile=true`
  → a single `.exe`, no .NET runtime install required on the target.
- Install as a Windows service (`New-Service` / `sc create`), start-type Automatic,
  with SCM auto-recovery.
- Self-update mechanism is a later phase (controller ships a new build; agent
  swaps and restarts).

## Cross-platform note

The protocol — enroll, heartbeat, telemetry, command pull/result — is independent
of the agent's language. Windows: C#. Linux/TrueNAS: a Python + `psutil` agent can
implement the same contract.
