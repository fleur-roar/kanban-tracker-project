"""Ошибки, на которые выходит осмысленный ответ"""


class ValidationError(ValueError):
    """Данные введены некорректно: e.g. пустое название."""


class InvalidTransitionError(ValueError):
    """"Вы не можете сделать такой переход между статусами"."""
