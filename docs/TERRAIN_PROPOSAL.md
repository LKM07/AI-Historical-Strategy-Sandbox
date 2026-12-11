# Two Routes: first fictional terrain proposal

Status: route-choice direction selected by the project owner on 2026-12-11 and subsequently implemented as `two_routes`, with `route_control` as its matched reference. This document preserves the design-stage assumptions and original diagram (whose label reflects its draft status at the time). See [playable terrain results](TERRAIN_RESULTS.md) for current commands, policy behavior, and verification.

## Question to investigate

Can an agent find an alternate route when a short entrance is occupied, and can we explain its choice using actual traversable distances?

The first experiment concerns reactive path selection under equal information. Predicting an opponent's future blockade is a separate planning problem. An unoccupied short route is simply faster; the existence of a longer route alone does not establish a strategic tradeoff.

## Candidate map

![Two Routes proposal with direct and alternate paths](images/two-routes-proposal.png)

The archived proposal is [two_routes.proposal.json](../scenarios/two_routes.proposal.json). Its explicit status marks it as a design artifact, not a game save or an imported configuration. The implemented named scenarios in `scenarios.py` are checked against this layout by tests.

- Map: 9 rows by 9 columns, indexed from zero.
- One central 3-by-3 control zone: rows 3-5 and columns 3-5.
- Red starts at `(3, 0)` and `(5, 0)`; Blue starts at `(3, 8)` and `(5, 8)`.
- Impassable cells: columns 2 and 6, on rows 2, 3, 5, and 6.
- Short-route entrances: `(4, 2)` for Red and `(4, 6)` for Blue.
- Upper bypass area: rows 0-1. Lower bypass area: rows 7-8.

The two-row bypass areas provide space to move around another unit in part of the route. They do not guarantee that every cell along the entire route is immune to blocking. The entrances are ordinary traversable cells, not doors or special combat structures.

The original movement and zone-majority scoring rules are the intended starting point: one unit moves one orthogonal cell per team per round, no movement through another unit, alternating round starters, and a target score of three. No terrain combat bonuses are proposed. The existing rules have no wait action; a blocked unit would require another move or an action by its teammate. Waiting, combat, and displacement are separate design choices.

## Geometry evidence

Run from the repository root:

```bash
python tools/check_terrain_proposal.py
```

The diagnostic uses only the Python standard library. It checks horizontal symmetry, in-bounds placement, no wall/unit/zone/gate overlap, mirrored starting positions, connected free space, and shortest-path lengths. It also checks start-at-goal and unreachable-target cases for the path finder.

| Starting unit | Matched 9-by-9 open map | Terrain, gates open | Terrain, own near gate occupied |
|---|---:|---:|---:|
| red-1 | 3 moves | 4 moves | 7 moves |
| red-2 | 3 moves | 4 moves | 7 moves |
| blue-1 | 3 moves | 4 moves | 7 moves |
| blue-2 | 3 moves | 4 moves | 7 moves |

Observed on 2026-12-11: all 73 traversable cells form one connected region. A direct shortest path uses the near gate, while closing that gate leaves a longer path to the zone. The gate-occupied diagnostic treats that cell as unavailable for the entire route and ignores other units. It does not simulate the timing or feasibility of an opponent reaching and holding that cell.

For example, Red 1 has a direct path:

`(3,0) -> (4,0) -> (4,1) -> (4,2) -> (4,3)`

With `(4,2)` unavailable, a shortest alternate path is:

`(3,0) -> (2,0) -> (1,0) -> (1,1) -> (1,2) -> (1,3) -> (2,3) -> (3,3)`

These are individual unit moves, not elapsed full-match turns for mobilizing both units.

## Why BFS is needed

Manhattan distance counts row and column differences without accounting for walls. A policy that only reduces this distance can repeatedly approach a blocked cell or prefer the wrong route. Breadth-first search (BFS) explores reachable cells one step away, then two steps away, and so on. With equal movement costs, it finds a shortest traversable path or reports that none exists.

The design diagnostic calculates paths on a static map. The future policy integration should recompute distances from the current observation, treating occupied cells as unavailable except the moving unit's own starting cell. A route that is open now may be closed by a later action. BFS solves current route finding; it does not choose an overall strategy or predict opponents.

## A controlled comparison

Do not compare the new terrain map directly with the original 7-by-7 game and attribute all differences to terrain. Map size, starting distances, and time limits would also change.

The implementation should retain the original scenario and add two matched 9-by-9 scenarios:

1. An open reference with these new starting positions and zone.
2. The same reference with the eight wall cells added.

Propose 16 rounds for both new scenarios. Two units taking seven moves each would use 14 team actions, with two further scoring opportunities to reach three points if control persists. This is an optimistic budget calculation, not a guarantee that both units can arrive or win. The existing eight-round limit would be too short to mobilize both units along seven-move routes.

Use identical policies, information, turn rules, and scoring in both scenarios. Swap Red and Blue assignments and retain self-play controls. Keep a deliberately blocked-gate diagnostic separate from normal starting-state match statistics. It is a constructed case, not an extra independent trial.

Record paths or path distances, selected moves, occupancy, actual scores, unit movement counts, and final outcomes. Report when a route is unreachable. Repeated deterministic runs still do not justify confidence intervals.

## Integration checklist

- Add explicit impassable cells and validated named scenarios to configuration.
- Reject movement into walls in the authoritative rules engine; show walls in the terminal map.
- Preserve the original open-map policies and recorded baseline results for comparison.
- Add route-aware policy variants using the same current-state information and tie-break rules.
- Version the new scenario/record data and keep existing v0.1 recordings replayable.
- Cover wall rejection, legal detours, occupied entrances, unreachable goals, both starting sides, and recording/replay compatibility.
- Run the matched open/terrain comparisons and inspect behavior before choosing more mechanics.

## What this proposal does not establish

Connectivity does not establish playability, balance, or interesting long-term strategy. Both sides may still occupy the central zone and draw. Dynamic congestion may change actual arrival times. The map has no historical geography, logistics, fog of war, combat, or movement-cost variation. Historical reconstruction remains deferred under the owner's selected direction.
