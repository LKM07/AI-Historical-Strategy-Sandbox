"""Validate actions and apply them to a match state."""

from dataclasses import replace

from .models import Action, GameState, ScenarioConfig, Team


def validate_action(
    state: GameState,
    action: Action,
    config: ScenarioConfig,
) -> None:
    """Raise ValueError when an action is not legal in the current state."""

    if state.status != "ongoing":
        raise ValueError("The match has already ended.")

    if state.actions_taken_this_round not in (0, 1):
        raise ValueError("The match state has an invalid action count for this round.")

    if action.team != state.next_team:
        raise ValueError(f"It is {state.next_team}'s turn, not {action.team}'s turn.")

    unit = state.units.get(action.unit_id)
    if unit is None:
        raise ValueError(f"Unknown unit ID: {action.unit_id}")

    if unit.team != action.team:
        raise ValueError(f"Unit {action.unit_id} does not belong to {action.team}.")

    destination_row, destination_column = action.destination
    if not (0 <= destination_row < config.height):
        raise ValueError("The destination row is outside the map.")
    if not (0 <= destination_column < config.width):
        raise ValueError("The destination column is outside the map.")
    if action.destination in config.blocked_cells:
        raise ValueError("The destination is impassable terrain.")

    current_row, current_column = unit.position
    row_distance = abs(destination_row - current_row)
    column_distance = abs(destination_column - current_column)
    if row_distance + column_distance != 1:
        raise ValueError("A move must go exactly one square up, down, left, or right.")

    for other_unit in state.units.values():
        if (
            other_unit.unit_id != unit.unit_id
            and other_unit.position == action.destination
        ):
            raise ValueError(f"The destination is occupied by {other_unit.unit_id}.")


def apply_action(
    state: GameState,
    action: Action,
    config: ScenarioConfig,
) -> GameState:
    """Return a new state after one legal move and its required round updates.

    The input state is left unchanged. Invalid actions raise ValueError before
    any new state is returned.
    """

    validate_action(state, action, config)

    unit = state.units[action.unit_id]
    updated_units = dict(state.units)
    updated_units[action.unit_id] = replace(unit, position=action.destination)

    updated_state = replace(
        state,
        units=updated_units,
        scores=dict(state.scores),
        next_team=_other_team(action.team),
        actions_taken_this_round=state.actions_taken_this_round + 1,
    )

    if updated_state.actions_taken_this_round == 2:
        return _finish_round(updated_state, config)

    return updated_state


def _finish_round(state: GameState, config: ScenarioConfig) -> GameState:
    """Score control of the zone, then advance or end the match."""

    units_in_zone = {
        team: sum(
            1
            for unit in state.units.values()
            if unit.team == team and unit.position in config.control_zone
        )
        for team in ("red", "blue")
    }

    scores = dict(state.scores)
    if units_in_zone["red"] > units_in_zone["blue"]:
        scores["red"] += 1
    elif units_in_zone["blue"] > units_in_zone["red"]:
        scores["blue"] += 1

    if scores["red"] >= config.target_score:
        return replace(state, scores=scores, status="red_won")
    if scores["blue"] >= config.target_score:
        return replace(state, scores=scores, status="blue_won")

    if state.round_number >= config.max_rounds:
        if scores["red"] > scores["blue"]:
            status = "red_won"
        elif scores["blue"] > scores["red"]:
            status = "blue_won"
        else:
            status = "draw"
        return replace(state, scores=scores, status=status)

    next_round_starter = _other_team(state.round_starter)
    return replace(
        state,
        round_number=state.round_number + 1,
        scores=scores,
        next_team=next_round_starter,
        round_starter=next_round_starter,
        actions_taken_this_round=0,
    )


def _other_team(team: Team) -> Team:
    """Return the opposing team."""

    return "blue" if team == "red" else "red"
