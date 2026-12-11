"""Named, validated scenarios; arbitrary external configuration is not imported."""

from .models import ScenarioConfig, Unit


SCENARIO_NAMES = ("open", "route_control", "two_routes")


def get_scenario(name: str = "open") -> ScenarioConfig:
    if name == "open":
        return ScenarioConfig()
    if name not in SCENARIO_NAMES:
        raise ValueError(f"Unknown scenario: {name}.")
    walls = frozenset((row, column) for row in (2, 3, 5, 6) for column in (2, 6))
    return ScenarioConfig(
        width=9, height=9,
        control_zone=frozenset((row, column) for row in range(3, 6) for column in range(3, 6)),
        starting_units=(
            Unit("red-1", "red", (3, 0)), Unit("red-2", "red", (5, 0)),
            Unit("blue-1", "blue", (3, 8)), Unit("blue-2", "blue", (5, 8)),
        ),
        max_rounds=16, target_score=3,
        blocked_cells=walls if name == "two_routes" else frozenset(),
    )


def validate_config(config: ScenarioConfig) -> None:
    for name in ("width", "height", "max_rounds", "target_score"):
        value = getattr(config, name)
        if type(value) is not int or value <= 0:
            raise ValueError(f"Scenario {name} must be a positive integer.")

    def check_position(position):
        if (
            not isinstance(position, tuple) or len(position) != 2
            or any(type(value) is not int for value in position)
        ):
            raise ValueError("Scenario positions must be pairs of integers.")
        if not (0 <= position[0] < config.height and 0 <= position[1] < config.width):
            raise ValueError(f"Scenario position is outside the map: {position}.")

    if not config.control_zone:
        raise ValueError("A scenario needs a nonempty control zone.")
    for position in config.control_zone | config.blocked_cells:
        check_position(position)
    if config.control_zone & config.blocked_cells:
        raise ValueError("A wall overlaps the control zone.")
    ids, occupied, teams = set(), set(), set()
    for unit in config.starting_units:
        if not isinstance(unit.unit_id, str) or not unit.unit_id:
            raise ValueError("Unit IDs must be nonempty strings.")
        if unit.unit_id in ids:
            raise ValueError(f"Duplicate starting unit ID: {unit.unit_id}")
        if unit.team not in ("red", "blue"):
            raise ValueError("Unknown starting team.")
        check_position(unit.position)
        if unit.position in config.blocked_cells or unit.position in occupied:
            raise ValueError("A starting unit overlaps a wall or another unit.")
        ids.add(unit.unit_id)
        teams.add(unit.team)
        occupied.add(unit.position)
    if teams != {"red", "blue"}:
        raise ValueError("Both teams must have starting units.")
