from abc import ABC, abstractmethod
from datetime import date
from random import Random


class Event(ABC):
    """A watchable condition. Subclass this to add a new event type."""

    name: str

    @abstractmethod
    def evaluate(self, day: date) -> bool:
        """Pure check: is the condition good (True) or bad (False) on this day?"""

    @abstractmethod
    def on_trigger(self, day: date) -> str:
        """Message to send when the condition turns good."""

    @abstractmethod
    def on_reverse(self, day: date) -> str:
        """Message to send when the condition turns bad again."""


def _mock_cloud_cover(day: date) -> float:
    """Deterministic stand-in for a weather API: cloud cover ratio (0=clear, 1=overcast)."""
    return (day.toordinal() * 37 % 100) / 100


class StargazingEvent(Event):
    name = "stargazing"

    def __init__(self, cloud_threshold: float = 0.4):
        self.cloud_threshold = cloud_threshold

    def evaluate(self, day: date) -> bool:
        return _mock_cloud_cover(day) <= self.cloud_threshold

    def on_trigger(self, day: date) -> str:
        return f"Clear skies tonight ({day}) — good chance to see stars!"

    def on_reverse(self, day: date) -> str:
        return f"Clouds are back ({day}) — skies won't be clear tonight."


class MotivationAdviserEvent(Event):
    name = "motivation_adviser"

    GOOD_QUOTES = [
        "Today is a great day to make progress on something that matters to you.",
        "Small consistent steps beat big sporadic pushes. Keep going!",
        "You've got the energy for it today — go tackle that task.",
    ]
    CALM_QUOTES = [
        "It's okay to slow down today. Rest is part of the process.",
        "Take a breath. Recharging now means more energy later.",
        "No pressure today — a quiet day is a good day too.",
    ]

    def __init__(self, seed: int = 0):
        self._random = Random(seed)

    def evaluate(self, day: date) -> bool:
        return day.toordinal() % 3 != 0

    def on_trigger(self, day: date) -> str:
        return self._random.choice(self.GOOD_QUOTES)

    def on_reverse(self, day: date) -> str:
        return self._random.choice(self.CALM_QUOTES)
