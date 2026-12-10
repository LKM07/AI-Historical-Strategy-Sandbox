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
3. **`Action`** describes one team's attempted move. A later event record will capture the action and resulting state for replay.

The initial implementation uses Python dataclasses for named records, tuples for grid positions, and dictionaries for units and scores. These choices will be explained as we implement them.

`create_initial_state()` converts the configured starting-unit tuple into a dictionary keyed by unit ID, initializes both scores to zero, and sets Red as the first team to act. It raises a `ValueError` for duplicate unit IDs instead of silently discarding a unit.

`validate_action()` checks turn ownership, unit ownership, bounds, orthogonal one-square movement, and destination occupancy. `apply_action()` returns a new `GameState` rather than mutating the input. After both teams act, it scores zone control, checks the win conditions, and advances the round with the starting team alternated. Invalid actions raise `ValueError` and leave the input state unchanged.

## Action processing order

1. Confirm the match is ongoing and the acting team has the turn.
2. Validate unit ownership, movement distance and direction, map bounds, and destination occupancy.
3. Apply a legal move; for an invalid move, keep the state unchanged and record the reason.
4. Once both teams have moved, calculate zone control and update the score.
5. Check the win condition, then the round limit.
6. Record the action and result for replay.

## Out of scope for v0.1

Combat, casualties, supply, fog of war, terrain effects, diplomacy, historical data, random events, AI profiles, LLMs, reinforcement learning, graphics, save-file loading, and networking.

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
