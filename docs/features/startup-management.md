# Feature: Startup management

**Phase 3** · BR-5 · Slice: `startup_mgmt`

## Goal

See what starts with each machine and enable or disable it from the portal: a
focused subset of what Sysinternals Autoruns shows.

## Sources covered

| Source | Location |
|---|---|
| Run keys | `HKLM\...\Run`, `HKLM\...\RunOnce`, `HKCU\...\Run` for each loaded user, and the WOW6432Node equivalents |
| Startup folders | All-users and per-user Startup folders |
| Scheduled tasks | Tasks triggered at logon or at boot |
| Services | Auto-start services (read-only here; changed through Service control) |

## Commands

| Type | Payload |
|---|---|
| `startup.list` | `{}` |
| `startup.disable` | `{ entry_id }` |
| `startup.enable` | `{ entry_id }` |

`entry_id` is a stable hash of source + location + name, from the `startup`
inventory snapshot.

## Handler rules

- **Disable is reversible.** Run-key entries are moved to a netman-owned backup key
  (the same approach Task Manager uses), Startup-folder items are moved to a
  netman-owned folder, and scheduled tasks are disabled rather than deleted.
  Enable puts them back exactly.
- Nothing is ever deleted by this slice.
- Each entry shows its publisher and signature status when available, to help spot
  something unexpected.
- High-impact: disable needs a confirm step.

## Acceptance criteria

- [ ] The portal lists startup entries from all four sources per device.
- [ ] Disabling then enabling an entry leaves it exactly as it was.
- [ ] No entry is deleted by any command in this slice.
