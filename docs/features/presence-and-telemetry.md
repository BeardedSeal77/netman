# Feature: Presence and telemetry

**Phase 1** · BR-2 · Slice: `telemetry`

## Goal

Know which machines are online right now, and how each one is doing: CPU, memory,
disk, network, uptime, and the agent's own footprint.

## Presence

- The agent puts its key in the `presence` KV bucket every 15 seconds *(spike)*.
- The bucket's TTL (45 seconds *(spike)*) expires the key when the agent stops.
- The core watches the bucket: key present means ONLINE, key expired means OFFLINE.
  This drives the ONLINE / OFFLINE sub-state of the agent lifecycle.
- OFFLINE never cancels commands; they wait in the stream.

## Telemetry

| Group | Metrics | Interval *(proposed)* |
|---|---|---|
| `cpu` | total %, per logical core %, clock (% of base), processor queue | 10 s |
| `mem` | used, available, commit, top consumers | 30 s |
| `disk` | per volume used / free; read and write throughput | 60 s |
| `net` | per adapter bytes in and out per second | 10 s |
| `self` | the agent's own working set, CPU %, handle count | 60 s |

- Published on `fleet.tel.<agent>.<group>`, kept 7 days in the TELEMETRY stream.
- The agent keeps a small in-memory buffer (proposed: 10 minutes) while
  disconnected, then publishes it on reconnect.
- The core stores samples in `telemetry_sample` and rolls them up hourly after 7
  days ([data-model.md](../architecture/data-model.md)).
- Per-core CPU shows P-cores and E-cores separately on hybrid CPUs, the view that
  revealed the WSL E-core pin.

## Portal

- Device cards: presence dot, CPU, memory, uptime, last seen.
- Device page: live charts (server-sent events), per-core CPU heat strip, disk and
  network.

## Acceptance criteria

- [ ] A device goes OFFLINE within a minute of its agent stopping, and ONLINE within
      seconds of it starting.
- [ ] Charts update live without a page refresh.
- [ ] Telemetry collected during a short bus outage arrives after reconnect.
- [ ] The agent's own footprint is visible and within the targets in
      [business.md](../business.md) O-3.
