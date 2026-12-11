# Playable terrain and matched route experiments

## Available scenarios

| Name | Map | Walls | Round limit | Policies in the experiment command |
|---|---|---:|---:|---|
| `open` | Original 7-by-7 | 0 | 8 | `nearest_unit`, `team_control` |
| `route_control` | Matched 9-by-9 reference | 0 | 16 | `nearest_route`, `team_route` |
| `two_routes` | Same 9-by-9 layout | 8 | 16 | `nearest_route`, `team_route` |

The two 9-by-9 scenarios have identical starting positions, control zones, information, scoring, and turn rules. Only the wall cells differ. Their values come from the [terrain design](TERRAIN_PROPOSAL.md). Named scenarios are defined in `scenarios.py`; the draft JSON is retained for design history and geometry checks, not loaded dynamically by the game.

## Run and inspect

```bash
python -m src.strategy_sandbox.cli --scenario two_routes --save runs/terrain-manual-01.json
python -m src.strategy_sandbox.cli --replay runs/terrain-manual-01.json
python -m src.strategy_sandbox.experiments --scenario route_control --save runs/route-control-01.json
python -m src.strategy_sandbox.experiments --scenario two_routes --trace --save runs/two-routes-01.json
python -m src.strategy_sandbox.experiments --replay runs/two-routes-01.json
```

Run from the repository root. `XX` marks impassable cells; `##` marks the control zone. Existing save files are not overwritten. The original scripted `--demo` remains specific to `open`. Replays read their own scenario and reject an additional `--scenario` argument to avoid ambiguity.

## Pathfinding and policy behavior

The authoritative engine rejects moves into walls. BFS in `pathfinding.py` returns a shortest path through free cells, including the starting and target cells, or `None` if no route exists. Movement still costs one per orthogonal cell.

The two new policies retain the original heuristic structures but replace zone-distance estimates with BFS route lengths. For each candidate successor state, other occupied cells are treated as blocked; the unit's own cell is allowed. The existing board-center distance remains Manhattan distance as a secondary positional preference. An unreachable route contributes `width * height + 1` (82 on these maps), a finite penalty greater than any simple reachable path. This convention is explicit in explanations. It is not a forecast of whether a teammate will later move.

`nearest_route` minimizes the moved unit's route distance, then its center distance. `team_route` first maximizes friendly zone occupancy, then minimizes the sum of friendly route distances, then total center distance. Both use the same stable tie-break and one-step evaluation budget. The old policy names still use their original Manhattan heuristics, preserving the earlier baseline.

A constructed occupied-gate probe verifies a 7-move alternate route and a policy action that reduces the remaining route length to 6. This probe is separate from match results: it does not assert that an opponent reached that blocking position during a normal match.

## Observed results on 2026-12-11

| Scenario | Red policy | Blue policy | Score (Red-Blue) | Result | Rounds |
|---|---|---|---|---|---:|
| `route_control` | `nearest_route` | `team_route` | 0-3 | Blue wins | 8 |
| `route_control` | `team_route` | `nearest_route` | 3-0 | Red wins | 8 |
| `two_routes` | `nearest_route` | `team_route` | 3-0 | Red wins | 6 |
| `two_routes` | `team_route` | `nearest_route` | 0-3 | Blue wins | 6 |

Each scenario also runs two self-play controls, one per policy. All four self-play matches end 0-0 at round 16. These deterministic runs have no independent sampling interpretation or confidence interval.

### Why the winner reverses

In the first `two_routes` match, Blue's `team_route` moves `blue-1` to `(3,7)` and `blue-2` to `(4,8)`. Moving a unit toward the gate at `(4,6)` can temporarily obstruct the teammate's shortest path. Because the heuristic treats current occupancy as persistent when calculating each unit's route, it rates a retreat as cheaper than temporarily creating that obstruction.

The recorded sequence then moves `blue-1` between `(2,7)` and `(3,7)`, while Red's `nearest_route` moves one unit into the zone and scores. Candidate scores expose the issue: at step 6, moving `blue-1` to `(2,7)` has score `(0,7,9)`, whereas moving it to `(4,7)` has `(0,10,7)`. The sum of current route distances takes priority over center distance, so the retreat wins the greedy comparison.

This is a limitation of the policy's coordination model. BFS correctly finds paths for a fixed occupancy snapshot, but minimizing independent route lengths does not solve multi-unit scheduling. The result should not be presented as sophisticated blocking, historical insight, or evidence that a single-unit strategy is generally stronger. No policy was changed to force the preferred winner after observing these results.

## Record compatibility

- `open` matches keep record format 1 and rules version `v0.1-control-zone-1`.
- The two named 9-by-9 scenarios use format 2 and `v0.2-terrain-1`; their explicit configuration includes sorted `blocked_cells`.
- Replay identifies only registered configurations, validates each action, recomputes the engine state, and rejects changed geometry or unsupported versions. Arbitrary external scenario import is not supported.
- Original experiment reports keep version 1 and policy version `greedy-baselines-1`.
- Route experiment reports use version 2 and `greedy-routing-1`, with an explicit `scenario_name`. Their verification reruns both policies and the engine.
- A legacy match fixture and a canonical SHA-256 digest of the old baseline report were captured before modifying the engine. Tests verify old replay and exact baseline report preservation.

## Verification and remaining limits

The full suite checks wall rejection, scenario placement validation, matched conditions, legal detours on both sides, current occupancy, unreachable paths, immutable input state, versioned records, legacy compatibility, terminal saves, report replay, and the observed outcome reversal. Run `python -m unittest discover -s tests -v`.

The current implementation adds no wait action, combat, displacement, supply, fog of war, or opponent-response search. If no legal action is available, automated play reports an error rather than inventing a winner. The next useful policy experiment is to address observed oscillation with an explicit scheduling or short-horizon planning rule and compare it against these preserved baselines.
