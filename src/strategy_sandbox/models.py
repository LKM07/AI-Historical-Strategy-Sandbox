"""Data structures for the first simulation prototype.

This module describes scenario configuration and match state. It does not yet
contain movement, scoring, or AI decision logic.
"""

from dataclasses import dataclass, field
from typing import Literal, TypeAlias


Team: TypeAlias = Literal["red", "blue"]
GameStatus: TypeAlias = Literal["ongoing", "red_won", "blue_won", "draw"]
Position: TypeAlias = tuple[int, int]


@dataclass(frozen=True)
class Unit:
    """One unit and its current grid position."""

    unit_id: str
    team: Team
    position: Position


def _default_control_zone() -> frozenset[Position]:
    """Return the central 3×3 zone on the proposed 7×7 map."""

    return frozenset(
        (row, column)
        for row in range(2, 5)
        for column in range(2, 5)
    )


def _default_starting_units() -> tuple[Unit, ...]:
    """Return mirrored starting positions for both teams."""

    return (
        Unit(unit_id="red-1", team="red", position=(2, 0)),
        Unit(unit_id="red-2", team="red", position=(4, 0)),
        Unit(unit_id="blue-1", team="blue", position=(2, 6)),
        Unit(unit_id="blue-2", team="blue", position=(4, 6)),
    )


@dataclass(frozen=True)
class ScenarioConfig:
    """Fixed map and rule settings shared by matches using this scenario."""

    width: int = 7
    height: int = 7
    control_zone: frozenset[Position] = field(default_factory=_default_control_zone)
    starting_units: tuple[Unit, ...] = field(default_factory=_default_starting_units)
    max_rounds: int = 8
    target_score: int = 3
    blocked_cells: frozenset[Position] = field(default_factory=frozenset)


@dataclass
class GameState:
    """Values that can change while one match is being simulated."""

    round_number: int = 1
    units: dict[str, Unit] = field(default_factory=dict)
    scores: dict[Team, int] = field(
        default_factory=lambda: {"red": 0, "blue": 0}
    )
    next_team: Team = "red"
    round_starter: Team = "red"
    actions_taken_this_round: int = 0
    status: GameStatus = "ongoing"


@dataclass(frozen=True)
class Action:
    """A team's attempted move for one unit."""

    team: Team
    unit_id: str
    destination: Position
