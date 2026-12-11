"""Terrain, occupancy-aware pathfinding, matched conditions, and legacy replay."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from src.strategy_sandbox.cli import render_board
from src.strategy_sandbox.experiments import compare_policies, verify_report
from src.strategy_sandbox.initial_state import create_initial_state
from src.strategy_sandbox.models import Action
from src.strategy_sandbox.pathfinding import shortest_path
from src.strategy_sandbox.policies import choose_action, legal_actions
from src.strategy_sandbox.recording import MatchSession, replay_record
from src.strategy_sandbox.rules import apply_action
from src.strategy_sandbox.scenarios import SCENARIO_NAMES, get_scenario


ROOT = Path(__file__).resolve().parents[1]


class TerrainTests(unittest.TestCase):
    def test_scenarios_match_draft_and_control_differs_only_in_walls(self):
        terrain, control = get_scenario("two_routes"), get_scenario("route_control")
        self.assertEqual(replace(terrain, blocked_cells=frozenset()), control)
        proposal = json.loads((ROOT / "scenarios/two_routes.proposal.json").read_text())
        self.assertEqual(terrain.blocked_cells, frozenset(map(tuple, proposal["blocked_cells"])))
        self.assertEqual(terrain.control_zone, frozenset(map(tuple, proposal["control_zone"])))
        self.assertEqual((terrain.width, terrain.height, terrain.max_rounds), (9, 9, 16))
        self.assertEqual([unit.position for unit in terrain.starting_units], [tuple(unit["position"]) for unit in proposal["starting_units"]])

    def test_bad_scenario_configuration_is_rejected(self):
        config = get_scenario("two_routes")
        invalid = (
            replace(config, width=0), replace(config, target_score=True),
            replace(config, control_zone=frozenset()),
            replace(config, blocked_cells=config.blocked_cells | {(3, 3)}),
            replace(config, blocked_cells=config.blocked_cells | {(3, 0)}),
            replace(config, blocked_cells=config.blocked_cells | {(9, 0)}),
            replace(config, starting_units=(config.starting_units[0], config.starting_units[0])),
        )
        for candidate in invalid:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                create_initial_state(candidate)
        with self.assertRaises(ValueError):
            get_scenario("unknown")

    def test_wall_move_is_rejected_and_recorded_without_state_change(self):
        session = MatchSession("two_routes")
        session.submit(Action("red", "red-1", (3, 1)))
        session.submit(Action("blue", "blue-1", (3, 7)))
        before = deepcopy(session.state)
        rejected = session.submit(Action("blue", "blue-1", (3, 6)))
        self.assertFalse(rejected["accepted"])
        self.assertIn("impassable", rejected["reason"])
        self.assertEqual(session.state, before)
        self.assertEqual(replay_record(session.to_record()).state, before)
        self.assertEqual(render_board(session.state, session.config).count("XX"), 8)
        self.assertNotIn(Action("blue", "blue-1", (3, 6)), legal_actions(session.state, session.config))

    def test_direct_and_blocked_gate_routes_for_all_four_starts(self):
        config = get_scenario("two_routes")
        for unit in config.starting_units:
            with self.subTest(unit=unit.unit_id):
                gate = (4, 2 if unit.team == "red" else 6)
                direct = shortest_path(unit.position, config.control_zone, config)
                detour = shortest_path(unit.position, config.control_zone, config, {gate})
                control = shortest_path(unit.position, config.control_zone, get_scenario("route_control"))
                self.assertEqual([len(route) - 1 for route in (control, direct, detour)], [3, 4, 7])
                self.assertIn(gate, direct)
                self.assertNotIn(gate, detour)
                for route in (direct, detour):
                    self.assertFalse(set(route) & config.blocked_cells)
                    for first, second in zip(route, route[1:]):
                        self.assertEqual(abs(first[0] - second[0]) + abs(first[1] - second[1]), 1)

    def test_unreachable_and_start_at_goal_are_distinct(self):
        config = get_scenario("two_routes")
        self.assertIsNone(shortest_path((3, 0), config.control_zone, config, {(2, 0), (3, 1), (4, 0)}))
        self.assertIsNone(shortest_path((3, 2), config.control_zone, config))
        self.assertIsNone(shortest_path((3, 0), config.control_zone, config, config.control_zone))
        self.assertEqual(shortest_path((3, 3), config.control_zone, config, {(3, 3)}), ((3, 3),))

    def test_policy_reacts_to_occupied_gate_without_modifying_input(self):
        config = get_scenario("two_routes")
        state = create_initial_state(config)
        # Constructed occupancy probe, deliberately separate from match outcomes.
        state.units["blue-1"] = replace(state.units["blue-1"], position=(4, 2))
        before = deepcopy(state)
        decision = choose_action("nearest_route", state, config)
        after = apply_action(state, decision.action, config)
        unit = after.units[decision.action.unit_id]
        route = shortest_path(unit.position, config.control_zone, config, {u.position for u in after.units.values()})
        self.assertEqual(len(route) - 1, 6)
        self.assertNotIn((4, 2), route)
        self.assertEqual(state, before)
        self.assertIn("BFS", decision.explanation)

    def test_unreachable_teammate_has_explicit_finite_penalty(self):
        config = get_scenario("two_routes")
        config = replace(config, blocked_cells=config.blocked_cells | {(4, 0), (5, 1), (6, 0)})
        state = create_initial_state(config)
        decision = choose_action("team_route", state, config)
        self.assertTrue(all(candidate.score[1] >= 82 for candidate in decision.candidates))
        self.assertIn("unreachable route contributes 82", decision.explanation)

    def test_matched_experiments_complete_legally_and_reproduce_observed_reversal(self):
        for name, winner in (("route_control", "team_route"), ("two_routes", "nearest_route")):
            with self.subTest(scenario=name):
                report = compare_policies(name)
                self.assertEqual(verify_report(report), report)
                self.assertEqual(report["summary"][winner]["wins"], 2)
                self.assertTrue(all(match["metrics"]["status"] == "draw" for match in report["self_play"]))
                for match in report["comparisons"] + report["self_play"]:
                    config = get_scenario(name)
                    for event in match["record"]["events"]:
                        self.assertTrue(event["accepted"])
                        self.assertNotIn(tuple(event["action"]["destination"]), config.blocked_cells)
                    self.assertTrue(match["record"]["complete"])

    def test_route_records_are_versioned_and_edited_geometry_is_rejected(self):
        for name in SCENARIO_NAMES:
            session = MatchSession(name)
            record = session.to_record()
            self.assertEqual(record["format_version"], 1 if name == "open" else 2)
            self.assertEqual(replay_record(record).to_record(), record)
        record = MatchSession("two_routes").to_record()
        record["scenario"]["blocked_cells"].pop()
        with self.assertRaisesRegex(ValueError, "scenario"):
            replay_record(record)

    def test_legacy_record_and_report_are_unchanged_from_pre_terrain_code(self):
        record = json.loads((ROOT / "tests/fixtures/legacy_match_v1.json").read_text(encoding="utf-8"))
        self.assertEqual(replay_record(record).to_record(), record)
        digest = sha256(json.dumps(compare_policies(), sort_keys=True).encode()).hexdigest()
        expected = (ROOT / "tests/fixtures/legacy_report_v1.sha256").read_text().strip()
        self.assertEqual(digest, expected)

    def test_route_decisions_remain_mirrored_across_sides(self):
        config = get_scenario("two_routes")
        red = create_initial_state(config)
        blue = replace(red, next_team="blue", round_starter="blue")
        for policy in ("nearest_route", "team_route"):
            first = choose_action(policy, red, config).action
            second = choose_action(policy, blue, config).action
            self.assertEqual(second.unit_id, first.unit_id.replace("red", "blue"))
            self.assertEqual(second.destination, (first.destination[0], config.width - 1 - first.destination[1]))

    def test_terrain_cli_save_replay_and_conflicting_flags(self):
        def run(module, *args, input_text=None):
            return subprocess.run(
                [sys.executable, "-m", f"src.strategy_sandbox.{module}", *args],
                cwd=ROOT, input=input_text, text=True, capture_output=True, timeout=20,
            )

        with tempfile.TemporaryDirectory() as directory:
            match_path, report_path = str(Path(directory) / "match.json"), str(Path(directory) / "report.json")
            played = run("cli", "--scenario", "two_routes", "--save", match_path, input_text="red-1\n3 1\nq\n")
            self.assertEqual(played.returncode, 0, played.stderr)
            self.assertIn("XX", played.stdout)
            self.assertEqual(run("cli", "--replay", match_path).returncode, 0)
            self.assertEqual(run("cli", "--demo", "--scenario", "two_routes").returncode, 2)
            self.assertEqual(run("cli", "--replay", match_path, "--scenario", "open").returncode, 2)
            experiment = run("experiments", "--scenario", "two_routes", "--save", report_path)
            self.assertEqual(experiment.returncode, 0, experiment.stderr)
            verified = run("experiments", "--replay", report_path)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertEqual(run("experiments", "--replay", report_path, "--scenario", "route_control").returncode, 2)
            corrupted = json.loads(Path(report_path).read_text(encoding="utf-8"))
            corrupted["scenario_name"] = "unknown"
            Path(report_path).write_text(json.dumps(corrupted), encoding="utf-8")
            failed = run("experiments", "--replay", report_path)
            self.assertEqual(failed.returncode, 2)
            self.assertNotIn("Traceback", failed.stderr)


if __name__ == "__main__":
    unittest.main()
