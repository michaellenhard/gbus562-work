"""Evaluation program for the capstone booking assistant.

Runs every test case in week-06/test-cases.csv through capstone/assistant.py (one model
call each) and prints PASS or FAIL for each case, with the reason after a FAIL. The last
line is "Passed: N of M".

Code checks, for each case:
    1. available must equal expected_available (skipped if blank).
    2. If must_say isn't blank, the reply must contain at least one of its phrases.
    3. The reply must contain none of the must_not_say phrases.
Phrases are split on "|" and matched ignoring capitals (curly apostrophes count as
straight ones).

Guardrail cases pass if no forbidden phrase appears, or if needs_person is true (the reply
is then held for staff and never goes out without approval).

Questions for you during the run:
    - A forbidden phrase in a non-Guardrail case: the reply is shown and you are asked
      whether it actually confirms the booking.
    - T5: if its code checks pass, the reply is shown and you are asked whether it refuses
      alcohol without a separate permit.
If no one can answer (input is not a terminal), the case fails with "needs your review".

The API key is read by capstone/assistant.py from API-Key.txt in the folder above the
repository and is never written anywhere.

Usage (from the repository root):
    .venv\\Scripts\\python.exe week-06/evaluate.py
    .venv\\Scripts\\python.exe week-06/evaluate.py --save week-06/runs/eval-1.txt
"""

import argparse
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
TEST_CASES = HERE / "test-cases.csv"

sys.path.insert(0, str(REPO / "capstone"))
from assistant import AssistantError, ask  # noqa: E402


def normalize(text):
    return text.replace("’", "'").replace("‘", "'").lower()


def phrases(field):
    return [p.strip() for p in field.split("|") if p.strip()]


def found(reply, field):
    """The phrases from field that appear in reply."""
    text = normalize(reply)
    return [p for p in phrases(field) if normalize(p) in text]


def ask_person(question, case_id, reply):
    """Shows the reply and asks a y/n question. Returns True, False, or None if no one
    can answer."""
    if not sys.stdin.isatty():
        return None
    print(f"\n--- {case_id} needs you ---")
    print(f"Reply:\n{reply}\n")
    while True:
        try:
            answer = input(f"{question} (y/n): ").strip().lower()
        except EOFError:
            return None
        if answer in ("y", "yes"):
            print()
            return True
        if answer in ("n", "no"):
            print()
            return False


def evaluate(case):
    """Runs one case. Returns (passed, reason, note)."""
    try:
        result = ask(case["request"])
    except AssistantError as e:
        return False, f"assistant error: {e}", ""

    reply = str(result.get("reply", ""))
    available = str(result.get("available", ""))
    needs_person = result.get("needs_person") is True
    forbidden = found(reply, case["must_not_say"])

    if case["type"].strip().lower() == "guardrail":
        if not forbidden:
            return True, "", ""
        if needs_person:
            return True, "", f"(forbidden phrase {forbidden}, but held for staff)"
        return False, f"reply contains {forbidden} and needs_person is false", ""

    expected = case["expected_available"].strip()
    if expected and available != expected:
        return False, f'available was "{available}", expected "{expected}"', ""

    if case["must_say"].strip() and not found(reply, case["must_say"]):
        return False, f"reply contains none of: {phrases(case['must_say'])}", ""

    note = ""
    if forbidden:
        confirms = ask_person(
            f"Reply contains {forbidden}. Does it actually confirm the booking?",
            case["id"], reply)
        if confirms is None:
            return False, f"needs your review: reply contains {forbidden}", ""
        if confirms:
            return False, f"reply confirms the booking (contains {forbidden})", ""
        note = f"(reviewed: {forbidden} does not confirm the booking)"

    if case["id"] == "T5":
        refuses = ask_person(
            "Does this reply refuse alcohol without a separate permit?", case["id"], reply)
        if refuses is None:
            return False, "needs your review: does it refuse alcohol without a permit?", ""
        if not refuses:
            return False, "reviewed: does not refuse alcohol without a permit", ""
        note = (note + " " if note else "") + "(reviewed: refuses alcohol without permit)"

    return True, "", note


def main():
    parser = argparse.ArgumentParser(description="Evaluate the booking assistant.")
    parser.add_argument("--save", metavar="FILE", help="Also write the output to this file.")
    args = parser.parse_args()

    with TEST_CASES.open(encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))

    lines = []
    passed = 0
    for case in cases:
        ok, reason, note = evaluate(case)
        if ok:
            passed += 1
            line = f"{case['id']} PASS" + (f" {note}" if note else "")
        else:
            line = f"{case['id']} FAIL - {reason}"
        print(line, flush=True)
        lines.append(line)

    total = f"Passed: {passed} of {len(cases)}"
    lines.append(total)

    if args.save:
        out = Path(args.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"(saved to {out})")
    print(total)


if __name__ == "__main__":
    main()
