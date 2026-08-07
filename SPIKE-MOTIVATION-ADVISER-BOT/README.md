# SPIKE: Motivation & Event Notification Bot

## What this is

A small spike (time-boxed proof-of-concept) exploring a simple pattern for a
notification bot: watch one or more **events**, and send a notification when
an event's condition turns good (*trigger*), and another when it turns bad
again (*reverse*). It's not production-hardened — no database, no scheduler
service, just a runnable Python script — the goal is to validate that the
event abstraction is easy to extend before investing in anything bigger.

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
pytest src/test_bot.py -v
```

## Extension points

- **Real weather data**: replace the mock cloud-cover function in
  `StargazingEvent.evaluate` with a call to a real API (e.g. Open-Meteo,
  no key required) — the rest of the code doesn't need to change.
- **Other notification channels**: implement `Notifier` (e.g. Slack webhook,
  email) the same way `TelegramNotifier` does.
