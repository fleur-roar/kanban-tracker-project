"""Ошибки, на которые выходит осмысленный ответ"""


class ValidationError(ValueError):
    """Некорректные данные: например, пустое название."""


class InvalidTransitionError(ValueError):
    """Запрещённый переход между статусами."""


class NotFoundError(Exception):
    """Запрашиваемый пользователь/ проект/ задача не найдены."""


class PermissionDeniedError(Exception):
    """У пользователя нет права выполнить действие."""