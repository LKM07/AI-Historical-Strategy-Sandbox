"""Run the first scenario from a terminal with both teams controlled by people."""

from .initial_state import create_initial_state
from .models import Action, GameState, ScenarioConfig
from .rules import apply_action


def render_board(state: GameState, config: ScenarioConfig) -> str:
    """Return a readable text map of the current match state."""

    symbols = {
        "red-1": "R1",
        "red-2": "R2",
        "blue-1": "B1",
        "blue-2": "B2",
    }
    occupied = {unit.position: symbols[unit.unit_id] for unit in state.units.values()}

    lines = ["    " + "  ".join(str(column) for column in range(config.width))]
    for row in range(config.height):
        cells = []
        for column in range(config.width):
            position = (row, column)
            if position in occupied:
                cells.append(occupied[position])
            elif position in config.control_zone:
                cells.append("##")
            else:
                cells.append("--")
        lines.append(f"{row} | " + "  ".join(cells))

    return "\n".join(lines)


def play() -> None:
    """Play the scenario by entering moves for Red and Blue in turn."""

    config = ScenarioConfig()
    state = create_initial_state(config)

    print("AI Historical Strategy Sandbox — terminal prototype")
    print("Both teams are controlled by people. Type q when asked for a unit to quit.")
    print("The ## cells form the central control zone. Coordinates are row column.\n")

    while state.status == "ongoing":
        print(render_board(state, config))
        print(
            f"\nRound {state.round_number}/{config.max_rounds} | "
            f"Score: Red {state.scores['red']} - {state.scores['blue']} Blue"
        )
        available_units = sorted(
            unit.unit_id
            for unit in state.units.values()
            if unit.team == state.next_team
        )
        print(f"{state.next_team.title()} to move. Units: {', '.join(available_units)}")

        unit_id = input("Unit ID (or q to quit): ").strip().lower()
        if unit_id == "q":
            print("Match ended early by the players.")
            return

        destination_text = input("Destination row and column (example: 2 1): ").strip()
        try:
            destination_parts = destination_text.split()
            if len(destination_parts) != 2:
                raise ValueError("Enter exactly two numbers: row column.")
            destination = (int(destination_parts[0]), int(destination_parts[1]))
            action = Action(
                team=state.next_team,
                unit_id=unit_id,
                destination=destination,
            )
            previous_round = state.round_number
            state = apply_action(state, action, config)
        except (ValueError, KeyError) as error:
            print(f"Move rejected: {error}\n")
            continue

        if state.round_number != previous_round or state.status != "ongoing":
            print(
                f"Round result — Red {state.scores['red']} - "
                f"{state.scores['blue']} Blue\n"
            )

    print(render_board(state, config))
    print(f"\nFinal score: Red {state.scores['red']} - {state.scores['blue']} Blue")
    if state.status == "draw":
        print("The match is a draw.")
    else:
        winner = "Red" if state.status == "red_won" else "Blue"
        print(f"{winner} wins.")


if __name__ == "__main__":
    play()
