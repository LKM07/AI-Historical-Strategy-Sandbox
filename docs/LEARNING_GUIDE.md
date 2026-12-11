# Learning the v0.1 simulation

The immediate goal is to understand how a command becomes a reproducible change in a simulated world. No paid service or model API is required for this milestone.

## Read the files in this order

| File | Responsibility | Concepts to learn |
|---|---|---|
| `models.py` | Name the fields in units, configuration, state, and actions | Dataclasses, type hints, tuples, dictionaries |
| `initial_state.py` | Build a fresh match from configuration | Functions, defaults, duplicate-key checks |
| `rules.py` | Validate a move and compute its consequences | Preconditions, exceptions, state transitions, round boundaries |
| `recording.py` | Remember attempts and reproduce a match | Composition, deep copies, JSON serialization, versioning |
| `demo.py` | Supply a complete teaching sequence | Data-driven execution, separation of input from rules |
| `cli.py` | Read input and show the simulation | Command-line arguments, input parsing, presentation |
| `tests/test_simulation.py` | Check important behaviors automatically | Invariants, regression tests, temporary files, process exit codes |

The flow is `input -> Action -> MatchSession.submit() -> apply_action() -> new state -> event snapshot -> display`. A future AI policy will provide actions at the same input boundary. The engine will continue to decide what actually happens.

## Trace one move

1. Run `python -m src.strategy_sandbox.cli` from the repository root.
2. Select `red-1`, then enter `2 1`. Its initial position is `(2, 0)`.
3. The terminal converts the two coordinate strings into integers and builds an `Action`.
4. The engine checks whose turn it is, unit ownership, bounds, distance, and occupancy.
5. It returns a new state with Red's unit moved and Blue next to act. No scoring happens yet: both teams must act first.
6. The session records the attempt and a detached snapshot. The terminal displays the updated map.

Try a diagonal destination on a later turn. A rejected move must leave the positions, scores, round, and next team unchanged.

## Why copies matter

A Python dictionary is mutable. If an event and the live match shared the same scores dictionary, a later update could rewrite the apparent past. `apply_action()` copies changing dictionaries, and the recorder takes detached snapshots. The tests check that later changes cannot alter recorded earlier states.

## Why replay matters

Saving a JSON file and printing its winner would only repeat a claim. Our replay rebuilds the initial match and executes every recorded action again. It checks each step against the saved state. If a score was edited or the engine changes its behavior, a mismatch is reported.

This makes debugging possible. It does not prove that a historical reconstruction is accurate, and a consistently edited record is not proof of who played it.

## A short learning exercise

Run the demo with `--demo --save runs/learning-01.json`, then replay that file with `--replay runs/learning-01.json`. Read the event for step 8: Red scores for the first time after the second action of round 4. Explain why earlier rounds score nothing and why Blue acts first in round 4.

Then open a copy of the JSON file and change the claimed final winner. Replay should reject the copy because its result disagrees with the engine. Keep the original record for comparison.

## Before calling it strategic AI

The demo follows a fixed script. It cannot inspect a position and decide what to do next. A policy will need to select an action from the current observation, with an explanation we can inspect. A useful comparison will also need scenarios where different choices have meaningful consequences. The current control-zone game may produce persistent ties, so winning this toy scenario alone would be a weak measure of strategic intelligence.
