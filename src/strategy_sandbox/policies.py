"""Deterministic one-step heuristics, with original and route-aware variants."""

from dataclasses import dataclass

from .models import Action, GameState, Position, ScenarioConfig
from .rules import apply_action, validate_action
from .pathfinding import shortest_path


POLICY_VERSION = "greedy-baselines-1"
POLICY_NAMES = ("nearest_unit", "team_control")
ROUTING_POLICY_VERSION = "greedy-routing-1"
ROUTING_POLICY_NAMES = ("nearest_route", "team_route")
ALL_POLICY_NAMES = POLICY_NAMES + ROUTING_POLICY_NAMES
SCORE_FIELDS = {
    "nearest_unit": ("moved_unit_zone_distance", "moved_unit_center_distance"),
    "team_control": (
        "negative_own_zone_count", "total_own_zone_distance", "total_own_center_distance",
    ),
    "nearest_route": ("moved_unit_route_distance", "moved_unit_center_distance"),
    "team_route": (
        "negative_own_zone_count", "total_own_route_distance", "total_own_center_distance",
    ),
}


@dataclass(frozen=True)
class Candidate:
    action: Action
    score: tuple[int, ...]


@dataclass(frozen=True)
class Decision:
    policy: str
    action: Action
    score_fields: tuple[str, ...]
    candidates: tuple[Candidate, ...]
    explanation: str


def legal_actions(state: GameState, config: ScenarioConfig) -> tuple[Action, ...]:
    """Enumerate moves using the engine, in a stable side-relative order."""

    if state.status != "ongoing":
        return ()
    actions = []
    for unit in state.units.values():
        if unit.team != state.next_team:
            continue
        row, column = unit.position
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            action = Action(unit.team, unit.unit_id, (row + dr, column + dc))
            try:
                validate_action(state, action, config)
            except ValueError:
                continue
            actions.append(action)

    def tie_break(action: Action) -> tuple[str, int, int]:
        row, column = action.destination
        home_column = column if action.team == "red" else config.width - 1 - column
        return action.unit_id, row, home_column

    return tuple(sorted(actions, key=tie_break))


def _distance(first: Position, second: Position) -> int:
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def choose_action(policy: str, state: GameState, config: ScenarioConfig) -> Decision:
    """Score legal successor positions without modifying the supplied state.

    Lower scores win, compared left to right. All policies have full board
    information, consider one move, and use the same deterministic tie-break.
    These utilities are heuristic preferences, not match victory points.
    """

    if policy not in ALL_POLICY_NAMES:
        raise ValueError(f"Unknown policy: {policy}.")
    if not config.control_zone:
        raise ValueError("These policies require a nonempty control zone.")
    actions = legal_actions(state, config)
    if not actions:
        raise ValueError("No legal action is available; no winner is inferred.")
    center = (config.height // 2, config.width // 2)

    def zone_distance(position: Position) -> int:
        return min(_distance(position, cell) for cell in config.control_zone)

    candidates = []
    for action in actions:
        after = apply_action(state, action, config)
        def route_distance(position: Position) -> int:
            occupied = {unit.position for unit in after.units.values()}
            route = shortest_path(position, config.control_zone, config, occupied)
            # Greater than any simple route on this grid, never confused with zero.
            return len(route) - 1 if route is not None else config.width * config.height + 1

        distance_to_zone = route_distance if policy in ROUTING_POLICY_NAMES else zone_distance
        if policy in ("nearest_unit", "nearest_route"):
            position = after.units[action.unit_id].position
            score = (distance_to_zone(position), _distance(position, center))
        else:
            positions = [unit.position for unit in after.units.values() if unit.team == action.team]
            score = (
                -sum(position in config.control_zone for position in positions),
                sum(distance_to_zone(position) for position in positions),
                sum(_distance(position, center) for position in positions),
            )
        candidates.append(Candidate(action, score))

    # min() keeps the first candidate when scores tie; actions are already ordered.
    selected = min(candidates, key=lambda candidate: candidate.score)
    fields = SCORE_FIELDS[policy]
    explanation = (
        "Minimized " + ", then ".join(fields)
        + f"; selected {selected.score} from {len(candidates)} legal actions. "
        + "Equal scores use unit ID, row, then column measured from the team's home edge."
    )
    if policy in ROUTING_POLICY_NAMES:
        explanation += (
            " Route distances use BFS with current walls and occupied cells; "
            f"an unreachable route contributes {config.width * config.height + 1}."
        )
    return Decision(policy, selected.action, fields, tuple(candidates), explanation)
