# AI-Historical-Strategy-Sandbox — v0.1 Technical Design

## Goal

Build a small turn-based simulation that can progress from an initial state to a win or draw. This version is for learning state modeling, action validation, turn updates, and event recording. It does not include AI doctrine profiles or recreate a historical battle.

## Design principles

- Keep rules small, explicit, and explainable from the event log.
- Separate fixed scenario configuration from the changing state of a match.
- Begin with a supplied sequence of actions before adding AI, graphics, or combat.
- The simulation rules compute outcomes; explanatory text cannot declare a result.
- Record important rule changes and why they were made.

## Proposed scenario rules

| Item | Rule |
|---|---|
| Map | 7×7 grid; coordinates are `(row, column)`, starting at `(0, 0)` in the top-left |
| Control zone | Central 3×3 cells: rows 2–4 and columns 2–4 |
| Teams | Red and Blue, with two units each |
| Starting positions | Red: `(2, 0)`, `(4, 0)`; Blue: `(2, 6)`, `(4, 6)` |
| Movement | Each team moves one of its units by one orthogonally adjacent square per round |
| Turn order | The first-moving team alternates each round; Red moves first in round one |
| Occupancy | Units cannot leave the map, move diagonally, or enter a square occupied by another unit |
| Scoring | After both teams move, the team with more units in the zone scores one point; a tie scores nothing |
| End condition | First to three points wins; otherwise, after round eight the higher score wins and a tie is a draw |
| Randomness | None in v0.1, so a random seed is not needed yet |

A 3×3 zone is used instead of a single target cell because this version has no combat or displacement rule. With a single occupied cell, the first team to arrive could permanently lock the other out. The zone allows both teams to contest control without requiring combat mechanics.

## Data model

The first code step separates three concepts:

1. **`ScenarioConfig`** stores fixed rules and starting positions.
2. **`GameState`** stores values that change during one match: round, unit positions, scores, next team, and status.
3. **`Action`** describes one team's attempted move. `MatchSession` captures the action and resulting state for replay.

The initial implementation uses Python dataclasses for named records, tuples for grid positions, and dictionaries for units and scores. These choices will be explained as we implement them.

`create_initial_state()` converts the configured starting-unit tuple into a dictionary keyed by unit ID, initializes both scores to zero, and sets Red as the first team to act. It raises a `ValueError` for duplicate unit IDs instead of silently discarding a unit.

`validate_action()` checks turn ownership, unit ownership, bounds, orthogonal one-square movement, and destination occupancy. `apply_action()` returns a new `GameState` rather than mutating the input. After both teams act, it scores zone control, checks the win conditions, and advances the round with the starting team alternated. Invalid actions raise `ValueError` and leave the input state unchanged.

## Action processing order

1. Confirm the match is ongoing and the acting team has the turn.
2. Validate unit ownership, movement distance and direction, map bounds, destination occupancy, and (for terrain scenarios) impassable cells.
3. Apply a legal move; for an invalid move, keep the state unchanged and record the reason.
4. Once both teams have moved, calculate zone control and update the score.
5. Check the win condition, then the round limit.
6. Record the action and result for replay.

## Out of scope for v0.1

Combat, casualties, supply, fog of war, terrain effects, diplomacy, historical data, random events, AI profiles, LLMs, reinforcement learning, graphics, resuming a saved game, custom-scenario import, and networking. Loading a record for read-only replay is included.

## Recording and replay

`recording.py` introduces `MatchSession` for named scenarios, defaulting to the original open map. `submit()` calls the existing rules engine and records one structured action attempt. A rejected attempt records its reason and unchanged state. `run_actions()` consumes an explicit sequence without requiring terminal input. `cli.py` supplies manual input, a teaching demo, or a recorded sequence to this layer.

JSON records use format version `1` and rules version `v0.1-control-zone-1`. They include the full configuration and initial state, all event snapshots, the final state, and a completion flag. Positions become JSON arrays, the control zone is sorted, and snapshots are detached from the mutable live state. Records omit timestamps so identical inputs produce identical output records.

The original default scenario keeps its version 1 record format. The two added 9-by-9 scenarios use record format 2 and rules version `v0.2-terrain-1`, including explicit wall cells. Replay recognizes registered configurations, starts a new match, validates each action, and compares every resulting event and final state with the saved record. It never loads a claimed winner directly into the simulation state. Tests preserve original v0.1 replay and the baseline policy report. Arbitrary scenario import and version migration are outside this milestone.

The record stores only parsed action attempts. Terminal typing errors are not simulation events. An incomplete sequence stays `ongoing`. Attempts after the match has ended are recorded as rejected. JSON export occurs at the end of the command, refuses existing output files, and is not a crash-recovery system.

## Current limitations

- Both teams can keep two units inside the zone and maintain a tie. The zone removes the original single-cell lockout but does not guarantee interesting strategic choices.
- Red always starts round one. Alternating the starter each round does not establish fairness between different policies; future comparisons must swap sides and measure this effect.
- Repeating an identical deterministic sequence checks reproducibility. It does not provide independent evidence or statistical uncertainty estimates.
- The demo is intentionally scripted to show scoring. It measures neither AI ability nor historical doctrine quality.
- Replay checks consistency with this engine, not provenance, historical truth, or the correctness of the engine's assumptions.

## Completion criteria

- Create a match from a scenario configuration and finish it using a supplied action sequence.
- Reject invalid moves without changing the game state.
- Correctly alternate the first-moving team and calculate scores and end conditions.
- Report the winner or draw and provide enough records to replay each step.
- The same configuration and action sequence produce the same result.

## Decision log

- Start with a fictional symmetric scenario to avoid mixing historical source research with engine development.
- Use a control zone to keep the target contestable without combat rules.
- Exclude randomness initially so action sequences are deterministic; consider seeded repeat trials in a later version.
- Store explicit configuration and rule versions in records, while restricting replay to the default scenario for v0.1.
- Keep local editor settings and generated match records outside version control; use commands to reproduce the demo.

## Milestone status and next step

The v0.1 simulation-foundation completion criteria above are implemented and covered by automated checks. This is a technical learning milestone, not the full historical strategy product MVP.

The first v0.2 extension now supplies two small, explainable rule-based policies using the same `Action` interface. They play with sides swapped and with self-play controls; each report records candidate scores and decisions. The v0.1 engine and record format remain the foundation. See [the policy experiment](docs/POLICIES.md) for definitions and results.

The project owner chose fictional terrain and route choice on 2026-12-11. `route_control` and `two_routes` now provide matched 9-by-9 open/obstacle scenarios, both with a 16-round limit. `nearest_route` and `team_route` use BFS distances under current occupancy; the original policies remain unchanged. The observed terrain result exposes a coordination weakness in one-step team scoring. See [terrain results](docs/TERRAIN_RESULTS.md) before proposing a policy improvement.

Historical thinker profiles still require separate sourcing and explicit assumptions. Entertainment versus research positioning and market demand remain unresolved. External interviews are deferred during the current learning prototype, as requested.
