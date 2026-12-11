# Learning the simulation and its first policies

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
| `policies.py` | Score legal moves and choose one from the current state | Heuristics, Manhattan distance, lexicographic ordering, deterministic tie-breaking |
| `experiments.py` | Run side swaps and self-play, then audit results | Controlled comparisons, metrics, reproducibility, report versioning |
| `tests/test_simulation.py` | Check important behaviors automatically | Invariants, regression tests, temporary files, process exit codes |
| `tests/test_policies.py` | Check decisions and experiment reports | Purity, mirrored positions, outcome and explanation auditing |

The flow is `input -> Action -> MatchSession.submit() -> apply_action() -> new state -> event snapshot -> display`. The new AI policies provide actions at the same input boundary. The engine continues to decide what actually happens.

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

## From a fixed script to a policy

The demo follows a fixed script. The new policies inspect the current position, enumerate legal actions, score them, and choose a move. This is a basic form of rule-based AI; there is no training stage, model download, or API cost.

Run `python -m src.strategy_sandbox.experiments --trace`. Notice when one policy continues moving its first unit and the other starts moving its second. The latter evaluates the whole team's positions. Lower score tuples win, compared left to right. For example, `(-2, 0, 4)` beats `(-1, 1, 2)` because two units in the zone take priority over every later field. This is an explicit preference we programmed, not something the policy discovered by learning.

Read [the policy specification](POLICIES.md) before interpreting the winners. An AI comparison needs scenarios where different choices have meaningful consequences. The current zone-counting objective strongly favors team occupancy and can produce persistent ties; winning this toy scenario alone is a weak measure of strategic intelligence. The agreed next direction is fictional terrain, with historical battles deferred.
