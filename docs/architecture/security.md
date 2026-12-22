# Security

The agent runs as SYSTEM and can install software, change startup items and
control services. netman is therefore **full remote administration of every
enrolled machine**. Compromise the core or the bus and you own the fleet. Security
is part of the structure, not a later feature.

## Assets and threats

| Asset | Threat | Control |
|---|---|---|
| The core (it issues commands) | Reached from the internet | Tailscale-only; no port forward; no public DNS |
| The core | Unauthorised owner session | Portal sign-in ([Q-006](../questions.md)); high-impact actions re-confirmed |
| The bus | Anyone on the tailnet connects | TLS; every connection authenticated; no anonymous user |
| An agent's credential | Stolen from a machine | Scoped to that agent's own subjects; DPAPI-protected, SYSTEM-only file; revocable |
| Other agents | A compromised machine attacks its peers | An agent can publish only results/telemetry under its own id and consume only its own commands; it can never publish a command |
| Commands in flight | Forged or replayed | Only the core's user can publish to `fleet.cmd.*`; commands carry an id and deadline; agent dedup + deadline check |
| The agent binary | Swapped for a malicious one | Installed under Program Files (admin-only write); self-update verifies a signature or hash (Phase 4) |
| Arbitrary execution | "Run this script" used as a backdoor | No general shell command type ([Q-005](../questions.md)); typed commands only |
| Audit trail | Tampered with | Append-only event tables; core-only write access; RESULTS stream retained 30 days |

## Network

- Every netman service binds to the Tailscale interface (or to localhost behind
  `tailscale serve`). The NATS client port listens on the host's Tailscale address
  only. The NATS monitoring port is local only.
- Agents connect outbound. Managed machines open no inbound ports.
- Wake-on-LAN is a LAN broadcast from the core host; it carries no commands.

## Identity

| Principal | Credential | Can |
|---|---|---|
| Owner | Portal sign-in ([Q-006](../questions.md)) | Everything in the portal |
| Core | Bus user `core` | Publish commands and control; consume results, telemetry, inventory, advisories; manage streams and consumers |
| Agent `<id>` | Bus user scoped to `<id>`, issued at enrollment | See the permissions below |
| Bootstrap | Shared bootstrap bus user | Only send a request on `fleet.enroll` and receive its reply |
| Enrollment token | Single use, short TTL, stored hashed | Redeemed once, for one device |

How bus users are issued and revoked is open: decentralised JWTs signed by the
core, an auth callout to the core, or static users with a config reload
([Q-003](../questions.md)).

## Agent bus permissions *(spike)*

```
publish:
  fleet.res.<id>
  fleet.tel.<id>.>
  fleet.inv.<id>.>
  $KV.presence.<id>
  $JS.API.CONSUMER.MSG.NEXT.CMD.agent_<id>     # fetch own commands
  $JS.API.CONSUMER.MSG.NEXT.CTL.ctl_<id>
  $JS.ACK.CMD.agent_<id>.>                     # ack own commands
  $JS.ACK.CTL.ctl_<id>.>
subscribe:
  _INBOX_<id>.>                                # private reply inbox prefix
deny everything else
```

The agent cannot create consumers, read other agents' streams, or publish to
`fleet.cmd.*`. The exact list is confirmed in the spike against what `NATS.Net`
needs.

## Authorisation and audit

- Every owner action records the owner identity, the action and the time.
- Every state transition records its cause (`owner`, `agent`, `timer`,
  `advisory`, `system`).
- **High-impact** types (`app.install`, `app.uninstall`, `startup.disable`,
  `policy.apply` on a new policy, `agent.update`, the kill switch) need an explicit
  confirm step in the portal.
- The agent keeps its own local log of every command it ran.

## Kill switch

1. The owner disables an agent in the portal.
2. The core suspends the agent's bus credential, so new connections are refused,
   and publishes DISABLE on `fleet.ctl.<agent>`.
3. A connected agent receiving DISABLE stops fetching commands, cancels running
   work where it can, and keeps only presence and telemetry until re-enabled.
4. Revoke goes further: the credential is deleted and the consumers removed.

## The agent on the machine

- Runs as a Windows service under `LocalSystem` (needed for services, winget for
  all users, and setting affinity on elevation-only processes such as the WSL VM).
- `C:\ProgramData\netman-agent\` holds config, the protected credential, the dedup
  store and logs; its ACL allows SYSTEM and Administrators only.
- The credential is encrypted with DPAPI in machine scope.
- No local listener, no web server, no remote-desktop features.

## Public repository hygiene

The repository is public. Real MAC addresses, IP addresses, hostnames, tokens and
credentials live only in the deploy environment (Portainer stack variables, the
TrueNAS dataset), never in code, docs or examples.
