"""Behavior checks for scoring, immutable history, and reproducible records."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from src.strategy_sandbox.demo import DEMO_ACTIONS
from src.strategy_sandbox.initial_state import create_initial_state
from src.strategy_sandbox.models import Action, ScenarioConfig
from src.strategy_sandbox.recording import (
    MatchSession, load_replay, replay_record, run_actions, save_record,
)
from src.strategy_sandbox.rules import apply_action


REPO_ROOT = Path(__file__).resolve().parents[1]


class RulesTests(unittest.TestCase):
    def test_first_mover_alternates_only_after_both_actions(self):
        session = MatchSession()
        session.submit(DEMO_ACTIONS[0])
        self.assertEqual((session.state.round_number, session.state.next_team), (1, "blue"))
        session.submit(DEMO_ACTIONS[1])
        self.assertEqual((session.state.round_number, session.state.next_team), (2, "blue"))
        session.submit(DEMO_ACTIONS[2])
        session.submit(DEMO_ACTIONS[3])
        self.assertEqual((session.state.round_number, session.state.next_team), (3, "red"))
        self.assertEqual(session.state.scores, {"red": 0, "blue": 0})

    def test_scoring_occurs_at_round_end_without_changing_previous_states(self):
        config = ScenarioConfig()
        state = create_initial_state(config)
        history = []
        for action in DEMO_ACTIONS:
            history.append((state, deepcopy(state)))
            state = apply_action(state, action, config)
        for original, snapshot in history:
            self.assertEqual(original, snapshot)
        self.assertEqual(history[7][0].scores["red"], 0)
        self.assertEqual(history[8][0].scores["red"], 1)
        self.assertEqual(state.status, "red_won")
        self.assertEqual(state.round_number, 6)
        self.assertEqual(state.scores, {"red": 3, "blue": 0})

    def test_invalid_actions_preserve_state(self):
        config = ScenarioConfig()
        initial = create_initial_state(config)
        actions = (
            Action("blue", "blue-1", (2, 5)),
            Action("red", "blue-1", (2, 5)),
            Action("red", "missing", (2, 1)),
            Action("red", "red-1", (2, -1)),
            Action("red", "red-1", (3, 1)),
            Action("red", "red-1", (2, 0)),
        )
        for action in actions:
            with self.subTest(action=action):
                before = deepcopy(initial)
                with self.assertRaises(ValueError):
                    apply_action(initial, action, config)
                self.assertEqual(initial, before)
        occupied = deepcopy(initial)
        occupied.units["red-2"] = replace(occupied.units["red-2"], position=(2, 1))
        with self.assertRaisesRegex(ValueError, "occupied"):
            apply_action(occupied, Action("red", "red-1", (2, 1)), config)

    def test_round_limit_can_end_in_a_draw(self):
        actions = []
        for round_number in range(1, 9):
            row = 1 if round_number % 2 else 2
            pair = [Action("red", "red-1", (row, 0)), Action("blue", "blue-1", (row, 6))]
            actions.extend(pair if round_number % 2 else reversed(pair))
        session = run_actions(actions)
        self.assertEqual(session.state.status, "draw")
        self.assertEqual(session.state.round_number, 8)
        self.assertTrue(all(event["accepted"] for event in session.to_record()["events"]))

    def test_round_limit_uses_score_even_before_target_is_reached(self):
        config = ScenarioConfig(max_rounds=4)
        state = create_initial_state(config)
        for action in DEMO_ACTIONS[:8]:
            state = apply_action(state, action, config)
        self.assertEqual(state.status, "red_won")
        self.assertEqual(state.scores["red"], 1)


class RecordingTests(unittest.TestCase):
    def test_demo_is_repeatable_and_replays_to_the_same_result(self):
        first = run_actions(DEMO_ACTIONS).to_record()
        second = run_actions(DEMO_ACTIONS).to_record()
        self.assertEqual(first, second)
        self.assertEqual(replay_record(first).to_record(), first)
        self.assertEqual(first["final_state"]["status"], "red_won")
        self.assertTrue(first["complete"])

    def test_rejected_attempt_is_recorded_and_does_not_consume_a_turn(self):
        illegal = Action("red", "red-1", (2, 2))
        session = run_actions((illegal, *DEMO_ACTIONS))
        record = session.to_record()
        self.assertFalse(record["events"][0]["accepted"])
        self.assertEqual(record["events"][0]["state_after"], record["initial_state"])
        self.assertTrue(record["events"][1]["accepted"])
        self.assertEqual(replay_record(record).state, session.state)

    def test_action_after_match_end_is_rejected(self):
        session = run_actions(DEMO_ACTIONS)
        before = deepcopy(session.state)
        event = session.submit(Action("blue", "blue-2", (4, 5)))
        self.assertFalse(event["accepted"])
        self.assertEqual(session.state, before)
        self.assertEqual(replay_record(session.to_record()).state, before)

    def test_recorded_snapshots_do_not_alias_live_state_or_returned_events(self):
        session = MatchSession()
        event = session.submit(DEMO_ACTIONS[0])
        event["state_after"]["scores"]["red"] = 90
        exported = session.to_record()
        exported["events"][0]["state_after"]["scores"]["red"] = 80
        session.state.scores["red"] = 70
        self.assertEqual(session.to_record()["events"][0]["state_after"]["scores"]["red"], 0)

    def test_empty_and_partial_matches_replay_without_inventing_a_winner(self):
        for actions in ((), DEMO_ACTIONS[:1]):
            with self.subTest(actions=actions):
                record = run_actions(actions).to_record()
                self.assertFalse(record["complete"])
                self.assertEqual(replay_record(record).state.status, "ongoing")

    def test_modified_result_version_scenario_or_event_is_rejected(self):
        record = run_actions(DEMO_ACTIONS).to_record()
        changes = (
            ("final_state", {**record["final_state"], "status": "blue_won"}),
            ("rules_version", "unknown-version"),
            ("scenario", {**record["scenario"], "target_score": 99}),
            ("complete", False),
        )
        for field, value in changes:
            with self.subTest(field=field):
                modified = deepcopy(record)
                modified[field] = value
                with self.assertRaises(ValueError):
                    replay_record(modified)
        modified = deepcopy(record)
        modified["events"][0]["state_after"]["scores"]["red"] = 99
        with self.assertRaisesRegex(ValueError, "step 1"):
            replay_record(modified)

    def test_malformed_actions_are_rejected_before_simulation(self):
        record = run_actions(DEMO_ACTIONS[:1]).to_record()
        for destination in ([2], [2, True], [2.0, 1], "2 1", None):
            with self.subTest(destination=destination):
                modified = deepcopy(record)
                modified["events"][0]["action"]["destination"] = destination
                with self.assertRaisesRegex(ValueError, "Invalid action at step 1"):
                    replay_record(modified)

    def test_saved_record_reloads_and_cannot_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "match.json"
            session = run_actions(DEMO_ACTIONS)
            save_record(session, path)
            before = path.read_bytes()
            self.assertEqual(load_replay(path).to_record(), session.to_record())
            with self.assertRaises(FileExistsError):
                save_record(MatchSession(), path)
            self.assertEqual(path.read_bytes(), before)


class TerminalTests(unittest.TestCase):
    def run_cli(self, *args, input_text=None):
        return subprocess.run(
            [sys.executable, "-m", "src.strategy_sandbox.cli", *args],
            cwd=REPO_ROOT, input=input_text, capture_output=True, text=True, timeout=10,
        )

    def test_demo_save_and_replay_commands_and_error_message(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.json"
            demo = self.run_cli("--demo", "--save", str(path))
            self.assertEqual(demo.returncode, 0, demo.stderr)
            self.assertIn("Red wins.", demo.stdout)
            replay = self.run_cli("--replay", str(path))
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertIn("Replay verified", replay.stdout)
            before = path.read_bytes()
            refused = self.run_cli("--demo", "--save", str(path))
            self.assertEqual(refused.returncode, 2)
            self.assertEqual(path.read_bytes(), before)
            path.write_text('{"broken": true}', encoding="utf-8")
            broken = self.run_cli("--replay", str(path))
            self.assertEqual(broken.returncode, 2)
            self.assertNotIn("Traceback", broken.stderr)

    def test_manual_invalid_move_then_quit_saves_partial_match(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partial.json"
            result = self.run_cli("--save", str(path), input_text="red-1\n2 2\nred-1\n2 1\nq\n")
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual([event["accepted"] for event in record["events"]], [False, True])
            self.assertFalse(record["complete"])
            self.assertEqual(load_replay(path).state.next_team, "blue")


if __name__ == "__main__":
    unittest.main()
