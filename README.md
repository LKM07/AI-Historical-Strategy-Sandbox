# AI-Historical-Strategy-Sandbox

An educational prototype for comparing strategy decision systems in small, controlled simulations.

## Project status

**v0.1 is a working simulation foundation; the first v0.2 policy experiment is now available.** You can play both teams manually, run a supplied action sequence, save a JSON record, and replay it through the rules engine. Two simple rule-based policies can also play automatically, with recorded candidate scores and explanations. Historical doctrine profiles, graphics, learning algorithms, and historical-battle reconstruction are future work.

This milestone demonstrates a reproducible rules engine. It does not establish strategic depth, historical validity, or market demand.

## v0.1 scenario proposal

- A 7×7 grid with two teams and two units per team.
- Both teams compete for a central 3×3 control zone.
- Each team moves one unit by one orthogonal square per round.
- The team with more units in the zone after both moves scores one point.
- The first team to three points wins. If neither reaches three by the end of round eight, the higher score wins; a tie is a draw.

These rules are a prototype design and may change during implementation. The scenario is fictional and is not evidence about historical battles or doctrines.

## Documentation

- [Technical design](DESIGN.md): rules, state model, and implementation boundaries.
- [Learning guide](docs/LEARNING_GUIDE.md): how the files fit together and what to study next.
- [Policy experiment](docs/POLICIES.md): baseline definitions, experimental conditions, results, and limitations.
- [Project decisions](docs/DECISIONS.md): agreed direction and working arrangements.
- [First terrain proposal](docs/TERRAIN_PROPOSAL.md): a selected route-choice direction, map diagram, and verified geometry. This draft is not yet playable.

## Run the terminal prototype

Requirements: Python 3.10 or newer. The project uses only the Python standard library.

From the repository root, run:

```bash
python -m src.strategy_sandbox.cli
```

Both Red and Blue are controlled manually. On each turn, enter a unit ID and a destination as `row column`, such as `2 1`. Rows and columns start at zero. Type `q` at the unit prompt to quit. Invalid moves are rejected without advancing the match.

If `python` opens the Microsoft Store or cannot be found on Windows, use the interpreter already selected in VS Code. In PowerShell, the explicit-path form is `& '<path-to-python.exe>' -m src.strategy_sandbox.cli`; replace the placeholder with the actual executable path. Selecting an interpreter does not necessarily change an already-open terminal's PATH.

## Demonstrate, save, and replay

Run these commands from the repository root:

```bash
python -m src.strategy_sandbox.cli --demo --save runs/demo.json
python -m src.strategy_sandbox.cli --replay runs/demo.json
```

The supplied sequence has 12 moves and ends in round 6 with Red winning 3-0. It is a deliberately constructed teaching example: Blue moves only one unit into the zone. This result is not an AI comparison or evidence that either side has an inherent advantage.

To record a manually played match:

```bash
python -m src.strategy_sandbox.cli --save runs/manual-01.json
```

Records are written on a normal finish, `q`, end of input, or Ctrl+C at an input prompt. An early exit saves a partial match with `complete: false`; it does not declare a winner. An abrupt process or computer shutdown can lose the unsaved match. Existing files are never overwritten: choose another filename for the next recording. Generated `runs/` files and local VS Code settings are ignored by Git.

Each record includes the rules version, full scenario configuration, initial state, structured action attempts, rejection reasons, state after every attempt, and final state. Input that cannot be parsed into an action, such as `hello` for coordinates, is reported by the terminal and is not included in the match record.

Replay recomputes every action and compares the resulting states with the record. It rejects inconsistent results and unsupported scenarios or versions. v0.1 supports only the fixed default scenario; replay does not resume a saved game. A successful replay checks consistency, not who created the file or whether its assumptions describe history.

## Run the first AI policy comparison

```bash
python -m src.strategy_sandbox.experiments
python -m src.strategy_sandbox.experiments --trace --save runs/policies-01.json
python -m src.strategy_sandbox.experiments --replay runs/policies-01.json
```

`nearest_unit` focuses on the moved unit's proximity to the objective. `team_control` favors bringing the whole team into the control zone. Both are deterministic, one-step heuristics with full board information and the same legal actions. They are neither trained models nor historical doctrine profiles.

The experiment swaps Red/Blue assignments and includes two self-play controls. `--trace` shows the chosen moves and scoring explanations; JSON reports additionally include every candidate and score. Experiment replay verifies policy decisions as well as engine outcomes. These reports use the `experiments` command, while ordinary match records use `cli --replay`.

In this fixed scenario, `team_control` wins both cross-policy matches, and both self-play matches are draws. This small result is tied to a zone-counting objective and a weak baseline; it does not establish general strategic ability. See the policy document for exact assumptions. Future scenario work will start with fictional terrain, as chosen by the project owner.

## Run the checks

Inspect the draft terrain layout separately from the game:

```bash
python tools/check_terrain_proposal.py
```

This checks connectivity and route lengths only. The current playable scenarios and AI comparison still use the original open grid.

```bash
python -m unittest discover -s tests -v
```

The checks use Python's standard library and need no additional packages.
