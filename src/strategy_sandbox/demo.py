"""A hand-written teaching example, not an AI policy or a balance experiment."""

from .models import Action


DEMO_ACTIONS = (
    Action("red", "red-1", (2, 1)),
    Action("blue", "blue-1", (2, 5)),
    Action("blue", "blue-1", (2, 4)),
    Action("red", "red-1", (2, 2)),
    Action("red", "red-2", (4, 1)),
    Action("blue", "blue-1", (3, 4)),
    Action("blue", "blue-1", (2, 4)),
    Action("red", "red-2", (4, 2)),
    Action("red", "red-1", (3, 2)),
    Action("blue", "blue-1", (3, 4)),
    Action("blue", "blue-1", (2, 4)),
    Action("red", "red-1", (2, 2)),
)
