# Open questions

Choices that are the owner's. Each lists the options, the one recommended and
why. An answer becomes a decision in [decisions.md](decisions.md).

| ID | Question | Recommended | Blocks |
|---|---|---|---|
| Q-001 | What is the bus called? | keep "the bus" until a name sticks | nothing |
| Q-002 | Which database does the core use? | Postgres | Phase 1 |
| Q-003 | How are agent bus credentials issued and revoked? | Decentralised JWTs signed by the core | Phase 0.5 spike |
| Q-004 | One repository or separate core and agent repositories? | One repository (monorepo) | Phase 1 |
| Q-005 | Is there ever a general "run this script" command? | No, typed commands only | Phase 2 |
| Q-006 | How does the owner sign in to the portal? | Tailscale identity through `tailscale serve` | Phase 1 |
| Q-007 | Which web stack for the core? | FastAPI on asyncio | Phase 1 |
| Q-008 | What footprint must the agent stay under? | 50 MB idle working set, under 1% idle CPU | Phase 1 |
| Q-009 | Which DevTools project type is netman? | sql (if Postgres) | DevTools registration |
| Q-010 | What does a Linux agent run on? | The same C# agent, built for linux-x64 | Later |

## Q-001: name of the bus

The bus needs a name for the portal, the docs and the container. Options: keep it
plain ("the bus", container `netman-bus`), or pick a name. Recommended: stay plain
until a name sticks; renaming touches only the container name and the docs.

## Q-002: core database

| Option | For | Against |
|---|---|---|
| **Postgres** | Row locks for the engine; `jsonb` for payloads; `LISTEN/NOTIFY` to wake the outbox relay; managed by DevTools as a sql project (schema journal, migrations) | One more container on TrueNAS |
| SQLite | Zero ops, one file | A single writer; weaker fit for the engine's concurrent transitions; DevTools cannot manage it as a sql project |

Recommended: **Postgres**.

## Q-003: agent bus credentials

| Option | How | For | Against |
|---|---|---|---|
| **Decentralised JWTs** | The core holds an account signing key and mints a user JWT per agent at enrollment; revocation through the account's revocation list | Standard NATS model; no server reload; per-agent permissions inside the JWT | Learning `nsc` and the operator/account setup |
| Auth callout | The bus asks the core to authorise every connection | Revocation is instant from the core database | The core must be up for any agent to connect |
| Static users | Users and permissions in the server config, reloaded on change | Simplest | Config reloads on every enrollment; credentials in a file |

Recommended: **decentralised JWTs**. Confirm in the spike.

## Q-004: repository layout

The first plan put the agent in its own repository. With a shared wire contract,
one repository keeps the contract, the core and the agent versioned together:

```
netman/
  app/          Phase 0 dashboard (until folded into core)
  core/         Python core
  agent/        C# agent (solution, projects, tests)
  contract/     JSON schemas for every message type, tested by both sides
  deploy/       compose files for core, bus, database
  docs/
```

Recommended: **one repository**. The repository is public; that is fine for code
with no secrets.

## Q-005: a general script command

A `script.run` type would make netman a remote shell: maximum flexibility, and the
most dangerous thing a stolen core credential could do. Recommended: **no**. Add a
typed command (a new slice) for each real need. Revisit only with signed scripts
and an allowlist.

## Q-006: portal sign-in

| Option | For | Against |
|---|---|---|
| **Tailscale identity** (`tailscale serve` in front of the core, which passes the user's identity; the core allows a list of identities) | No passwords; ties portal access to tailnet membership | Depends on `tailscale serve` on the host |
| Local account (password + optional TOTP) | Independent of Tailscale features | A password to manage |

Recommended: **Tailscale identity**, with a re-confirm step for high-impact actions.

## Q-007: core web stack

Phase 0 is stdlib `http.server`. The core needs asyncio for `nats-py`, server-sent
events and many concurrent consumers. Recommended: **FastAPI** (Starlette +
uvicorn). Alternative: plain Starlette or aiohttp.

## Q-008: agent footprint targets

Proposed: idle working set under **50 MB**, idle CPU under **1%**, one
self-contained exe (trimmed). A self-contained .NET single file is larger on disk
than a native binary; size on disk is not targeted, only runtime footprint.
Confirm or adjust.

## Q-009: DevTools project type

DevTools types: unmanaged, sql, ef, automation. With Postgres, **sql** lets DevTools
manage the core's schema through its journal. The C# agent has no database of its
own (its dedup store is a local file), so it needs no ef capability.

## Q-010: Linux agent

The first plan said a Python + `psutil` agent for Linux. .NET runs on Linux too, so
the same C# agent can be built for `linux-x64` with Linux handlers per slice
(systemd instead of the Service Control Manager, apt or flatpak instead of winget).
Recommended: **one C# codebase**; one contract implementation instead of two.
