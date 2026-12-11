# v0.2 baseline policy experiment

## Purpose and scope

Add the first state-dependent decision policies to the v0.1 engine and observe whether different action preferences produce different behavior. These are hand-written greedy heuristics. They do not learn from experience, call a language model, or represent historical thinkers or civilizations.

The scenario and game rules remain `v0.1-control-zone-1`. This extension introduces policy version `greedy-baselines-1` and experiment report version `1` without changing the v0.1 match record format.

## How decisions work

Both policies receive the same complete board information. `legal_actions()` enumerates orthogonal moves and asks the existing engine to validate them. The policy uses `apply_action()` to inspect each legal successor state without changing the live match. It selects an action and submits that action to the engine, which computes the actual outcome.

Each candidate has an ordered tuple of integers. Lower is better; compare the first value first, then use the next value only to break a tie. These numbers are heuristic preferences, not match victory points or learned probabilities.

| Policy | First preference | Second preference | Third preference |
|---|---|---|---|
| `nearest_unit` | Minimize the moved unit's distance to the zone | Minimize that unit's distance to the board center | None |
| `team_control` | Maximize the number of friendly units in the zone | Minimize the sum of friendly units' distances to the zone | Minimize their total distance to the board center |

Distances use Manhattan distance: `abs(row_difference) + abs(column_difference)`. Distance to the zone is the minimum distance to any zone cell, and is zero inside the zone. `team_control` stores the negative zone count so all tuple fields can be minimized. Both policies are restricted to one-step positional scoring: no search over opponent responses, score-based terminal reward, or multi-round planning.

Equal scores use unit ID, destination row, then column measured from the acting team's home edge. Red's home edge is the left and Blue's is the right. This makes the column tie-break consistent when mirroring the default board horizontally and swapping teams. This fixed convention still favors lower-numbered units and upper rows; it is not a claim that all directional biases are removed.

`nearest_unit` is intentionally a simple baseline. Once one unit reaches the zone, it can keep moving that unit instead of bringing in the other. `team_control` accounts for the whole team, so it can mobilize a second unit when its first is already inside. This difference is a learning example, not a sophisticated strategic contest.

## Experimental conditions

The default command runs four complete matches:

1. Red `nearest_unit` versus Blue `team_control`.
2. Red `team_control` versus Blue `nearest_unit`.
3. Red and Blue both use `nearest_unit`.
4. Red and Blue both use `team_control`.

The first two swap the starting sides. Red still acts first in round one under the existing rules. Self-play controls help inspect behavior and symmetry in this one setup. They do not prove balance across other positions, tie-break conventions, or maps.

The summary includes only the two cross-policy matches. It reports wins, draws, and losses; each match also records the actual scores, rounds, action count, moves per unit, and final zone occupancy. There is no invented score for leadership, logistics, or resource efficiency because these mechanics do not exist yet.

## Observed result on 2026-12-11

| Red policy | Blue policy | Engine result | Score (Red-Blue) | Rounds |
|---|---|---|---|---|
| `nearest_unit` | `team_control` | Blue wins | 0-3 | 6 |
| `team_control` | `nearest_unit` | Red wins | 3-0 | 6 |
| `nearest_unit` | `nearest_unit` | Draw | 0-0 | 8 |
| `team_control` | `team_control` | Draw | 0-0 | 8 |

This supports the narrow observation that mobilizing both units outperforms this single-unit-focused baseline under the default zone-counting rules. The result is closely tied to how the objective was designed. It does not show general strategic intelligence, historical superiority, or superiority against strong opponents.

There is no randomness. Repeating identical matches confirms reproducibility but supplies no new independent statistical trials. No confidence intervals or generalized win-rate claims are justified by these four runs.

## Inspecting and reproducing decisions

```bash
python -m src.strategy_sandbox.experiments --trace --save runs/policies-01.json
python -m src.strategy_sandbox.experiments --replay runs/policies-01.json
```

Each report contains the policy names, version, experimental conditions, every candidate action and score, the selected action and an explanation generated from the scoring rule, the complete engine match records, metrics, and summary. Explanations describe the actual selection algorithm; they do not supply hidden reasoning or retrospective claims of intent.

Ordinary match replay verifies world-state transitions. Experiment replay additionally reruns the policies and checks the candidate scores, chosen actions, explanations, metrics, and summary. Use the `experiments` command for experiment reports and the `cli` command for ordinary match records. Reports refuse to overwrite existing files and are stored under the Git-ignored `runs/` directory when using the examples above.

## Next design question

The user chose to explore fictional terrain before selecting historical battles. The original open grid and its two baseline policies remain available. The next extension adds two matched 9-by-9 maps and separately named BFS policies; see [playable terrain results](TERRAIN_RESULTS.md). Those experiments reveal a coordination failure under congestion, reinforcing the need to inspect decisions rather than judging an algorithm only by its win count. Movement costs, supply, and historical profiles are still absent.
