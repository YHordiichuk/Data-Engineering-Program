from datetime import date, timedelta
from unittest.mock import patch

import pytest

from bot import NotificationBot
from events import Event, MotivationAdviserEvent, StargazingEvent
from notifier import Notifier, TelegramNotifier


class FakeEvent(Event):
    """Test double whose evaluate() result is scripted day by day."""

    name = "fake"

    def __init__(self, script: list[bool]):
        self._script = script
        self._calls = 0

    def evaluate(self, day: date) -> bool:
        result = self._script[self._calls]
        self._calls += 1
        return result

    def on_trigger(self, day: date) -> str:
        return "trigger"

    def on_reverse(self, day: date) -> str:
        return "reverse"


class RecordingNotifier(Notifier):
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, event_name: str, message: str) -> None:
        self.sent.append((event_name, message))


def test_bot_notifies_only_on_transitions():
    # GOOD, GOOD, BAD, BAD, GOOD -> expect: trigger, reverse, trigger (3 sends, not 5)
    event = FakeEvent([True, True, False, False, True])
    notifier = RecordingNotifier()
    bot = NotificationBot(events=[event], notifier=notifier)

    start = date(2026, 1, 1)
    for offset in range(5):
        bot.process_day(start + timedelta(days=offset))

    messages = [message for _, message in notifier.sent]
    assert messages == ["trigger", "reverse", "trigger"]


def test_stargazing_event_trigger_and_reverse_messages():
    event = StargazingEvent()
    good_day = date(2026, 1, 1)
    assert "Clear skies" in event.on_trigger(good_day)
    assert "Clouds are back" in event.on_reverse(good_day)


def test_motivation_event_uses_expected_quote_pools():
    event = MotivationAdviserEvent(seed=1)
    day = date(2026, 1, 1)
    assert event.on_trigger(day) in MotivationAdviserEvent.GOOD_QUOTES
    assert event.on_reverse(day) in MotivationAdviserEvent.CALM_QUOTES


def test_telegram_notifier_sends_expected_payload():
    notifier = TelegramNotifier(bot_token="TESTTOKEN", chat_id="12345")

    with patch("notifier.requests.post") as mock_post:
        mock_post.return_value.raise_for_status.return_value = None
        notifier.send("stargazing", "Clear skies tonight!")

    mock_post.assert_called_once()
    url, kwargs = mock_post.call_args[0][0], mock_post.call_args[1]
    assert url == "https://api.telegram.org/botTESTTOKEN/sendMessage"
    assert kwargs["json"] == {"chat_id": "12345", "text": "[stargazing] Clear skies tonight!"}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
