# Roadmap

From a Wake-on-LAN dashboard to a self-hosted fleet manager. Feature driven:
ordered goals, no dates. Each phase has exit criteria; the next phase starts when
they are met.

Diagram: [roadmap.mmd](diagrams/roadmap.mmd).

## Phase 0: WOL / device dashboard (built)

- Stdlib Python dashboard: device list, reachability dot, Wake button.
- Deployed through Portainer from this repository on TrueNAS, host networking.

## Phase 0.5: bus spike

Prove the transport before building on it. Throwaway code.

- NATS with JetStream as a container on TrueNAS, bound to the Tailscale address,
  with TLS.
- A tiny C# console consumer (`NATS.Net`) and a tiny Python publisher (`nats-py`).
- Exercise: durable pull consumer, ack, nak with delay, in-progress, term,
  redelivery after a killed consumer, max-deliveries advisory, `Nats-Msg-Id` dedup,
  presence through KV TTL, object store read.
- Try the credential model from [Q-003](questions.md) and the agent permission list
  from [security.md](architecture/security.md).

**Exit:** every *(spike)* value in the docs is confirmed or corrected; Q-003
answered.

## Phase 1: core and agent skeleton

- Repository layout per [Q-004](questions.md); core database per [Q-002](questions.md).
- Core: engine with the Agent lifecycle and Command machines, outbox relay,
  consumers, presence watcher, timer worker, API, portal shell, sign-in per
  [Q-006](questions.md).
- Agent: Windows service, connection manager, enrollment, presence, telemetry,
  inventory (including capabilities), dispatcher with dedup store (no command
  slices yet beyond `inventory.refresh`).
- Phase 0's device list and WOL move into the core.
- Features: [enrollment](features/enrollment.md),
  [presence and telemetry](features/presence-and-telemetry.md),
  [inventory](features/inventory.md), [Wake-on-LAN](features/wake-on-lan.md).

**Exit:** the desktop is enrolled and shows live telemetry and inventory, and the
Phase 0 container is retired.

## Phase 2: commands and the first policy

- [Service control](features/service-control.md): the first command slice, proving
  the full command path including cancel, deadline and redelivery.
- [CPU affinity policy](features/cpu-affinity-policy.md): the Policy assignment
  machine, local enforcement, suspend for a simulation.
- Kill switch and revoke in the portal.

**Exit:** the WSL VM is pinned by policy and can be lifted from the portal; the
kill switch is tested.

## Phase 3: app and startup management

- [App management](features/app-management.md) through winget.
- [Startup management](features/startup-management.md), an Autoruns subset.
- [Process and network monitoring](features/process-and-network-monitoring.md).

**Exit:** routine app removal and startup clean-up are done from the portal.

## Phase 4: fleet

- [Fleet rollouts](features/fleet-rollouts.md): the saga, scheduling, basic alerts.
- [Agent self-update](features/agent-self-update.md).
- More machines; Linux agent if needed ([Q-010](questions.md)).

## Every phase: security

Tailscale-only; per-agent scoped bus identities; authorised, audited commands; a
working kill switch; no secrets in the repository. See
[architecture/security.md](architecture/security.md).

## Later ideas (not planned)

- Smart-home devices on the same bus, through NATS's MQTT support
  ([business.md](business.md) BR-10).
- Wake through a peer agent for machines on another LAN segment.
- Leftover cleanup after uninstall, as an explicit command.
