from abc import ABC, abstractmethod

import requests


class Notifier(ABC):
    @abstractmethod
    def send(self, event_name: str, message: str) -> None:
        ...


class ConsoleNotifier(Notifier):
    def send(self, event_name: str, message: str) -> None:
        print(f"[{event_name}] {message}")


class TelegramNotifier(Notifier):
    API_URL = "https://api.telegram.org/bot{token}/sendMessage"

    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id

    def send(self, event_name: str, message: str) -> None:
        url = self.API_URL.format(token=self.bot_token)
        payload = {"chat_id": self.chat_id, "text": f"[{event_name}] {message}"}
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
