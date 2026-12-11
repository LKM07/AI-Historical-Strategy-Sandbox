"""Create a fresh match state from a fixed scenario configuration."""

from .models import GameState, ScenarioConfig
from .scenarios import validate_config


def create_initial_state(config: ScenarioConfig | None = None) -> GameState:
    """Build the starting state for one match.

    If no configuration is supplied, the proposed default scenario is used.
    The scenario configuration is not changed while the match state is created.
    """

    scenario = config if config is not None else ScenarioConfig()
    validate_config(scenario)

    units_by_id = {}
    for unit in scenario.starting_units:
        if unit.unit_id in units_by_id:
            raise ValueError(f"Duplicate starting unit ID: {unit.unit_id}")
        units_by_id[unit.unit_id] = unit

    return GameState(
        round_number=1,
        units=units_by_id,
        scores={"red": 0, "blue": 0},
        next_team="red",
        round_starter="red",
        actions_taken_this_round=0,
        status="ongoing",
    )
