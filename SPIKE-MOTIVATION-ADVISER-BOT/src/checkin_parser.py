import re
from dataclasses import dataclass

MOOD_RANGE = (1, 5)
PHYSICAL_RANGE = (1, 5)
SLEEP_RANGE = (0, 24)
PRODUCTIVITY_RANGE = (1, 5)

FORMAT_HINT = (
    "Please reply with 4 numbers: mood physical sleep productivity "
    "(e.g. `4 3 7 5`). mood/physical/productivity: 1-5, sleep: hours (0-24)."
)


class CheckInParseError(ValueError):
    """Raised when a check-in reply can't be parsed or fails validation.

    str(exc) is a user-facing message, safe to send back over Telegram.
    """


@dataclass(frozen=True)
class CheckInValues:
    mood: float
    physical: float
    sleep_hours: float
    productivity: float


def parse_checkin_reply(text: str) -> CheckInValues:
    """Parse a one-line reply like '4 3 7 5' or '4,3,7,5'."""
    tokens = [t for t in re.split(r"[,\s]+", text.strip()) if t]
    if len(tokens) != 4:
        raise CheckInParseError(f"Expected 4 numbers, got {len(tokens)}. {FORMAT_HINT}")

    try:
        mood, physical, sleep_hours, productivity = (float(t) for t in tokens)
    except ValueError:
        raise CheckInParseError(f"Couldn't read those as numbers. {FORMAT_HINT}")

    _validate("mood", mood, MOOD_RANGE)
    _validate("physical", physical, PHYSICAL_RANGE)
    _validate("sleep", sleep_hours, SLEEP_RANGE)
    _validate("productivity", productivity, PRODUCTIVITY_RANGE)

    return CheckInValues(mood, physical, sleep_hours, productivity)


def _validate(label: str, value: float, bounds: tuple[float, float]) -> None:
    lo, hi = bounds
    if not (lo <= value <= hi):
        raise CheckInParseError(f"{label} must be between {lo} and {hi}. {FORMAT_HINT}")
