"""Check draft map geometry; this is not a match simulation or AI experiment."""

import json
from collections import deque
from pathlib import Path


PROPOSAL = Path(__file__).resolve().parents[1] / "scenarios" / "two_routes.proposal.json"


def shortest_path(start, goals, width, height, blocked):
    """Return a shortest orthogonal route, or None when the goals are unreachable.

    Every step has the same cost. The queue explores one distance layer at a
    time, and parent links allow reconstruction of the first shortest route.
    Other units are ignored unless their cells are explicitly in blocked.
    """

    if start in blocked:
        return None
    parents = {start: None}
    frontier = deque([start])
    while frontier:
        current = frontier.popleft()
        if current in goals:
            route = []
            while current is not None:
                route.append(current)
                current = parents[current]
            return list(reversed(route))
        row, column = current
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbor = (row + dr, column + dc)
            nr, nc = neighbor
            if (
                0 <= nr < height and 0 <= nc < width
                and neighbor not in blocked and neighbor not in parents
            ):
                parents[neighbor] = current
                frontier.append(neighbor)
    return None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    proposal = json.loads(PROPOSAL.read_text(encoding="utf-8"))
    width, height = proposal["width"], proposal["height"]
    blocked = {tuple(cell) for cell in proposal["blocked_cells"]}
    zone = {tuple(cell) for cell in proposal["control_zone"]}
    units = proposal["starting_units"]
    gates = {team: tuple(cell) for team, cell in proposal["short_route_gates"].items()}
    positions = {tuple(unit["position"]) for unit in units}
    require(len(positions) == len(units), "Starting positions overlap.")
    require(not blocked & (positions | zone | set(gates.values())), "A wall overlaps a unit, gate, or target.")
    require(all(0 <= row < height and 0 <= column < width for row, column in blocked | zone | positions | set(gates.values())), "A map element is out of bounds.")
    mirror = lambda cell: (cell[0], width - 1 - cell[1])
    require({mirror(cell) for cell in blocked} == blocked, "Walls are not horizontally symmetric.")
    require({mirror(cell) for cell in zone} == zone, "The zone is not horizontally symmetric.")
    red_starts = {tuple(unit["position"]) for unit in units if unit["team"] == "red"}
    blue_starts = {tuple(unit["position"]) for unit in units if unit["team"] == "blue"}
    require({mirror(cell) for cell in red_starts} == blue_starts, "Starting sides are not mirrored.")
    require(mirror(gates["red"]) == gates["blue"], "Gates are not mirrored.")

    reachable = {tuple(units[0]["position"])}
    frontier = deque(reachable)
    while frontier:
        row, column = frontier.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            cell = row + dr, column + dc
            if 0 <= cell[0] < height and 0 <= cell[1] < width and cell not in blocked | reachable:
                reachable.add(cell)
                frontier.append(cell)
    require(len(reachable) == width * height - len(blocked), "The free map contains disconnected cells.")

    print("PROPOSAL GEOMETRY ONLY: no units are moving and no winner is calculated.")
    print(f"All {len(reachable)} free cells are connected; walls, zone, starts, and gates are mirrored.")
    print("unit     open reference | gates open | own gate occupied")
    for unit in units:
        start = tuple(unit["position"])
        gate = gates[unit["team"]]
        routes = [shortest_path(start, zone, width, height, walls) for walls in (set(), blocked, blocked | {gate})]
        require(all(route is not None for route in routes), f"No route for {unit['unit_id']}.")
        distances = [len(route) - 1 for route in routes]
        require(distances == [3, 4, 7], f"Unexpected route lengths for {unit['unit_id']}: {distances}.")
        require(gate in routes[1] and gate not in routes[2], "The direct route and detour do not differ as intended.")
        print(f"{unit['unit_id']:<8} {distances[0]:>5}          | {distances[1]:>5}      | {distances[2]:>5}")
        print(f"  Direct: {routes[1]}")
        print(f"  Detour: {routes[2]}")

    # Two boundary checks for the diagnostic itself.
    require(shortest_path((0, 0), {(0, 0)}, 2, 2, set()) == [(0, 0)], "Start-at-goal check failed.")
    require(shortest_path((0, 0), {(1, 1)}, 2, 2, {(0, 1), (1, 0)}) is None, "Unreachable-goal check failed.")
    print("Geometry checks passed. Occupancy timing, strategic balance, and actual matches are not evaluated here.")


if __name__ == "__main__":
    main()
