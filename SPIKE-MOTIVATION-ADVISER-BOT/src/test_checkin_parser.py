import pytest

from checkin_parser import CheckInParseError, CheckInValues, parse_checkin_reply


def test_parses_space_separated():
    assert parse_checkin_reply("4 3 7 5") == CheckInValues(4, 3, 7, 5)


def test_parses_comma_separated():
    assert parse_checkin_reply("4,3,7,5") == CheckInValues(4, 3, 7, 5)


def test_parses_mixed_whitespace_and_commas():
    assert parse_checkin_reply("4, 3,  7.5 , 5") == CheckInValues(4, 3, 7.5, 5)


def test_accepts_boundary_values():
    assert parse_checkin_reply("1 1 0 5") == CheckInValues(1, 1, 0, 5)
    assert parse_checkin_reply("5 5 24 1") == CheckInValues(5, 5, 24, 1)


@pytest.mark.parametrize("text", ["4 3 7", "4 3 7 5 2"])
def test_wrong_token_count_raises(text):
    with pytest.raises(CheckInParseError):
        parse_checkin_reply(text)


def test_non_numeric_token_raises():
    with pytest.raises(CheckInParseError):
        parse_checkin_reply("great 3 7 5")


@pytest.mark.parametrize(
    "text",
    [
        "0 3 7 5",  # mood out of range
        "4 6 7 5",  # physical out of range
        "4 3 25 5",  # sleep out of range
        "4 3 7 6",  # productivity out of range
    ],
)
def test_out_of_range_value_raises(text):
    with pytest.raises(CheckInParseError):
        parse_checkin_reply(text)


def test_error_message_contains_format_hint():
    with pytest.raises(CheckInParseError, match="reply with"):
        parse_checkin_reply("not numbers")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
