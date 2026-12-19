
"""Варианты значений статуса задачи и важности задачи. 
Хочу потом расширить до полезного объема"""

from enum import StrEnum


class Status(StrEnum):

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class Priority(StrEnum):

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"