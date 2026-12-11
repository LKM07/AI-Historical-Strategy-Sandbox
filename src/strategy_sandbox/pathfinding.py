"""Shortest paths on equal-cost orthogonal grids, using current occupancy."""

from collections import deque
from collections.abc import Collection

from .models import Position, ScenarioConfig


def shortest_path(
    start: Position, goals: Collection[Position], config: ScenarioConfig,
    occupied: Collection[Position] = (),
) -> tuple[Position, ...] | None:
    """Include start and goal in the returned path, or return None if unreachable.

    The moving unit's own start cell is allowed. Other occupied cells and walls
    cannot be entered. This is a snapshot calculation, not a prediction of how
    other units will move. All moves cost one.
    """

    if start in config.blocked_cells or not (0 <= start[0] < config.height and 0 <= start[1] < config.width):
        return None
    blocked = config.blocked_cells | (set(occupied) - {start})
    targets = set(goals) - blocked
    if not targets:
        return None
    parents: dict[Position, Position | None] = {start: None}
    frontier = deque([start])
    while frontier:
        current = frontier.popleft()
        if current in targets:
            route = []
            while current is not None:
                route.append(current)
                current = parents[current]
            return tuple(reversed(route))
        row, column = current
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = row + dr, column + dc
            nr, nc = neighbor
            if (
                0 <= nr < config.height and 0 <= nc < config.width
                and neighbor not in blocked and neighbor not in parents
            ):
                parents[neighbor] = current
                frontier.append(neighbor)
    return None
