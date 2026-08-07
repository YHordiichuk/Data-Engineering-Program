from datetime import date

from events import Event
from notifier import Notifier


class NotificationBot:
    """Tracks each event's last known state and notifies only on transitions."""

    def __init__(self, events: list[Event], notifier: Notifier):
        self.events = events
        self.notifier = notifier
        self._last_state: dict[str, bool] = {}

    def process_day(self, day: date) -> None:
        for event in self.events:
            is_good = event.evaluate(day)
            previous = self._last_state.get(event.name)
            if is_good != previous:
                message = event.on_trigger(day) if is_good else event.on_reverse(day)
                self.notifier.send(event.name, message)
            self._last_state[event.name] = is_good
