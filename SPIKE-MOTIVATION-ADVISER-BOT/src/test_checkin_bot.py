import asyncio
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from checkin_bot import build_application, handle_reply
from checkin_parser import CheckInValues


def _fake_update(text: str):
    update = MagicMock()
    update.message.text = text
    update.message.reply_text = AsyncMock()
    update.effective_message.date = datetime(2026, 1, 1, 20, 0)
    return update


def _fake_context(store):
    context = MagicMock()
    context.bot_data = {"store": store}
    return context


def test_handle_reply_saves_valid_checkin():
    store = MagicMock()
    update = _fake_update("4 3 7 5")
    context = _fake_context(store)

    asyncio.run(handle_reply(update, context))

    store.save.assert_called_once_with(date(2026, 1, 1), CheckInValues(4, 3, 7, 5))
    update.message.reply_text.assert_awaited_once()
    assert "logged" in update.message.reply_text.await_args.args[0].lower()


def test_handle_reply_rejects_invalid_checkin():
    store = MagicMock()
    update = _fake_update("not numbers")
    context = _fake_context(store)

    asyncio.run(handle_reply(update, context))

    store.save.assert_not_called()
    update.message.reply_text.assert_awaited_once()
    assert "reply with" in update.message.reply_text.await_args.args[0].lower()


def test_build_application_requires_telegram_env_vars(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setattr("checkin_bot.load_dotenv", lambda: None)

    with pytest.raises(SystemExit):
        build_application()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
