# Feature: CPU affinity policy

**Phase 2** · BR-6 · Slice: `cpu_policy` · First policy

## Goal

Keep chosen processes on chosen CPU cores at a chosen priority, continuously, and
lift that on demand for a while. The first use: keep the WSL virtual machine
(`vmmemWSL`) on the E-cores at BelowNormal priority, so the desktop stays
responsive, and give it all cores for a long simulation.

This replaces the old standalone watcher (a SYSTEM scheduled task running a
PowerShell loop), which has been removed.

Diagram: [policy-state.mmd](../diagrams/policy-state.mmd).

## Policy shape

```json
{
  "kind": "cpu_affinity",
  "version": 1,
  "target": { "process_name": "vmmemWSL" },
  "affinity": { "cores": "e-cores" },
  "priority": "BelowNormal"
}
```

- `cores` accepts `"all"`, `"p-cores"`, `"e-cores"`, or an explicit list of logical
  core numbers. Named sets are resolved per machine from the `hw` inventory (which
  logical cores are P and E), so one policy works on different CPUs.
- Example on a 20-core, 28-thread hybrid CPU: logical cores 0 to 15 are the 8
  P-cores with Hyper-Threading, and 16 to 27 are the 12 E-cores. `"e-cores"` resolves
  to mask `0xFFF0000`, and `"all"` to `0xFFFFFFF`.

## Commands

| Type | Payload | Effect |
|---|---|---|
| `policy.apply` | `{ assignment_id, policy }` | Store and start enforcing (replaces an older version) |
| `policy.suspend` | `{ assignment_id, until }` | Restore the original state now; resume enforcing at `until` |
| `policy.resume` | `{ assignment_id }` | Resume enforcing now |
| `policy.remove` | `{ assignment_id }` | Restore the original state and forget the policy |

## Enforcement on the agent

- The `AffinityEnforcer` watches for the target process (process start events, plus
  a slow safety poll) and sets its affinity and priority when it appears or drifts.
- It records the process's **original** affinity and priority before the first
  change, so that suspend and remove can restore them.
- It reports `ENFORCED` after applying, and `DRIFT` if something changed the values
  and it could not correct them.
- Suspensions are tracked by the agent itself: the policy comes back at `until`
  even if the core is unreachable.
- `vmmemWSL` is a virtual machine worker process. A non-elevated process cannot
  even open it to read its affinity; an elevated administrator or SYSTEM can set
  it. The agent runs as SYSTEM, so it can.

## Lessons from the old watcher

| What happened | What the policy does instead |
|---|---|
| Stopping the watcher left the E-core mask on the running VM. A simulation kept running on 12 E-cores until the mask was reset by hand. | Suspend and remove actively restore the original mask. |
| The watcher read its config once at start-up, so changes needed a restart. | `policy.apply` with a new version takes effect at once. |
| Nothing showed whether the pin was active. | The assignment state (CONFORMING, SUSPENDED, DRIFTED) is on the device page. |

## Portal

- Policy editor: target process, core set (with the device's P/E topology shown),
  priority.
- Per device: assignments with state, and "Lift for…" (for example 48 hours) or
  "Lift until I resume".

## Acceptance criteria

- [ ] With the policy CONFORMING, `vmmemWSL` runs only on the E-cores at BelowNormal,
      including after WSL restarts.
- [ ] "Lift for 48 hours" gives the VM all cores within seconds, without restarting
      WSL or interrupting a running simulation.
- [ ] After the suspension ends, the pin returns by itself, even if the core was
      down at that moment.
- [ ] Removing the policy leaves the VM on all cores.
