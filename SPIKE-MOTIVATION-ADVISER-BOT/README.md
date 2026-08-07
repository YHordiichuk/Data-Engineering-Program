# SPIKE: Motivation & Event Notification Bot

## What this is

A small spike (time-boxed proof-of-concept) exploring two things:

1. A notification bot pattern: watch one or more **events**, and send a
   notification when an event's condition turns good (*trigger*), and
   another when it turns bad again (*reverse*).
2. The reverse direction: a **daily check-in** where the bot asks you a
   question and stores your answer, plus a small **tracker** that reports
   on recurring patterns in that data over time.

It's not production-hardened — the goal is to validate these patterns
before investing in anything bigger, not to build a finished product.

Two example events ship with this spike:

- **Stargazing** — "good" when a (mocked) cloud-cover check says the sky is
  clear enough to see stars; triggers "clear skies tonight," reverses with
  "clouds are back."
- **Motivation adviser** — an unrelated example event; sends a motivational
  quote on a good day, and a calmer/rest-oriented message on a bad day.

Notifications are sent over Telegram if credentials are configured, or
printed to the console otherwise — so the demo runs with zero setup.

## Architecture

- `src/events.py` — `Event` abstract base class (`evaluate`, `on_trigger`,
  `on_reverse`) plus the two example events.
- `src/notifier.py` — `Notifier` abstract base class plus `ConsoleNotifier`
  and `TelegramNotifier` (built on `python-telegram-bot`'s `Bot` client).
- `src/bot.py` — `NotificationBot`: remembers each event's last known
  state and calls `on_trigger`/`on_reverse` **only when the state actually
  flips**. This is the one place transition tracking lives, so new events
  never have to reimplement it.
- `src/main.py` — wires everything together and simulates a run over
  several days.

## Adding a new event

1. Subclass `Event` in `src/events.py` (or a new file), with a unique `name`.
2. Implement `evaluate(day) -> bool` (pure — no I/O), `on_trigger(day) -> str`,
   and `on_reverse(day) -> str`.
3. Add an instance of it to the `EVENTS` list in `src/main.py`.

Nothing else needs to change — `NotificationBot` handles the rest.

## Daily check-in

Once a day, the bot sends a Telegram prompt and expects a single reply with
4 numbers, space or comma separated:

```
mood physical sleep productivity
```

- `mood` — 1-5 (subjective scale)
- `physical` — 1-5 (physical/self-balance, subjective scale)
- `sleep` — hours, 0-24 (decimals allowed)
- `productivity` — 1-5 (subjective scale)

Example: `4 3 7 5`. An invalid reply (wrong count, non-numeric, or a value
out of range) gets a message back asking you to resend in the right format.

Each day's entry is stored in a local SQLite database (`checkins.db` by
default); resending on the same day overwrites that day's entry.

- `src/checkin_parser.py` — pure parsing/validation of the one-line reply.
- `src/checkin_store.py` — SQLite repository (`checkins` table, one row
  per day).
- `src/checkin_bot.py` — long-running Telegram process: schedules the
  daily prompt via `python-telegram-bot`'s `JobQueue`, and a
  `MessageHandler` receives and stores the reply.
- `src/checkin_tracker.py` / `src/checkin_report.py` — reads the stored
  history and reports overall/rolling averages, per-weekday averages
  (e.g. "sleep is consistently low on Mondays"), and low-value streaks.

### Running the check-in bot

```bash
python src/checkin_bot.py
```

This is a separate, long-running process from `main.py`'s one-shot demo
(it polls Telegram indefinitely), so it's run on its own. Configure the
prompt time via `CHECKIN_HOUR` / `CHECKIN_MINUTE` / `CHECKIN_TIMEZONE` in
`.env` (defaults to 20:00 UTC).

### Running the tracker report

```bash
python src/checkin_report.py
```

Prints averages, rolling averages, per-weekday averages, and any active
low-value streak alerts for the stored check-ins.

## Setup

```bash
cd SPIKE-MOTIVATION-ADVISER-BOT
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### Telegram (optional)

1. Create a bot via [@BotFather](https://t.me/BotFather) and grab its token.
2. Send your bot any message, then visit
   `https://api.telegram.org/bot<TOKEN>/getUpdates` to find your chat id.
3. `cp .env.example .env` and fill in `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID`.

Without a `.env`, the bot falls back to printing notifications to the console.

## Running the demo

```bash
python src/main.py
```

## Running tests

```bash
pytest src/ -v
```

## Extension points

- **Real weather data**: replace the mock cloud-cover function in
  `StargazingEvent.evaluate` with a call to a real API (e.g. Open-Meteo,
  no key required) — the rest of the code doesn't need to change.
- **Other notification channels**: implement `Notifier` (e.g. Slack webhook,
  email) the same way `TelegramNotifier` does.
- **Live tracker view**: `checkin_report.py` is a one-shot script you run
  on demand; a natural next step is a continuously-updating view (e.g. a
  small web dashboard) built on top of the same `checkin_tracker.py`
  report logic — out of scope for this spike.
