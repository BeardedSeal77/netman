# Vertical slices

Each capability is built as a **vertical slice**: one unit that cuts from the
portal down through the core, across the bus, into the agent. Shared mechanics sit
underneath as **horizontal infrastructure** that no slice reimplements and that
knows nothing about any specific capability.

Diagram: [vertical-slices.mmd](../diagrams/vertical-slices.mmd).

## Anatomy of a slice

| Layer | Lives in | Example (service control) |
|---|---|---|
| UI panel | core, web | "Services" tab on a device page |
| API endpoints | core, web adapter | `POST /api/agents/{id}/services/{name}/restart` |
| Slice service | core, application layer | validates, checks the agent advertises the capability, creates the Command through the engine |
| Message types | wire contract | `service.list`, `service.start`, `service.stop`, `service.restart`, `service.set_start_type` |
| Projections | core | latest service list per agent, from inventory and results |
| Agent handler | agent | `ServiceHandler` implementing the same message types |
| Tests | both | contract tests on the message schemas; handler tests on the agent |
| Feature doc | docs | [features/service-control.md](../features/service-control.md) |

## Horizontal infrastructure

Shared, capability-agnostic, built once:

| Piece | Responsibility |
|---|---|
| State machine engine | definitions, transitions, persistence, event history ([state-machines.md](state-machines.md)) |
| Bus client + outbox | publishing after commit, consuming results, telemetry, inventory, advisories |
| Identity and permissions | enrollment, per-agent bus users, kill switch ([security.md](security.md)) |
| Audit | every transition and owner action, queryable |
| Timers and scheduler | deadlines, suspensions, retries, scheduled actions |
| Wake-on-LAN | UDP broadcast from the core host |
| Agent host | connection, dispatcher, dedup store, publisher (the agent-side equivalent) |

## Rules

1. **A slice depends on infrastructure, never on another slice.** If two slices
   need the same thing, it moves down into infrastructure.
2. **The engine never contains capability logic.** It moves states; slices decide
   what a command means.
3. **A slice owns its message types.** Types are namespaced by slice (`service.*`,
   `app.*`, `startup.*`, `policy.*`) and published under the slice's subject
   (`fleet.cmd.<agent>.service`).
4. **Capability negotiation.** The agent advertises the slices and contract
   versions it supports in its inventory. The core refuses to create a command the
   agent cannot handle, instead of letting it be REJECTED later.
5. **One slice, one folder, both sides.** `core/slices/service_control/` and
   `agent/Slices/ServiceControl/` (layout pending
   [Q-004](../questions.md)).

## Adding a capability

1. Write the feature document in `docs/features/`.
2. Define the message types and JSON schemas in the wire contract, with a version.
3. Core: slice module (service, API routes, projections), UI panel.
4. Agent: handler implementing the types; advertise it in inventory.
5. Contract tests both sides; handler tests on the agent.
6. Nothing in the engine, the bus setup or the security model changes. If it has
   to, that is an infrastructure change and gets its own decision.

## Slice catalogue

| Slice | Subject suffix | Types | Phase |
|---|---|---|---|
| enrollment | (request/reply `fleet.enroll`) | `enroll.request` | 1 |
| telemetry | `fleet.tel.<agent>.*` | samples (no commands) | 1 |
| inventory | `fleet.inv.<agent>.*` | snapshots, `inventory.refresh` | 1 |
| service_control | `.service` | `service.*` | 2 |
| cpu_policy | `.policy` | `policy.apply`, `policy.suspend`, `policy.resume`, `policy.remove` | 2 |
| app_mgmt | `.app` | `app.list`, `app.install`, `app.upgrade`, `app.uninstall` | 3 |
| startup_mgmt | `.startup` | `startup.list`, `startup.enable`, `startup.disable` | 3 |
| monitoring | `.monitor` | `monitor.processes`, `monitor.connections` | 3 |
| self_update | `.agent` | `agent.update` | 4 |
| wol | none (core only) | | 0 |
