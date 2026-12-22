# Feature: Service control

**Phase 2** · BR-3 · Slice: `service_control` · First command slice

## Goal

List, start, stop and restart Windows services, and change their start type, from
the portal. As the first slice with real commands, it proves the whole command
path: outbox, bus, dispatcher, handler, RESULT, state machine.

## Commands

| Type | Payload | Result body |
|---|---|---|
| `service.list` | `{}` | list of `{ name, display_name, state, start_type }` |
| `service.start` | `{ name }` | final state |
| `service.stop` | `{ name }` | final state |
| `service.restart` | `{ name }` | final state |
| `service.set_start_type` | `{ name, start_type: "automatic" \| "manual" \| "disabled" \| "delayed" }` | new start type |

Default deadline: 2 minutes.

## Handler rules

- Check the real state first. `service.start` on a running service is `ok` with
  "already running": that makes it idempotent.
- Wait for the target state, up to a timeout, then report the observed state.
- Refuse (RESULT `error`, reason `protected`) to stop or disable a short protected
  list: the agent's own service, and services Windows needs to stay manageable
  (to be listed in the agent's config).
- Refresh the `services` inventory snapshot after any change.

## Portal

A Services tab per device: filterable list with state and start type, and
Start / Stop / Restart / Start type actions. Each action shows its command state
live (DISPATCHED, RUNNING, SUCCEEDED or FAILED with the error).

## Acceptance criteria

- [ ] Restarting a service from the portal reaches SUCCEEDED and the list refreshes.
- [ ] Starting an already running service is SUCCEEDED, not an error.
- [ ] A command sent while the agent is offline runs when it reconnects, if the
      deadline has not passed; otherwise it is TIMED_OUT.
- [ ] Killing the agent mid-command and restarting it does not run the command
      twice (dedup store).
- [ ] Stopping the agent's own service is refused.
