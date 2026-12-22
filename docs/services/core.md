# Service: netman core

The portal, the API and the engine, in one Python service on the TrueNAS host. It
owns every piece of state and is the only thing a human interacts with.

Diagram: [core-architecture.mmd](../diagrams/core-architecture.mmd).

## Responsibilities

- Serve the portal and the HTTP API (over Tailscale only).
- Run the state-machine engine: Command, Agent lifecycle, Policy assignment, and
  later Rollout ([state-machines.md](../architecture/state-machines.md)).
- Publish through the transactional outbox; consume results, telemetry, inventory,
  presence and JetStream advisories.
- Enroll agents and issue their bus credentials.
- Fire timers: deadlines, suspensions, retries, schedules.
- Send Wake-on-LAN packets on the LAN.
- Keep the audit trail.

## Structure: ports and adapters

Dependencies point inward. The domain has no I/O and is tested without a database
or a bus.

| Layer | Contains |
|---|---|
| Domain | Entities, the state-machine engine and definitions, the wire-contract types and schemas |
| Application | One module per slice: `enrollment`, `telemetry`, `inventory`, `service_control`, `cpu_policy`, `app_mgmt`, `startup_mgmt`, `monitoring`, `wol` |
| Ports | `CommandStore`, `Outbox`, `BusPublisher`, `CredentialIssuer`, `Clock`, `AuditLog` |
| Driving adapters | Web UI and HTTP API, bus consumers, timer worker |
| Driven adapters | Postgres, the `nats-py` client, a UDP broadcast socket |

## Runtime

One process, asyncio:

| Task | Does |
|---|---|
| Web server | Portal + API; live updates to the browser (server-sent events) |
| Outbox relay | Publishes unpublished outbox rows in order, marks them on PubAck, retries with backoff |
| Results consumer | `core_results`: turns agent events into engine events |
| Telemetry consumer | `core_telemetry`: batches samples into the database |
| Inventory consumer | `core_inventory`: upserts snapshots, updates capability projections |
| Presence watcher | Watches the `presence` KV bucket: ONLINE / OFFLINE |
| Advisory listener | Max-deliveries and other JetStream advisories: engine events |
| Timer worker | Fires due timers (deadlines, suspensions, retries) as engine events |

A second core process is not planned. If it ever is, the outbox relay and timer
worker need leader election; the engine itself is already safe because every
transition takes a row lock.

## API sketch

| Method and path | Purpose |
|---|---|
| `GET /api/devices` | Devices with agent state, presence and latest telemetry |
| `POST /api/devices/{id}/wake` | Send Wake-on-LAN |
| `POST /api/devices/{id}/enrollment-tokens` | Create a one-time token (shown once) |
| `GET /api/agents/{id}` | Agent detail, capabilities, inventory |
| `POST /api/agents/{id}/disable` / `enable` / `revoke` | Kill switch and revocation |
| `POST /api/agents/{id}/commands` | Create a command (`type`, `payload`, `deadline`) |
| `GET /api/commands/{id}` | Command with its full event history |
| `POST /api/commands/{id}/cancel` | Cancel |
| `GET/POST /api/policies`, `POST /api/policies/{id}/assign` | Policies and assignments |
| `POST /api/assignments/{id}/suspend` / `resume` | Lift or restore a policy |
| `GET /api/events` | Server-sent events stream for live updates |

Slices add their own routes under these (for example
`POST /api/agents/{id}/services/{name}/restart`) as thin wrappers that create the
right command.

## Technology

| Concern | Choice |
|---|---|
| Language | Python 3.12 |
| Web | to decide ([Q-007](../questions.md)); FastAPI recommended because `nats-py` is asyncio |
| Bus client | `nats-py` (official, JetStream and KV) |
| Database | to decide ([Q-002](../questions.md)); Postgres recommended |
| Packaging | Docker image, deployed from this repository through Portainer, like Phase 0 |
| Network | Host network (Wake-on-LAN needs LAN broadcast), bound to the Tailscale address |

## Relationship to Phase 0

Today's `app/` is a stdlib dashboard that pings devices and sends WOL. In Phase 1
its WOL logic and device list move into the core's `wol` slice and `device`
table, and the reachability dot becomes real presence from agents. Until then the
Phase 0 app keeps running unchanged.
