# Feature: App management

**Phase 3** · BR-4 · Slice: `app_mgmt`

## Goal

List, install, upgrade and uninstall applications on a machine from the portal,
through winget.

## Commands

| Type | Payload | Notes |
|---|---|---|
| `app.list` | `{ upgrades_only?: bool }` | Installed apps, with available upgrades |
| `app.install` | `{ id, version?, scope?: "machine" \| "user" }` | winget package id, exact match |
| `app.upgrade` | `{ id }` or `{ all: true }` | |
| `app.uninstall` | `{ id, version? }` | `version` picks one of several side-by-side versions |

Default deadline: 30 minutes. High-impact: install and uninstall need a confirm
step in the portal.

## Handler rules

- Runs winget non-interactively (`--silent --disable-interactivity
  --accept-source-agreements`), as SYSTEM, so machine-scope installers do not hit
  the elevation failures a normal shell gets (exit code 1603).
- **winget runs one at a time.** A second app command while one runs gets `nak`
  with a delay, not a failure.
- Sends in-progress acks and PROGRESS events during long installs.
- Idempotent: installing an app that is installed at that version is `ok`;
  uninstalling an app that is not installed is `ok` with "not installed".
- Leftover folders after an uninstall are reported, not deleted. Deleting them is a
  separate, explicit action (later).
- Refreshes the `apps` inventory snapshot afterwards.

## Known limits

- Entries without a winget id (for example `ARP\Machine\X64\{GUID}`) cannot be
  removed by winget id. Uninstalling them needs `msiexec /x {GUID}` or the entry's
  own uninstall string; that is a later extension of this slice.
- Some installers need the target app closed first. RESULT `error` explains this;
  the agent never kills processes without being asked.

## Acceptance criteria

- [ ] The portal lists installed apps and available upgrades per device.
- [ ] Uninstalling a machine-scope app succeeds where a non-elevated winget fails.
- [ ] Two installs queued at once run one after the other, both succeed.
- [ ] Install and uninstall require confirmation and appear in the audit trail.
