# Incident 3: monitoring stopped, and drills still looked clean

A real mistake while building the lab on 2026-12-23, not a drill.

## What happened

After the fix for [incident 1](001-large-requests.md), the drill showed no failed requests and no alerts. The new alert `RelayRefusingLargeRequests` should have fired, but did not. That was the only clue.

Prometheus had no relay pods in its target list. Its log said why: `pods is forbidden`. Its permission to list pods in the `relay` namespace was defined among files that a tool moves into the `ops` namespace, so it had been created in the wrong place. `RelayDown` was firing, correctly, and nobody was looking.

A second mistake hid the first. The drill runner ignored alerts that were already firing before a fault, so `RelayDown` did not show up in the report either.

## Fix

- The permission now lives with the namespace it applies to.
- The drill runner refuses to start unless monitoring sees every pod and no alert is firing.
- It also stops if the fault itself fails. An earlier "good release" result was worthless, because Helm had rejected the release and nothing had been replaced. That result was thrown away, and every drill was run again.

## Lesson

"No alerts" and "no monitoring" look the same. Check that a test can fail before believing that it passed.
