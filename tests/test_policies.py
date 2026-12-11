"""Behavior checks for decision-making, side swaps, and experiment auditing."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from src.strategy_sandbox.demo import DEMO_ACTIONS
from src.strategy_sandbox.experiments import compare_policies, verify_report
from src.strategy_sandbox.models import Action, Unit
from src.strategy_sandbox.policies import POLICY_NAMES, choose_action, legal_actions
from src.strategy_sandbox.recording import MatchSession, replay_record, run_actions
from src.strategy_sandbox.rules import validate_action


REPO_ROOT = Path(__file__).resolve().parents[1]


class PolicyTests(unittest.TestCase):
    def test_enumeration_matches_the_engine_and_excludes_illegal_moves(self):
        session = run_actions(DEMO_ACTIONS[:4])
        expected = set()
        for unit in session.state.units.values():
            for row in range(session.config.height):
                for column in range(session.config.width):
                    action = Action(session.state.next_team, unit.unit_id, (row, column))
                    try:
                        validate_action(session.state, action, session.config)
                    except ValueError:
                        continue
                    expected.add(action)
        actual = legal_actions(session.state, session.config)
        self.assertEqual(set(actual), expected)
        self.assertEqual(len(actual), len(expected))

    def test_team_policy_moves_second_unit_while_nearest_policy_keeps_first(self):
        session = run_actions(DEMO_ACTIONS[:4])
        self.assertEqual(session.state.next_team, "red")
        nearest = choose_action("nearest_unit", session.state, session.config)
        team = choose_action("team_control", session.state, session.config)
        self.assertEqual(nearest.action.unit_id, "red-1")
        self.assertEqual(team.action, Action("red", "red-2", (4, 1)))

    def test_decisions_are_pure_repeatable_and_independent_of_dictionary_order(self):
        session = MatchSession()
        before = deepcopy(session.state)
        reversed_state = deepcopy(session.state)
        reversed_state.units = dict(reversed(list(reversed_state.units.items())))
        for policy in POLICY_NAMES:
            with self.subTest(policy=policy):
                decision = choose_action(policy, session.state, session.config)
                self.assertEqual(decision, choose_action(policy, session.state, session.config))
                self.assertEqual(decision, choose_action(policy, reversed_state, session.config))
                self.assertEqual(session.state, before)
                self.assertIn(decision.action, [candidate.action for candidate in decision.candidates])
                self.assertEqual(len(decision.candidates), len(legal_actions(before, session.config)))

    def test_horizontal_mirror_and_side_swap_mirror_the_chosen_action(self):
        session = run_actions(DEMO_ACTIONS[:4])
        original = session.state
        mirrored = deepcopy(original)

        def swap_team(team):
            return "blue" if team == "red" else "red"

        def swap_id(unit_id):
            team, number = unit_id.split("-")
            return f"{swap_team(team)}-{number}"

        def mirror(position):
            return position[0], session.config.width - 1 - position[1]

        mirrored.units = {
            swap_id(unit.unit_id): Unit(swap_id(unit.unit_id), swap_team(unit.team), mirror(unit.position))
            for unit in original.units.values()
        }
        mirrored.next_team = swap_team(original.next_team)
        mirrored.round_starter = swap_team(original.round_starter)
        mirrored.scores = {swap_team(team): score for team, score in original.scores.items()}
        for policy in POLICY_NAMES:
            with self.subTest(policy=policy):
                action = choose_action(policy, original, session.config).action
                counterpart = choose_action(policy, mirrored, session.config).action
                self.assertEqual(counterpart, Action(swap_team(action.team), swap_id(action.unit_id), mirror(action.destination)))

    def test_terminal_state_and_unknown_policy_do_not_produce_actions(self):
        session = run_actions(DEMO_ACTIONS)
        self.assertEqual(legal_actions(session.state, session.config), ())
        with self.assertRaisesRegex(ValueError, "No legal action"):
            choose_action("team_control", session.state, session.config)
        with self.assertRaisesRegex(ValueError, "Unknown policy"):
            choose_action("imaginary", MatchSession().state, session.config)


class ExperimentTests(unittest.TestCase):
    def test_complete_side_swaps_and_self_play_with_replayable_engine_records(self):
        report = compare_policies()
        self.assertEqual(report, compare_policies())
        self.assertEqual(verify_report(report), report)
        self.assertEqual(report["summary"]["team_control"], {"wins": 2, "draws": 0, "losses": 0})
        self.assertEqual(report["summary"]["nearest_unit"], {"wins": 0, "draws": 0, "losses": 2})
        self.assertEqual([match["metrics"]["status"] for match in report["comparisons"]], ["blue_won", "red_won"])
        self.assertTrue(all(match["metrics"]["status"] == "draw" for match in report["self_play"]))
        for match in report["comparisons"] + report["self_play"]:
            self.assertTrue(match["record"]["complete"])
            self.assertEqual(replay_record(match["record"]).state.status, match["metrics"]["status"])
            self.assertEqual(len(match["decisions"]), match["metrics"]["actions"])
            self.assertEqual(sum(match["metrics"]["moves_by_unit"].values()), match["metrics"]["actions"])
            for decision, event in zip(match["decisions"], match["record"]["events"]):
                self.assertTrue(event["accepted"])
                self.assertEqual(decision["action"], event["action"])
                self.assertEqual(decision["policy"], match["policies"][event["action"]["team"]])

    def test_explanations_candidate_scores_and_metrics_are_recomputed(self):
        original = compare_policies()
        for field in ("explanation", "candidate", "metrics", "summary"):
            with self.subTest(field=field):
                modified = deepcopy(original)
                match = modified["comparisons"][0]
                if field == "explanation":
                    match["decisions"][0]["explanation"] = "Unsupported claim"
                elif field == "candidate":
                    match["decisions"][0]["candidates"][0]["score"][0] = 99
                elif field == "metrics":
                    match["metrics"]["rounds"] = 99
                else:
                    modified["summary"]["nearest_unit"]["wins"] = 99
                with self.assertRaisesRegex(ValueError, "disagrees"):
                    verify_report(modified)

    def test_bad_versions_missing_matches_and_changed_winner_are_rejected(self):
        original = compare_policies()
        for field, value in (("policy_version", "unknown"), ("comparisons", []), ("self_play", None)):
            modified = deepcopy(original)
            modified[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_report(modified)
        modified = deepcopy(original)
        modified["comparisons"][0]["record"]["final_state"]["status"] = "red_won"
        with self.assertRaisesRegex(ValueError, "Replay mismatch"):
            verify_report(modified)

    def test_cli_save_trace_replay_and_refusal_to_overwrite(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, "-m", "src.strategy_sandbox.experiments", *args],
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=15,
            )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policies.json"
            saved = run("--save", str(path), "--trace")
            self.assertEqual(saved.returncode, 0, saved.stderr)
            self.assertIn("legal actions", saved.stdout)
            self.assertIn("2 wins, 0 draws, 0 losses", saved.stdout)
            loaded = run("--replay", str(path))
            self.assertEqual(loaded.returncode, 0, loaded.stderr)
            self.assertIn("Policy report verified", loaded.stdout)
            before = path.read_bytes()
            self.assertEqual(run("--save", str(path)).returncode, 2)
            self.assertEqual(path.read_bytes(), before)
            modified = json.loads(before)
            modified["policy_version"] = "unknown"
            path.write_text(json.dumps(modified), encoding="utf-8")
            failed = run("--replay", str(path))
            self.assertEqual(failed.returncode, 2)
            self.assertNotIn("Traceback", failed.stderr)


if __name__ == "__main__":
    unittest.main()
