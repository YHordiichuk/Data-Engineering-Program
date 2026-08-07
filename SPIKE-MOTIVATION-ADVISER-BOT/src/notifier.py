import asyncio
from abc import ABC, abstractmethod

from telegram import Bot


class Notifier(ABC):
    @abstractmethod
    def send(self, event_name: str, message: str) -> None:
        ...


class ConsoleNotifier(Notifier):
    def send(self, event_name: str, message: str) -> None:
        print(f"[{event_name}] {message}")


class TelegramNotifier(Notifier):
    """Sends notifications via python-telegram-bot's Bot API client."""

    def __init__(self, bot_token: str, chat_id: str):
        self.bot = Bot(token=bot_token)
        self.chat_id = chat_id

    def send(self, event_name: str, message: str) -> None:
        asyncio.run(self.bot.send_message(chat_id=self.chat_id, text=f"[{event_name}] {message}"))
