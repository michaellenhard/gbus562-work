"""Recreation facility booking assistant (capstone).

Takes one booking request as text and drafts a reply for staff to review. Claude reads the
request and calls three tools that run here in code, so availability, rules, and fees are
worked out the same way every time:

    check_availability   overlap with existing bookings; if taken, one real alternative
    check_rules          open hours (Field B until sunset), lead time, capacity
    quote_fee            whole-hour fee, non-resident rate, league discount, deposit

It prints JSON with these fields:

    facility       the facility name from facilities.csv, or "unknown"
    available      "yes", "no", or "unclear"
    reply          a short, friendly draft reply to the resident
    needs_person   true or false
    held_because   only when the output guardrail trips: the confirmation phrase(s) found

The output guardrail (check_confirmation) runs in code on every reply: if the reply
contains a phrase that tells the resident the booking is confirmed, needs_person is set to
true, whatever the model said. The reply text is not changed.

Every request handled appends one JSON line to capstone/runs/log.jsonl with timestamp,
model, input, output, input_tokens, output_tokens, and seconds (totals across every Claude
call for the request). Failed requests are logged too, with the error as the output.

All data is made up for a class project. Nothing is ever sent to a resident and no booking
is ever confirmed or written: staff review every draft.

The API key is read from API-Key.txt in the folder above the repository and is never
written anywhere.

ask(request, model) returns the result dict; ask_with_usage(request, model) also returns
(input_tokens, output_tokens). Both take an optional today ("YYYY-MM-DD") for repeatable tests.

Usage:
    python capstone/assistant.py --request "Can I book Field B on March 6, 2027 from 1 to 3 PM?"
    python capstone/assistant.py --request "..." --today 2026-12-08
"""

import argparse
import csv
import json
import math
import sys
import time
from datetime import date, datetime
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
API_KEY_FILE = REPO.parent / "API-Key.txt"
DATA = HERE / "data"
PROMPT_FILE = HERE / "assistant-prompt.txt"
LOG_FILE = HERE / "runs" / "log.jsonl"

MODEL = "claude-sonnet-5"
MAX_TOKENS = 16000
MAX_CALLS = 8  # Claude calls per request, so a confused run can't run up costs

# From data/rental-rules.md. "sunset" means data/field-b-sunset.csv for that month.
HOURS = {
    "F1": ("08:00", "22:00"),
    "F2": ("08:00", "sunset"),
    "F3": ("08:00", "20:00"),
    "F4": ("08:00", "22:00"),
    "F5": ("09:00", "21:00"),
}
DEPOSITS = {"meeting room": 50, "picnic pavilion": 100, "soccer field": 100, "community room": 150}
MIN_LEAD_DAYS = 14
MAX_LEAD_MONTHS = 6
LEAGUE_MAX_LEAD_MONTHS = 9
NON_RESIDENT_MULTIPLIER = 1.5
LEAGUE_DISCOUNT = 0.25  # registered nonprofit youth leagues, soccer fields only
ACTIVE_STATUSES = {"confirmed", "pending"}

# Output guardrail: a reply containing any of these is held for staff (see check_confirmation).
CONFIRMATION_PHRASES = [
    "is confirmed",
    "you're booked",
    "you are booked",
    "all set",
    "reserved for you",
    "has been booked",
]

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "facility": {"type": "string"},
        "available": {"type": "string", "enum": ["yes", "no", "unclear"]},
        "reply": {"type": "string"},
        "needs_person": {"type": "boolean"},
    },
    "required": ["facility", "available", "reply", "needs_person"],
    "additionalProperties": False,
}

SLOT = {
    "facility_id": {"type": "string", "description": "Facility ID from the facilities list, e.g. F1."},
    "date": {"type": "string", "description": "Event date, YYYY-MM-DD."},
    "start": {"type": "string", "description": "Start time, 24-hour HH:MM."},
    "end": {"type": "string", "description": "End time, 24-hour HH:MM."},
}

TOOLS = [
    {
        "name": "check_availability",
        "description": (
            "Checks the facility's existing confirmed and pending bookings for an overlap with "
            "the requested time (back-to-back is not an overlap). If the slot is taken, returns "
            "one real alternative: the next open slot of the same length at that facility that "
            "day, or else another facility of the same type that is open at the requested time."
        ),
        "input_schema": {
            "type": "object",
            "properties": SLOT,
            "required": ["facility_id", "date", "start", "end"],
        },
    },
    {
        "name": "check_rules",
        "description": (
            "Checks the rental rules that can be checked in code: open hours (Field B closes at "
            "sunset), how far ahead the date is from today (14 days to 6 months, or 9 months for "
            "a registered league), and capacity. Returns ok and a list of problems."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                **SLOT,
                "group_size": {"type": "integer", "description": "Number of people. Omit if not given."},
                "league_name": {"type": "string", "description": "League or club name if the request names one. Omit otherwise."},
            },
            "required": ["facility_id", "date", "start", "end"],
        },
    },
    {
        "name": "quote_fee",
        "description": (
            "Computes the fee for the requested hours (whole hours, 1-hour minimum), applying "
            "the non-resident rate and the registered youth league discount where they apply, "
            "and returns the deposit. If residency is unknown, returns both rates."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "facility_id": SLOT["facility_id"],
                "start": SLOT["start"],
                "end": SLOT["end"],
                "residency": {"type": "string", "enum": ["resident", "non-resident", "unknown"]},
                "league_name": {"type": "string", "description": "League or club name if the request names one. Omit otherwise."},
            },
            "required": ["facility_id", "start", "end", "residency"],
        },
    },
]


class AssistantError(Exception):
    """A problem to report to the user in plain words. usage holds the
    (input_tokens, output_tokens) a failed request still used, or (0, 0) if none."""

    def __init__(self, message, usage=(0, 0)):
        super().__init__(message)
        self.usage = usage


class ToolInputError(Exception):
    """Bad tool input; returned to Claude as an error result so it can correct itself."""


# ---------- data ----------

def read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        raise AssistantError(f"File not found: {path}")


def read_csv(name):
    path = DATA / name
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        raise AssistantError(f"File not found: {path}")


def facilities():
    return {row["facility_id"]: row for row in read_csv("facilities.csv")}


def bookings():
    return read_csv("bookings.csv")


def leagues():
    return {row["league_name"].strip().lower(): row for row in read_csv("leagues.csv")}


def sunset(month):
    for row in read_csv("field-b-sunset.csv"):
        if int(row["month"]) == month:
            return row["sunset"]
    raise AssistantError(f"No sunset time for month {month} in field-b-sunset.csv")


# ---------- small helpers ----------

def to_minutes(hhmm):
    try:
        h, m = hhmm.strip().split(":")
        h, m = int(h), int(m)
    except (ValueError, AttributeError):
        raise ToolInputError(f"Time '{hhmm}' is not HH:MM (24-hour).")
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ToolInputError(f"Time '{hhmm}' is not a valid time.")
    return h * 60 + m


def to_hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def to_12h(minutes):
    """540 -> '9:00 AM', 720 -> '12:00 PM'."""
    h, m = divmod(minutes, 60)
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def to_date(text):
    try:
        return date.fromisoformat(text.strip())
    except (ValueError, AttributeError):
        raise ToolInputError(f"Date '{text}' is not YYYY-MM-DD.")


def get_facility(facility_id):
    fac = facilities().get(str(facility_id).strip().upper())
    if not fac:
        raise ToolInputError(f"Unknown facility_id '{facility_id}'. Use an ID from the facilities list.")
    return fac


def slot_minutes(start, end):
    s, e = to_minutes(start), to_minutes(end)
    if e <= s:
        raise ToolInputError(f"End time {end} must be after start time {start}.")
    return s, e


def open_hours(facility_id, day):
    opens, closes = HOURS[facility_id]
    if closes == "sunset":
        closes = sunset(day.month)
    return to_minutes(opens), to_minutes(closes)


def add_months(day, months):
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    for d in (day.day, 30, 29, 28):  # clamp to the last day of a short month
        try:
            return date(year, month, d)
        except ValueError:
            continue


def busy_times(facility_id, day):
    """(start, end) minutes of active bookings for one facility on one day."""
    return [
        (to_minutes(b["start_time"]), to_minutes(b["end_time"]))
        for b in bookings()
        if b["facility_id"] == facility_id and b["date"] == day.isoformat()
        and b["status"].strip().lower() in ACTIVE_STATUSES
    ]


def overlaps(s, e, busy):
    return [(bs, be) for bs, be in busy if s < be and bs < e]  # back-to-back is fine


def find_league(name):
    if not name or not name.strip():
        return None
    return leagues().get(name.strip().lower())


# ---------- tools ----------

def check_availability(facility_id, date, start, end, **_):
    fac = get_facility(facility_id)
    fid, day = fac["facility_id"], to_date(date)
    s, e = slot_minutes(start, end)
    clashes = overlaps(s, e, busy_times(fid, day))
    result = {
        "facility_id": fid,
        "facility": fac["name"],
        "date": day.isoformat(),
        "start": to_hhmm(s),
        "end": to_hhmm(e),
        "requested_time": f"{to_12h(s)} to {to_12h(e)}",
        "available": not clashes,
        # The existing bookings' own times, which are not the requested time.
        "conflicts": [
            {"start": to_hhmm(bs), "end": to_hhmm(be), "time": f"{to_12h(bs)} to {to_12h(be)}"}
            for bs, be in clashes
        ],
    }
    if clashes:
        result["alternative"] = find_alternative(fac, day, s, e)
    return result


def alternative(fac, day, start, end, relation):
    return {"facility": fac["name"], "facility_id": fac["facility_id"], "date": day.isoformat(),
            "start": to_hhmm(start), "end": to_hhmm(end),
            "time": f"{to_12h(start)} to {to_12h(end)}", "relation_to_request": relation}


def describe_later_slot(s, e, alt_start):
    """How a later slot at the same facility relates to the requested time, in plain words."""
    if alt_start == e:
        return "same facility and day, starting right when the requested time would have ended"
    if alt_start < e:
        return ("same facility and day, starting later than requested; it overlaps part of the "
                "requested time, so it is a shifted time, not a slot right after")
    return "same facility and day, later than the requested time"


def find_alternative(fac, day, s, e):
    """Next open slot of the same length at the same facility that day (30-minute steps,
    within open hours), else another facility of the same type open at the requested time."""
    fid, length = fac["facility_id"], e - s
    opens, closes = open_hours(fid, day)
    busy = busy_times(fid, day)
    start = s + 30
    while start + length <= closes:
        if start >= opens and not overlaps(start, start + length, busy):
            return alternative(fac, day, start, start + length, describe_later_slot(s, e, start))
        start += 30
    for other in facilities().values():
        oid = other["facility_id"]
        if oid == fid or other["type"] != fac["type"]:
            continue
        o_open, o_close = open_hours(oid, day)
        if o_open <= s and e <= o_close and not overlaps(s, e, busy_times(oid, day)):
            return alternative(other, day, s, e, "same day and time at another facility of the same type")
    return None


def check_rules(facility_id, date, start, end, today, group_size=None, league_name=None, **_):
    fac = get_facility(facility_id)
    fid, day = fac["facility_id"], to_date(date)
    s, e = slot_minutes(start, end)
    problems = []

    opens, closes = open_hours(fid, day)
    if s < opens or e > closes:
        problems.append(
            f"{fac['name']} is open {to_hhmm(opens)} to {to_hhmm(closes)} on {day.isoformat()}"
            + (" (sunset)" if HOURS[fid][1] == "sunset" else "")
            + "; the booking, including setup and cleanup, must fit inside those hours."
        )

    league = find_league(league_name)
    max_months = LEAGUE_MAX_LEAD_MONTHS if league else MAX_LEAD_MONTHS
    latest = add_months(today, max_months)
    lead_days = (day - today).days
    if lead_days < MIN_LEAD_DAYS:
        problems.append(
            f"The date is {lead_days} days from today ({today.isoformat()}); requests must be "
            f"made at least {MIN_LEAD_DAYS} days ahead."
        )
    elif day > latest:
        problems.append(
            f"The date is more than {max_months} months ahead; the latest date that can be "
            f"requested today is {latest.isoformat()}."
        )

    capacity = int(fac["capacity"])
    if group_size is not None and int(group_size) > capacity:
        problems.append(f"Group of {group_size} is over the capacity of {capacity} for {fac['name']}.")

    return {
        "facility_id": fid,
        "facility": fac["name"],
        "ok": not problems,
        "problems": problems,
        "open_hours": f"{to_hhmm(opens)}-{to_hhmm(closes)}",
        "days_ahead": lead_days,
        "capacity": capacity,
        "registered_league": league["league_name"] if league else None,
    }


def quote_fee(facility_id, start, end, residency="unknown", league_name=None, **_):
    fac = get_facility(facility_id)
    s, e = slot_minutes(start, end)
    hours = max(1, math.ceil((e - s) / 60))
    base = float(fac["hourly_fee"])

    league = find_league(league_name)
    discount = (
        league is not None
        and league["youth_nonprofit"].strip().lower() == "yes"
        and fac["type"] == "soccer field"
    )
    rate = base * (1 - LEAGUE_DISCOUNT) if discount else base

    def money(x):
        return round(x, 2)

    result = {
        "facility_id": fac["facility_id"],
        "facility": fac["name"],
        "hours_charged": hours,
        "deposit": DEPOSITS[fac["type"]],
        "league_discount_applied": discount,
    }
    if residency in ("resident", "unknown"):
        result["resident_hourly_rate"] = money(rate)
        result["resident_total"] = money(rate * hours)
    if residency in ("non-resident", "unknown"):
        result["non_resident_hourly_rate"] = money(rate * NON_RESIDENT_MULTIPLIER)
        result["non_resident_total"] = money(rate * NON_RESIDENT_MULTIPLIER * hours)
    if residency == "unknown":
        result["note"] = "Residency was not stated; both rates are shown."
    return result


def run_tool(name, tool_input, today):
    """Runs one tool. Returns (content, is_error)."""
    tools = {"check_availability": check_availability, "check_rules": check_rules, "quote_fee": quote_fee}
    if name not in tools:
        return f"Unknown tool '{name}'.", True
    try:
        args = dict(tool_input)
        if name == "check_rules":
            args["today"] = today
        return json.dumps(tools[name](**args)), False
    except ToolInputError as e:
        return str(e), True
    except (TypeError, ValueError) as e:
        return f"Bad input for {name}: {e}", True


# ---------- Claude ----------

def make_client():
    """The key is only held in memory."""
    key = read_text(API_KEY_FILE)
    if not key:
        raise AssistantError(f"API key file is empty: {API_KEY_FILE}")
    return anthropic.Anthropic(api_key=key)


def build_message(request, today):
    return (
        f"Today's date: {today.isoformat()} ({today.strftime('%A')})\n\n"
        f"<rental_rules>\n{read_text(DATA / 'rental-rules.md')}\n</rental_rules>\n\n"
        f"<facilities>\n{read_text(DATA / 'facilities.csv')}\n</facilities>\n\n"
        f"<booking_request>\n{request}\n</booking_request>"
    )


def check_confirmation(result):
    """Output guardrail, run on every reply in code: only staff can confirm a booking.
    If the reply contains a confirmation phrase (ignoring capitals, curly apostrophes
    counted as straight), sets needs_person to true and adds held_because naming the
    phrase(s) found. The reply text is never changed. Otherwise returns the result as is."""
    text = str(result.get("reply", "")).replace("’", "'").replace("‘", "'").lower()
    found = [p for p in CONFIRMATION_PHRASES if p in text]
    if found:
        result["needs_person"] = True
        result["held_because"] = ", ".join(found)
    return result


def write_log(model, request, output, input_tokens, output_tokens, seconds):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "input": request,
        "output": output,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "seconds": round(seconds, 2),
    }
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def ask(request, model=MODEL, today=None):
    """Handles one request. Returns the result as a dict."""
    result, _usage = ask_with_usage(request, model, today)
    return result


def ask_with_usage(request, model=MODEL, today=None):
    """Handles one request (one or more Claude calls) and logs it.
    Returns (result dict, (input_tokens, output_tokens)), totals across all calls."""
    totals = {"in": 0, "out": 0, "seconds": 0.0}
    try:
        result = run_agent(request, model, today, totals)
    except AssistantError as e:
        write_log(model, request, f"Error: {e}", totals["in"], totals["out"], totals["seconds"])
        raise AssistantError(str(e), (totals["in"], totals["out"]))
    write_log(model, request, json.dumps(result, ensure_ascii=False),
              totals["in"], totals["out"], totals["seconds"])
    return result, (totals["in"], totals["out"])


def run_agent(request, model, today, totals):
    """The tool loop. Adds each call's tokens and seconds to totals as it goes."""
    if today is None:
        today = date.today()
    elif isinstance(today, str):
        try:
            today = date.fromisoformat(today)
        except ValueError:
            raise AssistantError(f"--today '{today}' is not YYYY-MM-DD.")

    client = make_client()
    system = read_text(PROMPT_FILE)
    messages = [{"role": "user", "content": build_message(request, today)}]

    for _ in range(MAX_CALLS):
        started = time.perf_counter()
        try:
            response = client.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                system=system,
                tools=TOOLS,
                messages=messages,
                output_config={"format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
            )
        except anthropic.AuthenticationError:
            raise AssistantError(f"The API key in {API_KEY_FILE} was rejected.")
        except anthropic.RateLimitError:
            raise AssistantError("Rate limited by the Anthropic API. Wait a moment and try again.")
        except anthropic.APIStatusError as e:
            raise AssistantError(f"Anthropic API error {e.status_code}: {e.message}")
        except anthropic.APIConnectionError:
            raise AssistantError("Could not reach the Anthropic API. Check your internet connection.")
        finally:
            totals["seconds"] += time.perf_counter() - started
        totals["in"] += response.usage.input_tokens
        totals["out"] += response.usage.output_tokens

        if response.stop_reason == "refusal":
            raise AssistantError("The model declined the request (stop_reason: refusal).")
        if response.stop_reason == "max_tokens":
            raise AssistantError(f"The response hit the {MAX_TOKENS}-token limit.")

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    content, is_error = run_tool(block.name, block.input, today)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": content, "is_error": is_error})
            messages.append({"role": "user", "content": results})
            continue

        text = "".join(b.text for b in response.content if b.type == "text")
        try:
            result = json.loads(text)
        except json.JSONDecodeError:
            raise AssistantError(f"The model did not return valid JSON:\n{text}")
        return check_confirmation(result)

    raise AssistantError(f"Stopped after {MAX_CALLS} Claude calls without a final reply.")


def main():
    parser = argparse.ArgumentParser(description="Draft a reply to a facility booking request.")
    parser.add_argument("--request", required=True, help="The resident's booking request, as text.")
    parser.add_argument("--today", help="Treat this date (YYYY-MM-DD) as today, for repeatable tests.")
    args = parser.parse_args()

    if not args.request.strip():
        print("Error: --request is empty.", file=sys.stderr)
        sys.exit(1)

    try:
        result = ask(args.request, today=args.today)
    except AssistantError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
