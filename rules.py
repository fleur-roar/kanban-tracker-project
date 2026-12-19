"""Правила переходов статусов задач, но мне уже не нравится логика"""
"""лучше запретить менеджерам переносить просто"""

from enums import Status
from errors import InvalidTransitionError, ValidationError

_ALLOWED_TRANSITIONS = {
    Status.TODO: frozenset({Status.IN_PROGRESS}),
    Status.IN_PROGRESS: frozenset({Status.TODO, Status.DONE}),
    Status.DONE: frozenset({Status.TODO, Status.IN_PROGRESS}),
}


def validate_transition(current: Status, target: Status) -> None:
    if not isinstance(current, Status) or not isinstance(target, Status):
        raise ValidationError("Both statuses should be Status values")
    if target not in _ALLOWED_TRANSITIONS[current]:
        raise InvalidTransitionError(
            f"Transition from {current.value} to {target.value} is forbidden"
        )
