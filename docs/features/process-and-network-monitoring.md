# Feature: Process and network monitoring

**Phase 3** · BR-2 · Slice: `monitoring`

## Goal

Answer "why is this machine slow?" and "what is it talking to?" from the portal,
on demand.

## Commands

| Type | Payload | Result body |
|---|---|---|
| `monitor.processes` | `{ top?: 25, sort?: "cpu" \| "mem" }` | pid, name, user, CPU %, working set, threads, affinity mask, priority, start time |
| `monitor.connections` | `{ state?: "established" \| "listening" \| "all" }` | protocol, local and remote address and port, state, owning pid and process name |

- On demand rather than streamed, to keep the agent slim. The portal can poll a
  command every few seconds while the panel is open (a "live" toggle), and stops
  when it closes.
- Showing each process's affinity mask makes a CPU pin visible at a glance.
- Later (not in this phase): kill process, a high-impact command with a confirm
  step.

## Acceptance criteria

- [ ] A device page shows its top processes by CPU and by memory.
- [ ] A device page shows established connections and listening ports, with their
      processes.
- [ ] The live toggle stops polling when the panel closes.
