# Project decisions

## 2026-12-11: Explore fictional terrain before historical battles

The project owner selected fictional terrain for the next learning experiments, with historical battles to be chosen later. No historical era, thinker profile, or real battlefield geography is selected yet.

Immediate work uses two transparent behavioral baselines on the existing grid. Subsequent terrain design should define explicit movement rules, objectives, and tradeoffs before implementation. Historical sources, reconstruction assumptions, and asymmetric historical conditions will require a separate discussion.

## 2026-12-11: Investigate route choice first

The project owner selected a short route that can be blocked by occupancy versus a longer route with more bypass space. Splitting forces between multiple scoring objectives is deferred. The first candidate layout and its geometry checks are documented in [Two Routes](TERRAIN_PROPOSAL.md). Terrain gameplay and route-aware policies are pending implementation; geometry evidence must not be described as a completed match experiment.

## Continuing working agreements

- Repository name: `AI-Historical-Strategy-Sandbox`.
- Repository code and documentation are in English; collaboration can be bilingual.
- Development proceeds in manageable learning milestones with explanations and critical assessment.
- The assistant may prepare and create local Git commits. The project owner performs `git push`.
- The current prototype uses the Python standard library. No external model provider is selected.
- External interviews are deferred while building the learning prototype. Market demand and entertainment versus research positioning are not validated.
