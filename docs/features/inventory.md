# Feature: Inventory

**Phase 1** · BR-2 to BR-5 · Slice: `inventory`

## Goal

Keep an up-to-date picture of each machine (OS, hardware, installed apps,
services, startup items) and what the agent itself can do. Other slices read it
instead of asking the machine every time.

## Snapshots

| Kind | Contents | When |
|---|---|---|
| `os` | edition, version, build, uptime, last boot | start, daily |
| `hw` | CPU model and core topology (which logical cores are P or E), memory, disks, NICs and their MACs | start, daily |
| `apps` | installed applications (winget list + registry uninstall entries) | start, every 6 h, after app commands |
| `services` | name, display name, state, start type | start, every 15 min, after service commands |
| `startup` | Run keys, Startup folders, scheduled tasks at logon or boot | start, every 6 h, after startup commands |
| `capabilities` | contract versions and slices this agent supports | start |

- Published on `fleet.inv.<agent>.<kind>`. The INVENTORY stream keeps only the latest
  message per subject, so a restarting core always gets the current picture.
- `inventory.refresh` (command, optional `kinds`) forces a rescan.
- The core upserts `inventory_snapshot` and keeps changes for 30 days, so the
  portal can show "what changed on this machine this week".

## Acceptance criteria

- [ ] Each device page shows OS, hardware, apps, services and startup items.
- [ ] After any app, service or startup command, the matching snapshot refreshes.
- [ ] The core never sends a command type the agent's `capabilities` snapshot does
      not list.
- [ ] Hardware inventory lists the CPU core topology, which the CPU affinity policy
      editor uses.
