# Feature: Fleet rollouts

**Phase 4** · BR-3 to BR-6 at fleet scale · Slice: rollout saga over existing slices

## Goal

Run one action across many machines safely: "upgrade app X everywhere", "apply
this policy to every Windows desktop", in waves, stopping when too much fails.

Diagram: [rollout-saga-state.mmd](../diagrams/rollout-saga-state.mmd).

## How it works

- A rollout has targets (agents or a filter), a command template, waves (for
  example 1 machine, then 25%, then the rest) and a failure threshold.
- It creates ordinary child Commands, one per target in the current wave, through
  the same engine and outbox as any command.
- A wave is done when every child is terminal. The next wave starts if failures
  stay under the threshold; otherwise the rollout PAUSES for the owner.
- Abort cancels children still PENDING or DISPATCHED. RUNNING children finish.
- Offline targets: their children wait until the command deadline, like any
  command, and count as failures if they time out.

## Scheduling

Rollouts and single commands can be scheduled ("Sunday 03:00"). A schedule is a
timer row that creates the rollout or command when it fires.

## Alerts

Basic alerts arrive in the same phase: agent offline for longer than N minutes,
disk under N% free, policy DRIFTED, rollout PAUSED. Delivery channel to be
decided when this phase starts.

## Acceptance criteria

- [ ] A three-wave rollout runs wave by wave and pauses when failures pass the
      threshold.
- [ ] Aborting cancels pending children and lets running ones finish.
- [ ] Every child command has its own full history, linked to its rollout.
