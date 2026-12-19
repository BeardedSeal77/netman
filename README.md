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

netman is **Phase 0** of a self-hosted fleet manager — "our own Intune" / RMM. The
plan: keep netman as the **controller + web UI**, and add a privileged **C# Windows
service agent** on each machine that enrolls, streams telemetry (CPU/RAM/net/disk),
and runs commands (services, app install/uninstall, startup management, CPU affinity
policy, …) — all over Tailscale, security-first. See:

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — components, comms, security, data model
- [docs/AGENT.md](docs/AGENT.md) — the C# agent design and why C#
- [docs/ROADMAP.md](docs/ROADMAP.md) — phased plan

## Deploy with Portainer (Git repository)

1. In Portainer: **Stacks → Add stack → Repository**.
2. **Repository URL:** this repo's URL. **Compose path:** `docker-compose.yml`.
3. Under **Environment variables**, add:

   | Name | Example value |
   |---|---|
   | `PORT` | `8099` |
   | `WOL_BROADCAST` | `192.168.8.255` (your subnet's broadcast) |
   | `WOL_PORT` | `9` |
   | `DEVICES` | `ED-Desktop\|D8:43:AE:1B:68:54\|192.168.8.102;ed-server\|D8:CB:8A:1D:14:2E\|192.168.8.101` |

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
