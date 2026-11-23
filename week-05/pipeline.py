"""Fixed pipeline: a company's response to one supplier email, using specialists.py.

--org names the company folder (a path, or a folder name inside week-05, such as
copperline-coffee); without it, week-05/brookfield-bikes is used.

Steps, always in this order:
  1. The supply analyst works out which customer orders are at risk.
  2. A customer notice for each order at risk (skipped if there are none).
  3. A reply to the supplier.
Every draft goes through the review step in specialists.py (writer, reviewer, at most 2
revisions, name check) and is saved to week-05/drafts/<company>. Nothing is ever sent.
The analyst's brief and each final draft are printed in full.

At the end it prints a summary: drafts saved, drafts marked for a person, decisions for a
person, and total tokens. --save FILE also writes everything printed to FILE (UTF-8).

Usage:
    python week-05/pipeline.py --email week-05/brookfield-bikes/supplier-emails/01-northgate-controller-delay.eml
    python week-05/pipeline.py --email week-05/brookfield-bikes/supplier-emails/01-northgate-controller-delay.eml --save week-05/runs/pipeline-01.txt
    python week-05/pipeline.py --org copperline-coffee --email week-05/copperline-coffee/supplier-emails/01-danforth-pump-delay.eml
"""

import argparse
import json
import sys
from pathlib import Path

import specialists as sp


class Tee:
    """Writes to a console stream and to the --save file."""

    def __init__(self, stream, file):
        self.stream, self.file = stream, file

    def write(self, text):
        self.stream.write(text)
        self.file.write(text)
        return len(text)

    def flush(self):
        self.stream.flush()
        self.file.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def step(number, title):
    print(f"\n{'=' * 70}\nSTEP {number}: {title}\n{'=' * 70}")


def run(email_path, state):
    """Runs the three steps, keeping the brief and results in state (so a failure partway
    still leaves what finished for the summary)."""
    email = sp.read_email(email_path)
    results = state["results"]

    step(1, "supply analyst")
    brief = state["brief"] = sp.run_analyst(email)

    orders = [o for o in brief.get("orders_at_risk") or [] if isinstance(o, dict)]
    step(2, "customer notices")
    if not orders:
        print("No orders at risk: skipping customer notices.")
    for order in orders:
        results.append(sp.reviewed_customer_notice(order))

    step(3, "reply to the supplier")
    reply = sp.reviewed_supplier_reply(email, brief)
    if reply is None:
        print("The supplier writer found no reply is needed: nothing saved.")
    else:
        results.append(reply)


def summary(brief, results):
    print(f"\n{'=' * 70}\nSUMMARY\n{'=' * 70}")
    print(f"Drafts saved: {len(results)}")
    for r in results:
        print(f"  {r['path']}  (reviewer: {r['verdict']}, {r['revisions']} revision(s))")

    marked = [r for r in results if r["needs_person"]]
    print(f"\nDrafts marked for a person: {len(marked)}")
    for r in marked:
        print(f"  {r['path']}")
        for flag in r["flags"]:
            print(f"    - {flag}")

    decisions = (brief or {}).get("decisions_for_a_person") or []
    print(f"\nDecisions for a person: {len(decisions)}")
    for d in decisions:
        print(f"  - {d}")

    total_in = sum(t["input"] for t in sp.TOKENS.values())
    total_out = sum(t["output"] for t in sp.TOKENS.values())
    print(f"\nTotal tokens: {total_in + total_out} ({total_in} input, {total_out} output)")
    sp.token_report()


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Prepare a company's response to one supplier email.")
    sp.add_org_argument(parser)
    parser.add_argument("--email", required=True, type=Path, help="path of one supplier email (.eml)")
    parser.add_argument("--save", metavar="FILE", type=Path,
                        help="also write everything printed to this text file (UTF-8)")
    args = parser.parse_args()
    if not args.email.is_file():
        parser.error(f"email file not found: {args.email}")

    save_file = None
    if args.save:
        try:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            save_file = args.save.open("w", encoding="utf-8")
        except OSError as e:
            parser.error(f"cannot write --save file {args.save}: {e}")
        sys.stdout = Tee(sys.stdout, save_file)
        sys.stderr = Tee(sys.stderr, save_file)

    code, state = 0, {"brief": None, "results": []}
    try:
        sp.print_run_header(sp.set_org(args.org), args.email)
        run(args.email, state)
    except sp.SpecialistError as e:
        print(f"\nError: {e}\nThe pipeline stopped; the summary covers what finished.", file=sys.stderr)
        code = 1
    finally:
        summary(state["brief"], state["results"])
        if save_file:
            sys.stdout.flush()
            sys.stdout, sys.stderr = sys.stdout.stream, sys.stderr.stream
            save_file.close()
            print(f"\nOutput saved to {args.save}")
    sys.exit(code)


if __name__ == "__main__":
    main()
