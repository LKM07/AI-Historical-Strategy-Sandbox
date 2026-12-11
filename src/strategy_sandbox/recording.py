"""Record named scenarios and replay both original and terrain match records."""

import json
from collections.abc import Iterable
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

from .initial_state import create_initial_state
from .models import Action, GameState, ScenarioConfig
from .rules import apply_action
from .scenarios import SCENARIO_NAMES, get_scenario


FORMAT_VERSION = 1
RULES_VERSION = "v0.1-control-zone-1"
TERRAIN_FORMAT_VERSION = 2
TERRAIN_RULES_VERSION = "v0.2-terrain-1"


def state_snapshot(state: GameState) -> dict:
    """Copy a state into JSON-compatible values, including lists for positions."""

    return json.loads(json.dumps(asdict(state)))


def scenario_snapshot(config: ScenarioConfig, terrain: bool = False) -> dict:
    """Include the full configuration, sorting the zone for stable output."""

    data = asdict(config)
    data["control_zone"] = sorted(config.control_zone)
    if terrain:
        data["blocked_cells"] = sorted(config.blocked_cells)
    else:
        data.pop("blocked_cells")  # Preserve the original v0.1 wire format.
    return json.loads(json.dumps(data))


class MatchSession:
    """Keep a named-scenario match and detached snapshots of its actions."""

    def __init__(self, scenario: str = "open") -> None:
        self.scenario_name = scenario
        self.config = get_scenario(scenario)
        self.state = create_initial_state(self.config)
        self._events: list[dict] = []

    def submit(self, action: Action) -> dict:
        """Record a structured attempt; a rejected action consumes no turn."""

        round_number = self.state.round_number
        reason = None
        try:
            self.state = apply_action(self.state, action, self.config)
            accepted = True
        except ValueError as error:
            accepted = False
            reason = str(error)

        event = {
            "step": len(self._events) + 1,
            "round": round_number,
            "action": {
                "team": action.team,
                "unit_id": action.unit_id,
                "destination": list(action.destination),
            },
            "accepted": accepted,
            "reason": reason,
            "state_after": state_snapshot(self.state),
        }
        self._events.append(event)
        return deepcopy(event)

    def to_record(self) -> dict:
        """Export a detached record; an unfinished match remains ongoing."""

        terrain = self.scenario_name != "open"
        return {
            "format_version": TERRAIN_FORMAT_VERSION if terrain else FORMAT_VERSION,
            "rules_version": TERRAIN_RULES_VERSION if terrain else RULES_VERSION,
            "scenario": scenario_snapshot(self.config, terrain=terrain),
            "initial_state": state_snapshot(create_initial_state(self.config)),
            "events": deepcopy(self._events),
            "final_state": state_snapshot(self.state),
            "complete": self.state.status != "ongoing",
        }


def run_actions(actions: Iterable[Action], scenario: str = "open") -> MatchSession:
    """Run a supplied sequence, recording both accepted and rejected attempts."""

    session = MatchSession(scenario)
    for action in actions:
        session.submit(action)
    return session


def save_record(session: MatchSession, path: Path) -> None:
    """Write a UTF-8 record, refusing to overwrite an existing file."""

    contents = json.dumps(session.to_record(), indent=2, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        output.write(contents)


def _read_action(data: object) -> Action:
    """Check JSON types before passing an action to the simulation rules."""

    if not isinstance(data, dict) or set(data) != {"team", "unit_id", "destination"}:
        raise ValueError("Each action needs team, unit_id, and destination fields.")
    if data["team"] not in ("red", "blue") or not isinstance(data["unit_id"], str):
        raise ValueError("Action team or unit_id has an invalid value.")
    destination = data["destination"]
    if (
        not isinstance(destination, list)
        or len(destination) != 2
        or any(type(value) is not int for value in destination)
    ):
        raise ValueError("Action destination must be a list of two integers.")
    return Action(data["team"], data["unit_id"], tuple(destination))


def replay_record(record: object) -> MatchSession:
    """Recompute every event and reject records that disagree with the engine.

    Only registered configurations and their associated versions are supported.
    This checks consistency, not the authenticity or origin of a record.
    """

    if not isinstance(record, dict):
        raise ValueError("Invalid match record fields.")
    version = record.get("format_version")
    if type(version) is not int or version not in (FORMAT_VERSION, TERRAIN_FORMAT_VERSION):
        raise ValueError("Unsupported match record version.")
    names = ("open",) if version == FORMAT_VERSION else SCENARIO_NAMES[1:]
    session = None
    for name in names:
        candidate = MatchSession(name)
        if record.get("scenario") == candidate.to_record()["scenario"]:
            session = candidate
            break
    if session is None:
        raise ValueError("Unsupported or inconsistent record field: scenario.")
    expected = session.to_record()
    if not isinstance(record, dict) or set(record) != set(expected):
        raise ValueError("Invalid match record fields.")
    for field in ("format_version", "rules_version", "scenario", "initial_state"):
        if record[field] != expected[field]:
            raise ValueError(f"Unsupported or inconsistent record field: {field}.")
    if not isinstance(record["events"], list):
        raise ValueError("Record events must be a list.")

    for step, saved_event in enumerate(record["events"], start=1):
        if not isinstance(saved_event, dict):
            raise ValueError(f"Invalid event at step {step}.")
        try:
            action = _read_action(saved_event.get("action"))
        except ValueError as error:
            raise ValueError(f"Invalid action at step {step}: {error}") from error
        computed_event = session.submit(action)
        if computed_event != saved_event:
            raise ValueError(f"Replay mismatch at step {step}.")

    if session.to_record() != record:
        raise ValueError("Replay mismatch in final state or completion flag.")
    return session


def load_replay(path: Path) -> MatchSession:
    """Load a JSON record and reconstruct it through the rules engine."""

    with path.open(encoding="utf-8-sig") as source:
        return replay_record(json.load(source))
