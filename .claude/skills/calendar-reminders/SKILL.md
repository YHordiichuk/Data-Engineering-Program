---
name: calendar-reminders
description: Parse natural-language requests to create calendar events, reminders, or birthdays, confirm the parsed details with the user, and only after explicit approval call the calendar MCP tool (e.g. iPhone/Apple Calendar, or whatever calendar connector is available) to actually create the entry. Use this skill whenever the user asks to schedule, add, book, or set up something on their calendar or reminders — including casual phrasing like "remind me to...", "put X on my calendar", "don't let me forget...", "add my mom's birthday", "book time for...", or "set an alarm/reminder for...". Also use it if the user asks to update or cancel something previously added this way. Never create, change, or delete a calendar item without first showing the parsed details and getting an explicit yes from the user.
---

# Calendar Reminders

Turn a free-text request into a real calendar entry, but never skip the
human checkpoint: parsing natural language is easy to get subtly wrong
(wrong day, wrong year, AM/PM flipped), and a calendar write is a real
side effect the user has to live with. The fix is cheap — show the parsed
result and wait for a yes — so always do it, even for requests that sound
completely unambiguous.

## Overview

1. **Parse** the request into structured fields.
2. **Clarify** anything missing or ambiguous instead of guessing silently.
3. **Present** the parsed result and wait for explicit approval.
4. **Locate** the calendar MCP tool available in this environment.
5. **Create** the entry only after approval, then confirm what was made.

Do not reorder or skip steps 3 and 4 — creating first and asking forgiveness
later is exactly the failure mode this skill exists to prevent.

## Step 1: Parse the request

Figure out which of the three intents applies, since each maps to
different fields and often a different underlying calendar object:

| Intent | Typical shape | Notes |
|---|---|---|
| **Event** | has a start (and usually end) time, maybe location/attendees | goes on the Calendar app / calendar MCP tool |
| **Reminder** | a task with a due date, optionally a time, no duration | goes on the Reminders app if the environment exposes one separately; otherwise falls back to a timed calendar entry |
| **Birthday** | a person's date, no time, repeats every year | usually all-day and yearly-recurring |

Extract these fields (skip ones that don't apply to the intent):

- **title** — short, human-readable (e.g. "Dentist appointment", "Call Mom", "Priya's birthday")
- **date** — resolve relative dates ("tomorrow", "next Friday", "in two weeks") against the current date, which you can get from context or by asking. State the resolved absolute date back to the user so a misfired relative-date guess is easy to catch.
- **time** — omit/mark all-day for birthdays and date-only reminders
- **recurrence** — birthdays are yearly by default; only add recurrence to events/reminders if the user says something recurring ("every Monday", "weekly")
- **location** (events only, if mentioned)
- **notes/description** (anything extra the user included)
- **alert / lead time** (e.g. "remind me 30 minutes before", "the day before") — if the user didn't say, use the calendar tool's default rather than inventing a specific number

If the request contains multiple items ("add my dentist appointment Tuesday at 2 and remind me to call the plumber tomorrow"), parse each one separately and carry all of them through the remaining steps together.

## Step 2: Handle ambiguity by asking, not guessing

If a required field is genuinely unclear — no date at all, "sometime next
week", a time with no AM/PM and no way to infer it — ask a short
clarifying question rather than picking a plausible default. It's fine to
resolve soft ambiguity yourself (e.g. "lunch" → 12:00) as long as you show
that resolved value in the next step so the user can correct it in one
reply instead of a back-and-forth.

## Step 3: Present the parsed result and wait for approval

Show a compact summary, one item per request, and ask for confirmation
before doing anything else. For example:

```
Here's what I'll add — let me know if anything's off:

📅 Event: Dentist appointment
🗓️ Tue, Aug 4, 2026
⏰ 2:00 PM – 3:00 PM
📍 Downtown Dental
🔔 Alert: 30 min before

Reply "yes" to add it, or tell me what to change.
```

For a birthday, omit the time line and note the yearly recurrence:

```
🎂 Birthday: Priya's birthday
🗓️ Mar 12, every year
⏰ All day
```

Wait for an explicit affirmative ("yes", "confirm", "add it", "looks
good") before moving on. If the user replies with a correction instead,
update the parsed fields and show the summary again — don't create a
partially-corrected version without re-confirming. If the user declines,
drop it and don't call any tool.

## Step 4: Find the calendar MCP tool

The exact tool name depends on what's connected in this environment (an
Apple Calendar/EventKit MCP server, Google Calendar, etc.), so don't
hardcode one:

1. Look at tools already available in this session for anything
   calendar-related (names containing `calendar`, `ical`, `eventkit`, or
   `reminders`).
2. If nothing is loaded yet, search for one (e.g. via `ToolSearch` for
   deferred tools, or by checking connectors) before assuming none exists.
3. If the user said "iPhone calendar" specifically, prefer a tool that
   plausibly writes to Apple Calendar/Reminders (EventKit-style). If only
   a different calendar connector is available (e.g. Google Calendar),
   tell the user which calendar you're actually able to write to before
   creating anything, since it won't be their iPhone calendar directly —
   let them confirm that's still what they want.
4. If no calendar-capable tool is available at all, say so plainly and
   stop. Do not report success without having made the call.

## Step 5: Create and confirm

Call the tool with the approved (and only the approved) fields. After it
returns:

- On success, tell the user what was created, with the key details
  (title, date/time, recurrence) so they can spot-check it against what
  they asked for.
- On failure, show the actual error and don't imply it worked. Offer to
  retry or adjust based on the error rather than silently dropping the
  request.

## Platform notes

- Apple's Calendar and Reminders are separate apps with separate data
  models — a "remind me to X" request is usually a Reminder (task +
  optional due time, no duration), while "put X on my calendar at 3pm" is
  a Calendar event. Route to whichever the connected tool actually
  supports; if only one exists, say so and use it rather than silently
  switching the user's intent.
- Birthdays often live in a dedicated read-only "Birthdays" calendar
  that's synced from Contacts rather than created directly. If the
  connected tool has no dedicated birthday/contact API, fall back to
  creating a yearly-recurring, all-day event (e.g. "🎂 Priya's Birthday")
  and say that's what you did.
