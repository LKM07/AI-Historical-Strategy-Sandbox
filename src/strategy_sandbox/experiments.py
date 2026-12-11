"""Compare baseline policies with sides swapped and self-play controls."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .policies import (
    ALL_POLICY_NAMES, POLICY_NAMES, POLICY_VERSION,
    ROUTING_POLICY_NAMES, ROUTING_POLICY_VERSION, choose_action,
)
from .recording import MatchSession, replay_record
from .scenarios import SCENARIO_NAMES, get_scenario


def run_policy_match(red_policy: str, blue_policy: str, scenario: str = "open") -> dict:
    """Run a complete match and retain all evaluated choices for each action."""

    if red_policy not in ALL_POLICY_NAMES or blue_policy not in ALL_POLICY_NAMES:
        raise ValueError("A match requires two supported policy names.")
    policies = {"red": red_policy, "blue": blue_policy}
    session = MatchSession(scenario)
    decisions = []
    moves = {unit_id: 0 for unit_id in session.state.units}
    while session.state.status == "ongoing":
        if len(decisions) >= 2 * session.config.max_rounds:
            raise ValueError("Match exceeded its action budget without reaching an outcome.")
        team = session.state.next_team
        decision = choose_action(policies[team], session.state, session.config)
        event = session.submit(decision.action)
        if not event["accepted"]:
            raise ValueError(f"Policy submitted an illegal move: {event['reason']}")
        decisions.append(json.loads(json.dumps(asdict(decision))))
        moves[decision.action.unit_id] += 1

    return {
        "policies": policies,
        "decisions": decisions,
        "record": session.to_record(),
        "metrics": {
            "status": session.state.status,
            "rounds": session.state.round_number,
            "actions": len(decisions),
            "scores": dict(session.state.scores),
            "moves_by_unit": moves,
            "final_zone_units": {
                team: sum(
                    unit.team == team and unit.position in session.config.control_zone
                    for unit in session.state.units.values()
                )
                for team in ("red", "blue")
            },
        },
    }


def compare_policies(scenario: str = "open") -> dict:
    """Run two side assignments plus one self-play match for each policy."""

    get_scenario(scenario)  # Reject unknown scenarios before running a match.
    terrain = scenario != "open"
    names = ROUTING_POLICY_NAMES if terrain else POLICY_NAMES
    first, second = names
    comparisons = [run_policy_match(first, second, scenario), run_policy_match(second, first, scenario)]
    controls = [run_policy_match(policy, policy, scenario) for policy in names]
    summary = {policy: {"wins": 0, "draws": 0, "losses": 0} for policy in names}
    for match in comparisons:
        status = match["metrics"]["status"]
        for team, policy in match["policies"].items():
            result = "draws" if status == "draw" else "wins" if status == f"{team}_won" else "losses"
            summary[policy][result] += 1
    report = {
        "report_version": 2 if terrain else 1,
        "policy_version": ROUTING_POLICY_VERSION if terrain else POLICY_VERSION,
        "conditions": {
            "scenario": scenario if terrain else "fixed-v0.1-control-zone",
            "information": "full board for both policies",
            "search": "one-step greedy evaluation of every legal move",
            "randomness": "none",
            "summary_scope": "the two cross-policy matches only; self-play is separate",
        },
        "comparisons": comparisons,
        "self_play": controls,
        "summary": summary,
    }
    if terrain:
        report["scenario_name"] = scenario
    return report


def verify_report(report: object) -> dict:
    """Recheck engine outcomes and recompute policy choices and summary.

    Policy explanations are checked against the current policy implementation;
    ordinary match replay checks engine transitions only. This verifies neither
    authorship nor historical validity.
    """

    if not isinstance(report, dict):
        raise ValueError("Policy report must be a JSON object.")
    version = report.get("report_version")
    scenario = "open" if version == 1 else report.get("scenario_name")
    expected_policy = POLICY_VERSION if version == 1 else ROUTING_POLICY_VERSION
    if (
        type(version) is not int or version not in (1, 2)
        or report.get("policy_version") != expected_policy
        or (version == 2 and scenario not in SCENARIO_NAMES[1:])
    ):
        raise ValueError("Unsupported report or policy version.")
    for group, count in (("comparisons", 2), ("self_play", 2)):
        matches = report.get(group)
        if not isinstance(matches, list) or len(matches) != count:
            raise ValueError(f"Report needs exactly {count} {group} matches.")
        for match in matches:
            if not isinstance(match, dict):
                raise ValueError("Invalid match entry.")
            replay_record(match.get("record"))
    computed = compare_policies(scenario)
    if report != computed:
        raise ValueError("Report disagrees with the recomputed policies, metrics, or summary.")
    return computed


def print_report(report: dict, trace: bool = False) -> None:
    print(f"Scenario: {report['conditions']['scenario']}")
    for title, group in (("Side-swapped comparison", "comparisons"), ("Self-play controls", "self_play")):
        print(f"\n{title}")
        for match in report[group]:
            policies, metrics = match["policies"], match["metrics"]
            scores = metrics["scores"]
            print(
                f"Red {policies['red']} vs Blue {policies['blue']}: "
                f"{metrics['status']}, score {scores['red']}-{scores['blue']}, "
                f"{metrics['rounds']} rounds, {metrics['actions']} actions"
            )
            if trace:
                for index, decision in enumerate(match["decisions"], start=1):
                    action = decision["action"]
                    print(f"  {index:02}. {action['unit_id']} -> {action['destination']}: {decision['explanation']}")
    print("\nCross-policy results (2 matches; self-play excluded)")
    for policy, counts in report["summary"].items():
        print(f"{policy}: {counts['wins']} wins, {counts['draws']} draws, {counts['losses']} losses")
    print("\nThese deterministic runs describe this toy scenario only; they are not independent statistical trials.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare the two explainable v0.2 baseline policies.")
    parser.add_argument("--save", type=Path, help="Write a new JSON report with all decisions and match records.")
    parser.add_argument("--replay", type=Path, help="Verify a report by rerunning the engine and policies.")
    parser.add_argument("--trace", action="store_true", help="Print every chosen action and its scoring explanation.")
    parser.add_argument("--scenario", choices=SCENARIO_NAMES, help="Scenario to run (default: open).")
    args = parser.parse_args()
    if args.replay is not None and args.scenario is not None:
        parser.error("Replay reads the scenario from the report; omit --scenario.")
    if args.save is not None and args.save.exists():
        parser.error(f"Output already exists: {args.save}. Choose a new filename.")
    try:
        if args.replay is not None:
            with args.replay.open(encoding="utf-8-sig") as source:
                report = verify_report(json.load(source))
            print("Policy report verified: actions, explanations, engine outcomes, and metrics agree.")
        else:
            report = compare_policies(args.scenario or "open")
        if args.save is not None:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            with args.save.open("x", encoding="utf-8") as output:
                output.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
            print(f"Saved policy report: {args.save}")
        print_report(report, args.trace)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Error: {error}\n")


if __name__ == "__main__":
    main()
