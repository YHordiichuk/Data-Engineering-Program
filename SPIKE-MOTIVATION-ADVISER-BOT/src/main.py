import os
from datetime import date, timedelta

from dotenv import load_dotenv

from bot import NotificationBot
from events import MotivationAdviserEvent, StargazingEvent
from notifier import ConsoleNotifier, TelegramNotifier

EVENTS = [StargazingEvent(), MotivationAdviserEvent()]


def build_notifier():
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if token and chat_id:
        return TelegramNotifier(bot_token=token, chat_id=chat_id)
    print("No Telegram credentials found in .env — falling back to console output.\n")
    return ConsoleNotifier()


def main():
    bot = NotificationBot(events=EVENTS, notifier=build_notifier())
    start = date.today()
    for offset in range(10):
        bot.process_day(start + timedelta(days=offset))


if __name__ == "__main__":
    main()
