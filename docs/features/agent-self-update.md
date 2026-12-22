# Feature: Agent self-update

**Phase 4** · BR-9 · Slice: `self_update`

## Goal

Ship a new agent build to every machine from the portal, without visiting them.

## Flow

1. A new agent build is uploaded through the portal. The core stores it in a
   JetStream object store bucket (`agent-builds`), with its SHA-256, and a
   signature once code signing exists.
2. The owner starts `agent.update` for one agent or as a rollout. The payload names
   the build and its hash.
3. The agent reads the build from the object store over its existing bus
   connection (no second connection, no HTTP endpoint), verifies the hash and the
   signature, and refuses on any mismatch. Agents get read-only access to that
   bucket *(spike)*.
4. It stages the new exe beside the old one, then hands over to a tiny updater
   process that stops the service, swaps the files, starts the service, and rolls
   back if the new version does not report in within a timeout.
5. The new agent reports its version in inventory; the command's RESULT comes from
   the new version after restart (the dedup store survives the swap).

## Rules

- High-impact: needs a confirm step.
- Downgrades need an explicit flag.
- The contract version an agent supports may only rise through an update; the core
  keeps serving older agents with the versions they advertise.

## Acceptance criteria

- [ ] An update with a wrong hash is refused and the old version keeps running.
- [ ] A build that fails to start is rolled back automatically.
- [ ] The device shows the new agent version after a successful update.
