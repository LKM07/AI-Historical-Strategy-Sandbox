"""Play, demonstrate, record, and replay the first terminal scenario."""

import argparse
from pathlib import Path

from .demo import DEMO_ACTIONS
from .models import Action, GameState, ScenarioConfig
from .recording import MatchSession, load_replay, run_actions, save_record
from .scenarios import SCENARIO_NAMES


def render_board(state: GameState, config: ScenarioConfig) -> str:
    """Return a readable text map of the current match state."""

    symbols = {
        "red-1": "R1",
        "red-2": "R2",
        "blue-1": "B1",
        "blue-2": "B2",
    }
    occupied = {unit.position: symbols[unit.unit_id] for unit in state.units.values()}

    lines = ["    " + "  ".join(f"{column:<2}" for column in range(config.width))]
    for row in range(config.height):
        cells = []
        for column in range(config.width):
            position = (row, column)
            if position in occupied:
                cells.append(occupied[position])
            elif position in config.blocked_cells:
                cells.append("XX")
            elif position in config.control_zone:
                cells.append("##")
            else:
                cells.append("--")
        lines.append(f"{row} | " + "  ".join(cells))

    return "\n".join(lines)


def play(scenario: str = "open") -> MatchSession:
    """Play the scenario by entering moves for Red and Blue in turn."""

    session = MatchSession(scenario)
    config = session.config

    print("AI Historical Strategy Sandbox - terminal prototype")
    print("Both teams are controlled by people. Type q when asked for a unit to quit.")
    print(f"Scenario: {scenario}. ## = control zone; XX = impassable terrain.")
    print("Coordinates are row column.\n")

    while session.state.status == "ongoing":
        state = session.state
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

        try:
            unit_id = input("Unit ID (or q to quit): ").strip().lower()
            if unit_id == "q":
                print("Match ended early by the players; its status is still ongoing.")
                return session
            destination_text = input("Destination row and column (example: 2 1): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nInput ended; the partial match is still ongoing.")
            return session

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
        except ValueError as error:
            print(f"Invalid input: {error}\n")
            continue

        previous_round = state.round_number
        event = session.submit(action)
        if not event["accepted"]:
            print(f"Move rejected: {event['reason']}\n")
            continue
        state = session.state
        if state.round_number != previous_round or state.status != "ongoing":
            print(
                f"Round result - Red {state.scores['red']} - "
                f"{state.scores['blue']} Blue\n"
            )

    print_result(session)
    return session


def print_result(session: MatchSession) -> None:
    """Show the engine's final result, or identify an unfinished match."""

    state = session.state
    print(render_board(state, session.config))
    print(f"\nScore: Red {state.scores['red']} - {state.scores['blue']} Blue")
    if state.status == "draw":
        print("The match is a draw.")
    elif state.status == "ongoing":
        print("Partial match: no final winner yet.")
    else:
        winner = "Red" if state.status == "red_won" else "Blue"
        print(f"{winner} wins.")


def print_events(session: MatchSession) -> None:
    """Show the action sequence with acceptance reasons and score progression."""

    for event in session.to_record()["events"]:
        action = event["action"]
        result = "accepted" if event["accepted"] else f"rejected: {event['reason']}"
        scores = event["state_after"]["scores"]
        print(
            f"Step {event['step']:02}, round {event['round']}: "
            f"{action['team']} {action['unit_id']} -> {action['destination']} | "
            f"{result} | Red {scores['red']} - {scores['blue']} Blue"
        )
    print_result(session)


def main() -> None:
    parser = argparse.ArgumentParser(description="Play or replay the v0.1 scenario.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Run the supplied teaching sequence.")
    mode.add_argument("--replay", type=Path, help="Recompute and verify a saved JSON record.")
    parser.add_argument("--save", type=Path, help="Save a JSON record to a new file.")
    parser.add_argument("--scenario", choices=SCENARIO_NAMES, help="Manual-play scenario (default: open).")
    args = parser.parse_args()
    if args.replay is not None and args.scenario is not None:
        parser.error("Replay reads the scenario from its record; omit --scenario.")
    if args.demo and args.scenario not in (None, "open"):
        parser.error("The scripted demo is defined only for the open scenario.")

    if args.save is not None and args.save.exists():
        parser.error(f"Output already exists: {args.save}. Choose a new filename.")
    try:
        if args.replay is not None:
            session = load_replay(args.replay)
            print("Replay verified: every recorded step agrees with the rules engine.")
            print_events(session)
        elif args.demo:
            print("Scripted teaching demo; this is not an AI comparison.")
            session = run_actions(DEMO_ACTIONS)
            print_events(session)
        else:
            session = play(args.scenario or "open")
        if args.save is not None:
            save_record(session, args.save)
            print(f"Saved match record: {args.save}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
