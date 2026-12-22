# Service: the bus

NATS server with JetStream, one container on the TrueNAS host. It carries every
message between the core and the agents. It is transport only; the core database
holds the truth.

The bus has no name yet ([Q-001](../questions.md)).

## Why NATS JetStream

| Option | Verdict |
|---|---|
| **NATS + JetStream** | Chosen. A single small Go binary with a small memory footprint; durable streams, durable consumers, per-message acks, redelivery, dedup, KV; subject-based addressing and per-user subject permissions fit per-agent isolation; official clients for .NET and Python. |
| Kafka | Rejected. JVM broker, heavy for a homelab; offset commits per partition mean one stuck command blocks the ones behind it; per-device addressing must be faked with topics or keys. |
| RabbitMQ | Runner-up. Mature, per-message acks, excellent .NET support; heavier server (Erlang); per-agent permissions and request/reply less natural than subjects. |
| MQTT broker | Not as the core transport (weaker delivery semantics), but NATS can accept MQTT connections later for smart-home devices ([business.md](../business.md) BR-10). |

Decision: [decisions.md](../decisions.md) D-006.

## Deployment

| Item | Value |
|---|---|
| Image | official `nats` image, pinned version |
| Mode | single server (no cluster at this scale) |
| JetStream storage | file storage on a dedicated TrueNAS dataset |
| Client port | bound to the host's Tailscale address only, TLS |
| Monitoring port | localhost only |
| Config | from the deploy environment; no secrets in the repository |
| Stream and consumer setup | created by the core at start-up (idempotent), not by hand |

## Configuration outline *(spike)*

```
server_name: netman-bus
listen: <tailscale-ip>:4222
http: 127.0.0.1:8222

jetstream {
  store_dir: /data/jetstream
  max_file_store: 10GB
  max_memory_store: 256MB
}

tls { cert_file: ..., key_file: ... }

# accounts / users: per Q-003
```

## Operations

| Task | How |
|---|---|
| Health | `/healthz` on the monitoring port; the core shows bus status in the portal |
| Inspect streams and consumers | `nats` CLI from the TrueNAS host |
| Backup | The core database is the record. JetStream data is a buffer: snapshot the dataset with the rest of TrueNAS, no special backup |
| Upgrade | Pin and bump the image; JetStream state survives restarts |
| Rebuild from nothing | Start an empty bus; the core recreates streams and consumers; pending commands are republished from the outbox; agents reconnect |

## Limits worth knowing

- Work-queue streams require non-overlapping consumer filters: one consumer per
  agent per stream, which the design already has.
- The duplicate window bounds stream-level dedup (2 minutes proposed). A publish
  retried later than that is caught by the agent's dedup store instead.
- A single server is a single point of failure for new commands. Agents keep
  enforcing policies and buffer telemetry while it is down; commands wait in the
  core's outbox.
