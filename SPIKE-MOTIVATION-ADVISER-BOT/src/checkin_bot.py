import os
from datetime import time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

from checkin_parser import CheckInParseError, parse_checkin_reply
from checkin_store import CheckInStore

DEFAULT_CHECKIN_HOUR = 20
DEFAULT_CHECKIN_MINUTE = 0
DEFAULT_TIMEZONE = "UTC"
DEFAULT_DB_PATH = "checkins.db"

PROMPT_TEXT = (
    "Time for your daily check-in! Reply with 4 numbers:\n"
    "mood physical sleep productivity\n"
    "(mood/physical/productivity: 1-5, sleep: hours)\n"
    "Example: 4 3 7 5"
)
CONFIRM_TEXT = "Got it — logged today's check-in. Thanks!"


async def send_prompt(context: ContextTypes.DEFAULT_TYPE) -> None:
    await context.bot.send_message(chat_id=context.job.chat_id, text=PROMPT_TEXT)


async def handle_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: CheckInStore = context.bot_data["store"]
    try:
        values = parse_checkin_reply(update.message.text or "")
    except CheckInParseError as exc:
        await update.message.reply_text(str(exc))
        return
    store.save(update.effective_message.date.date(), values)
    await update.message.reply_text(CONFIRM_TEXT)


def build_application() -> Application:
    load_dotenv()
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id_raw = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id_raw:
        raise SystemExit("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in .env")
    chat_id = int(chat_id_raw)

    tz = ZoneInfo(os.getenv("CHECKIN_TIMEZONE", DEFAULT_TIMEZONE))
    hour = int(os.getenv("CHECKIN_HOUR", DEFAULT_CHECKIN_HOUR))
    minute = int(os.getenv("CHECKIN_MINUTE", DEFAULT_CHECKIN_MINUTE))
    db_path = os.getenv("CHECKIN_DB_PATH", DEFAULT_DB_PATH)

    application = Application.builder().token(token).build()
    application.bot_data["store"] = CheckInStore(db_path)

    application.job_queue.run_daily(
        send_prompt,
        time=time(hour=hour, minute=minute, tzinfo=tz),
        chat_id=chat_id,
        name="daily_checkin_prompt",
    )
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Chat(chat_id=chat_id), handle_reply)
    )
    return application


def main() -> None:
    build_application().run_polling()


if __name__ == "__main__":
    main()
