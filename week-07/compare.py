"""Compare models on the capstone booking assistant by quality, cost, and speed.

Runs every test case in week-06/test-cases.csv through capstone/assistant.py on each model
named with --models, and decides PASS or FAIL with the same rules as week-06/evaluate.py
(copied below in judge(), including the y/n questions where code can't judge). Because the
questions come per model, you may be asked the same kind of question once for each model.

For every case on every model, one line of JSON is appended to week-07/runs/compare.jsonl
with: timestamp, model, case_id, input, output, input_tokens, output_tokens, seconds,
result. Tokens and seconds are totals across every Claude call for the case (the assistant
makes one call per case). output is the assistant's JSON, or the error message if the call
failed. The log is only ever appended to.

At the end, for each model: passed N of M, cost per run (average of input_tokens x input
price + output_tokens x output price, / 1,000,000, prices from week-07/prices.csv), and
average seconds per run.

Prompt caching is not used. The API key is read by capstone/assistant.py from API-Key.txt
in the folder above the repository and is never written anywhere.

Usage (from the repository root):
    .venv\\Scripts\\python.exe week-07/compare.py --models claude-sonnet-5,claude-haiku-4-5
"""

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
TEST_CASES = REPO / "week-06" / "test-cases.csv"
PRICES = HERE / "prices.csv"
LOG = HERE / "runs" / "compare.jsonl"

sys.path.insert(0, str(REPO / "capstone"))
sys.path.insert(0, str(REPO / "week-06"))
from assistant import MODEL, AssistantError, ask_with_usage  # noqa: E402
from evaluate import ask_person, found, phrases  # noqa: E402


def judge(case, result):
    """The decision rules of week-06/evaluate.py's evaluate(), applied to a result the
    assistant already returned. Returns (passed, reason, note)."""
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


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_prices():
    """{model: (input_per_million, output_per_million)}"""
    return {
        row["model"].strip(): (float(row["input_per_million"]), float(row["output_per_million"]))
        for row in read_csv(PRICES)
    }


def run_case(model, case):
    """Runs one case on one model, appends it to the log, and returns the log record."""
    start = time.perf_counter()
    try:
        result, (input_tokens, output_tokens) = ask_with_usage(case["request"], model)
        error = None
    except AssistantError as e:
        result, error = None, str(e)
        input_tokens, output_tokens = e.usage
    seconds = time.perf_counter() - start

    if error is None:
        passed, reason, note = judge(case, result)
    else:
        passed, reason, note = False, f"assistant error: {error}", ""

    record = {
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": model,
        "case_id": case["id"],
        "input": case["request"],
        "output": result if error is None else error,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "seconds": round(seconds, 2),
        "result": "PASS" if passed else "FAIL",
    }
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    line = f"{case['id']} {record['result']}"
    if not passed:
        line += f" - {reason}"
    elif note:
        line += f" {note}"
    print(f"  {line}  ({record['seconds']}s)", flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description="Compare models on the booking assistant.")
    parser.add_argument("--models", default=MODEL,
                        help=f"Comma-separated model names (default: {MODEL}).")
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        print("Error: --models is empty.", file=sys.stderr)
        sys.exit(1)

    prices = read_prices()
    missing = [m for m in models if m not in prices]
    if missing:
        print(f"Error: not in {PRICES.name}: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    cases = read_csv(TEST_CASES)
    if not cases:
        print(f"Error: no test cases in {TEST_CASES}", file=sys.stderr)
        sys.exit(1)

    records = {}
    for model in models:
        print(f"\n{model}", flush=True)
        records[model] = [run_case(model, case) for case in cases]

    print("\nSummary")
    for model in models:
        runs = records[model]
        in_price, out_price = prices[model]
        passed = sum(r["result"] == "PASS" for r in runs)
        cost = sum(r["input_tokens"] * in_price + r["output_tokens"] * out_price
                   for r in runs) / 1_000_000 / len(runs)
        seconds = sum(r["seconds"] for r in runs) / len(runs)
        print(f"{model}: passed {passed} of {len(runs)}, "
              f"cost per run ${cost:.4f}, average {seconds:.2f} seconds per run")
    print(f"\n(log appended to {LOG.relative_to(REPO)})")


if __name__ == "__main__":
    main()
