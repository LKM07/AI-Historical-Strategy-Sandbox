# AI-Historical-Strategy-Sandbox

An educational prototype for comparing strategy decision systems in small, controlled simulations.

## Project status

This repository is at the beginning of **v0.1**. The code defines the data model, creates an initial state, validates unit moves, and applies round scoring and end conditions. It does not yet include an action-sequence runner, replay log, AI commanders, or historical-battle reconstruction.

## v0.1 scenario proposal

- A 7×7 grid with two teams and two units per team.
- Both teams compete for a central 3×3 control zone.
- Each team moves one unit by one orthogonal square per round.
- The team with more units in the zone after both moves scores one point.
- The first team to three points wins. If neither reaches three by the end of round eight, the higher score wins; a tie is a draw.

These rules are a prototype design and may change during implementation. The scenario is fictional and is not evidence about historical battles or doctrines.

## Documentation

- [Technical design](DESIGN.md): rules, state model, and implementation boundaries.

## Run the terminal prototype

Requirements: Python 3.10 or newer. The project uses only the Python standard library.

From the repository root, run:

```bash
python -m src.strategy_sandbox.cli
```

Both Red and Blue are controlled manually. On each turn, enter a unit ID and a destination as `row column`, such as `2 1`. Rows and columns start at zero. Type `q` at the unit prompt to quit. Invalid moves are rejected without advancing the match.
