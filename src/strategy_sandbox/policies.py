"""Two deterministic, one-step heuristic policies for the fictional grid."""

from dataclasses import dataclass

from .models import Action, GameState, Position, ScenarioConfig
from .rules import apply_action, validate_action


POLICY_VERSION = "greedy-baselines-1"
POLICY_NAMES = ("nearest_unit", "team_control")
SCORE_FIELDS = {
    "nearest_unit": ("moved_unit_zone_distance", "moved_unit_center_distance"),
    "team_control": (
        "negative_own_zone_count", "total_own_zone_distance", "total_own_center_distance",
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

    Lower scores win, compared left to right. Both baselines have full board
    information, consider one move, and use the same deterministic tie-break.
    These utilities are heuristic preferences, not match victory points.
    """

    if policy not in POLICY_NAMES:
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
        if policy == "nearest_unit":
            position = after.units[action.unit_id].position
            score = (zone_distance(position), _distance(position, center))
        else:
            positions = [unit.position for unit in after.units.values() if unit.team == action.team]
            score = (
                -sum(position in config.control_zone for position in positions),
                sum(zone_distance(position) for position in positions),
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
    return Decision(policy, selected.action, fields, tuple(candidates), explanation)
