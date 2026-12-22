# netman

A dead-simple **Wake-on-LAN / device dashboard**. Lists your network devices with a
reachability dot and a **Wake** button per device. The seed of a larger
network / devices / smart-home dashboard, so it's kept clean and extensible.

- **Pure Python standard library** (`http.server`) — no pip deps, no image build.
  Runs on a stock `python:3.12-slim` image with the source bind-mounted.
- **Host networking** — WOL magic packets are an L2 broadcast and must reach the real
  LAN; host net also makes ICMP reachability simple.
- **Config via environment variables** — real device MACs/IPs live in your Portainer
  stack env, **never in this repo**.

## Where this is going (fleet management)

netman is **Phase 0** of a self-hosted fleet manager — "our own Intune" / RMM, for a
small set of personally owned machines, all over Tailscale and security-first:

- **netman core** (Python): the portal, the API and a durable state-machine engine
  that owns all state. Capabilities are built as vertical slices.
- **The bus** (NATS JetStream): durable messaging between core and agents, with
  per-agent consumers, acks and redelivery.
- **netman-agent** (C# Windows service): connects outbound, runs typed commands
  (services, apps, startup items), enforces policies such as CPU affinity, and
  reports telemetry and inventory.

Start at [docs/README.md](docs/README.md). Highlights:

- [docs/architecture/overview.md](docs/architecture/overview.md) — the whole system on one page
- [docs/architecture/state-machines.md](docs/architecture/state-machines.md) — the engine
- [docs/architecture/messaging.md](docs/architecture/messaging.md) — the bus and the wire contract
- [docs/roadmap.md](docs/roadmap.md) — phased plan
- [docs/questions.md](docs/questions.md) — open decisions

## Deploy with Portainer (Git repository)

1. In Portainer: **Stacks → Add stack → Repository**.
2. **Repository URL:** this repo's URL. **Compose path:** `docker-compose.yml`.
3. Under **Environment variables**, add:

   | Name | Example value |
   |---|---|
   | `PORT` | `8099` |
   | `WOL_BROADCAST` | `192.168.1.255` (your subnet's broadcast) |
   | `WOL_PORT` | `9` |
   | `DEVICES` | `My-PC\|AA:BB:CC:DD:EE:FF\|192.168.1.50;My-Server\|11:22:33:44:55:66\|192.168.1.10` |

4. **Deploy the stack.** Open `http://<host-ip>:8099`.

`DEVICES` is a `;`-separated list of `name|MAC|IP`. MACs accept `:` or `-`. You can also
use numbered `DEVICE_1`, `DEVICE_2`, … variables instead.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | HTML dashboard (auto-refreshes status every 5 s) |
| GET | `/api/status` | JSON `{ device_id: reachable_bool }` |
| GET | `/healthz` | liveness check |
| POST | `/api/wake/<id>` | send a WOL magic packet to that device |

## Reachability

Best-effort: a raw **ICMP echo** (the container runs as root with `NET_RAW`, so this works
under host networking), falling back to a short **TCP connect** probe if raw sockets are
unavailable. A refused TCP connection still counts as "host up".

## Notes

- **WOL from a full shutdown** can be unreliable if the target has Fast Startup enabled;
  **WOL from sleep** is reliable. The target NIC must have "Wake on Magic Packet" enabled
  (and BIOS "Power On by PCI-E/WOL" for full-shutdown wakes).
- The sender and target must share the same L2 broadcast domain (same VLAN/subnet).
- This repo is public: keep real MACs/IPs in Portainer env, not in committed files.

## Local run (for development)

```sh
DEVICES='My-PC|AA:BB:CC:DD:EE:FF|192.168.1.50' python app/app.py
# then open http://localhost:8099
```
