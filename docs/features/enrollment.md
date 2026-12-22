# Feature: Enrollment

**Phase 1** · BR-7, BR-8 · Slice: `enrollment`

## Goal

Bring a new machine under management with a one-time token, so that it ends up
with its own revocable identity and a bus credential that can only touch its own
subjects.

Diagrams: [enrollment-sequence.mmd](../diagrams/enrollment-sequence.mmd),
[agent-lifecycle-state.mmd](../diagrams/agent-lifecycle-state.mmd).

## Flow

1. The owner creates an enrollment token for a device in the portal. It is shown
   once, is single use, and expires (proposed: 1 hour).
2. The owner installs the agent on the machine and runs
   `netman-agent.exe enroll --token <token> --bus <url>`.
3. The agent generates a key pair and connects with the bootstrap credential,
   which can only send a request on `fleet.enroll`.
4. The request carries the token, machine facts (hostname, OS, hardware, MACs,
   agent version, capabilities) and the agent's public key.
5. The core validates and burns the token, creates the `agent` row, issues the
   agent's scoped bus credential ([Q-003](../questions.md)), creates the agent's
   durable consumers, and replies.
6. The agent stores the credential (DPAPI, machine scope), reconnects as itself,
   puts its presence key, and publishes its first inventory.
7. The agent becomes ENROLLED and ONLINE; a device card appears in the portal.

## Messages

| Subject | Body |
|---|---|
| `fleet.enroll` (request) | `{ v, token, public_key, facts: { hostname, os, hw, macs, agent_version, capabilities } }` |
| reply, success | `{ v, agent_id, credential, consumers: { cmd, ctl }, bus_url }` |
| reply, failure | `{ v, error: "invalid_token" \| "expired" \| "already_used" }` (no detail beyond this) |

## Edge cases

- **Token reused or expired:** generic failure, logged in the core with the source
  address.
- **Re-installing on an enrolled machine:** needs a new token. The old agent is
  revoked when the new one enrolls for the same device.
- **Bootstrap credential leaks:** it can only submit enrollment requests, which
  are useless without a valid, unexpired, unused token.

## Acceptance criteria

- [ ] A token is single use and expires.
- [ ] The issued credential can only publish and subscribe on the agent's own
      subjects (tested by trying another agent's subject and being refused).
- [ ] The credential on disk is DPAPI-protected and readable only by SYSTEM and
      Administrators.
- [ ] The device appears ONLINE in the portal within seconds of enrollment.
- [ ] Every token creation and redemption is audited.
