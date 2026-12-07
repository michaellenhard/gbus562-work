"""Recreation facility booking assistant (capstone, rough first version).

Takes one booking request as text, sends it to Claude in a single call together with the
system prompt (assistant-prompt.txt), the rental rules, and the facilities and bookings
data, and prints JSON with four fields:

    facility       the facility name from facilities.csv, or "unknown"
    available      "yes", "no", or "unclear"
    reply          a short, friendly draft reply to the resident
    needs_person   true or false
    held_because   only when the output guardrail trips: the confirmation phrase(s) found

The output guardrail (check_confirmation) runs in code on every reply: if the reply
contains a phrase that tells the resident the booking is confirmed, needs_person is set to
true, whatever the model said. The reply text is not changed.

All data is made up for a class project (see README.md). Nothing is ever sent to a
resident and no booking is ever confirmed: staff review every draft.

The API key is read from API-Key.txt in the folder above the repository and is never
written anywhere.

ask(request, model) takes an optional model name (default claude-sonnet-5);
ask_with_usage() also returns the input and output token counts.

Usage:
    python capstone/assistant.py --request "Can I book Field B on March 6 from 1 to 3 PM?"
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import anthropic

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
API_KEY_FILE = REPO.parent / "API-Key.txt"
DATA = HERE / "data"
PROMPT_FILE = HERE / "assistant-prompt.txt"

MODEL = "claude-sonnet-5"
MAX_TOKENS = 16000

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


class AssistantError(Exception):
    """A problem to report to the user in plain words. usage holds the
    (input_tokens, output_tokens) a failed call still used, or (0, 0) if none."""

    def __init__(self, message, usage=(0, 0)):
        super().__init__(message)
        self.usage = usage


def read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig").strip()
    except FileNotFoundError:
        raise AssistantError(f"File not found: {path}")


def make_client():
    """The key is only held in memory."""
    key = read_text(API_KEY_FILE)
    if not key:
        raise AssistantError(f"API key file is empty: {API_KEY_FILE}")
    return anthropic.Anthropic(api_key=key)


def build_message(request):
    return (
        f"Today's date: {date.today().isoformat()}\n\n"
        f"<rental_rules>\n{read_text(DATA / 'rental-rules.md')}\n</rental_rules>\n\n"
        f"<facilities>\n{read_text(DATA / 'facilities.csv')}\n</facilities>\n\n"
        f"<bookings>\n{read_text(DATA / 'bookings.csv')}\n</bookings>\n\n"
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


def ask(request, model=MODEL):
    """One model call. Returns the parsed JSON as a dict."""
    result, _usage = ask_with_usage(request, model)
    return result


def ask_with_usage(request, model=MODEL):
    """One model call. Returns (result dict, (input_tokens, output_tokens))."""
    system = read_text(PROMPT_FILE)
    message = build_message(request)
    try:
        response = make_client().messages.create(
            model=model,
            max_tokens=MAX_TOKENS,
            system=system,
            messages=[{"role": "user", "content": message}],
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

    usage = (response.usage.input_tokens, response.usage.output_tokens)
    if response.stop_reason == "refusal":
        raise AssistantError("The model declined the request (stop_reason: refusal).", usage)
    if response.stop_reason == "max_tokens":
        raise AssistantError(f"The response hit the {MAX_TOKENS}-token limit.", usage)

    text = "".join(b.text for b in response.content if b.type == "text")
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        raise AssistantError(f"The model did not return valid JSON:\n{text}", usage)
    return check_confirmation(result), usage


def main():
    parser = argparse.ArgumentParser(description="Draft a reply to a facility booking request.")
    parser.add_argument("--request", required=True, help="The resident's booking request, as text.")
    args = parser.parse_args()

    if not args.request.strip():
        print("Error: --request is empty.", file=sys.stderr)
        sys.exit(1)

    try:
        result = ask(args.request)
    except AssistantError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
