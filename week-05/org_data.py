"""Reads a company folder for the week 5 supplier-response team.

A company folder (such as week-05/brookfield-bikes or week-05/copperline-coffee) holds:
    parts.csv  inbound.csv  bill-of-materials.csv  orders.csv  suppliers.csv
    prompts/   (analyst, supplier-writer, customer-writer, reviewer, orchestrator .txt)
    supplier-emails/

Column names differ between companies, so they are not assumed. Each CSV's header row is
matched against the patterns below to find which column holds each field: for example
the product column of orders.csv may be "model" or "product", the quantity "qty" or
"units", the parts per unit "qty_per_bike" or "per_unit", and the ship day
"ship_in_days" or "ship_by_day". Rows come back keyed by the field names on the left
(product, qty, per_unit, ship_day, ...), so the rest of the code never sees the CSV's own
column names. A column that matches no field is ignored; a field that matches no column,
or more than one, is an error that names the header row.
"""

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_ORG = HERE / "brookfield-bikes"
PROMPT_NAMES = ("analyst", "supplier-writer", "customer-writer", "reviewer", "orchestrator")


class DataError(Exception):
    """A company folder or one of its CSV files is missing or can't be understood."""


# For each file, the fields to find, in the order they are matched (more specific ones
# first, so a column taken by one field is not offered to the next).
# Each field: (name, include pattern, exclude pattern or None, integer?).
# Patterns are matched against the header lowercased with non-letters turned into "_".
FIELDS = {
    "parts.csv": [
        ("part_id", r"part|component|sku", r"desc|name|supplier|vendor", False),
        ("on_hand", r"on_?hand|stock|inventory|available", None, True),
        ("supplier", r"supplier|vendor", None, False),
        ("description", r"desc|name|title", None, False),
    ],
    "inbound.csv": [
        ("po_number", r"(^|_)po($|_)|purchase_?order", None, False),
        ("part_id", r"part|component|sku", None, False),
        ("supplier", r"supplier|vendor", None, False),
        ("arrives_day", r"arriv|eta|due|deliver|day", None, True),
        ("qty", r"qty|quant|units|count|amount", None, True),
    ],
    "bill-of-materials.csv": [
        ("part_id", r"part|component", r"per|qty|quant", False),
        ("per_unit", r"per|each|qty|quant|count|units", None, True),
        ("product", r"model|product|item|machine|bike|assembly|sku", None, False),
    ],
    "orders.csv": [
        ("order_id", r"order", r"date|day|qty|quant", False),
        ("contact_email", r"e_?mail", None, False),
        ("late_penalty", r"penalt|late|liquidated", None, False),
        ("ship_day", r"ship|due|deliver|day", None, True),
        ("customer", r"customer|client|account|buyer|company|name", r"contact", False),
        ("qty", r"qty|quant|units|count|amount|bikes|machines|pieces", r"per", True),
        ("product", r"model|product|item|machine|bike|sku", None, False),
    ],
    "suppliers.csv": [
        ("contact_email", r"e_?mail", None, False),
        ("part_id", r"part|component|sku", None, False),
        ("contact_name", r"contact|name|rep|person", r"supplier|vendor", False),
        ("supplier", r"supplier|vendor|company", None, False),
    ],
}


def normalize(header):
    return re.sub(r"[^a-z0-9]+", "_", header.strip().lower()).strip("_")


def find_columns(name, header):
    """Returns {field: column name} for one CSV's header row."""
    available = [h for h in header if h.strip()]
    found = {}
    for field, include, exclude, _ in FIELDS[name]:
        matches = [h for h in available
                   if re.search(include, normalize(h)) and not (exclude and re.search(exclude, normalize(h)))]
        exact = [h for h in matches if normalize(h) == field]
        if exact:
            matches = exact
        if len(matches) != 1:
            problem = "no column" if not matches else f"{len(matches)} columns ({', '.join(matches)})"
            raise DataError(f"{name}: {problem} looks like the {field.replace('_', ' ')}. "
                            f"Header row: {', '.join(header)}")
        found[field] = matches[0]
        available.remove(matches[0])
    return found


def read_file(org_dir, name):
    """Returns (rows keyed by field name, {field: column name})."""
    path = org_dir / name
    try:
        with path.open(newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = [h.strip() for h in (reader.fieldnames or [])]
            raw = [{(k or "").strip(): (v or "").strip() for k, v in row.items() if isinstance(v, str)}
                   for row in reader]
    except FileNotFoundError:
        raise DataError(f"{path} not found")
    columns = find_columns(name, header)
    rows = []
    for n, r in enumerate(raw, start=2):
        if not any(r.values()):
            continue
        row = {}
        for field, include, exclude, is_int in FIELDS[name]:
            value = r.get(columns[field], "")
            if is_int:
                try:
                    value = int(value)
                except ValueError:
                    raise DataError(f"{name} line {n}: {columns[field]} is not a whole number: {value!r}")
            row[field] = value
        rows.append(row)
    return rows, columns


def parse_yes_no(value, where):
    v = str(value).strip().lower()
    if v in ("yes", "y", "true", "1"):
        return True
    if v in ("no", "n", "false", "0", ""):
        return False
    raise DataError(f"{where}: late penalty must be yes or no, got {value!r}")


def load(org_dir):
    """Reads and checks the five CSV files. Returns a dict of lists of rows keyed by field
    name, plus "columns": {file: {field: column name}}."""
    data, columns = {}, {}
    for key, name in (("parts", "parts.csv"), ("inbound", "inbound.csv"),
                      ("bom", "bill-of-materials.csv"), ("orders", "orders.csv"),
                      ("suppliers", "suppliers.csv")):
        data[key], columns[name] = read_file(org_dir, name)
    for o in data["orders"]:
        o["late_penalty"] = parse_yes_no(o["late_penalty"], f"orders.csv order {o['order_id']}")
    products = {b["product"] for b in data["bom"]}
    unknown = sorted({o["product"] for o in data["orders"]} - products)
    if unknown:
        raise DataError(f"orders.csv has products missing from bill-of-materials.csv: {', '.join(unknown)}")
    data["columns"] = columns
    return data


def resolve_org(value=None):
    """Returns the company folder for --org: a path, or a folder name inside week-05.
    None means week-05/brookfield-bikes."""
    if not value:
        org = DEFAULT_ORG
    else:
        org = Path(value).expanduser()
        if not org.is_dir() and not org.is_absolute() and (HERE / value).is_dir():
            org = HERE / value
    org = org.resolve()
    if not org.is_dir():
        raise DataError(f"Company folder not found: {value}")
    missing = [n for n in FIELDS if not (org / n).is_file()]
    missing += [f"prompts/{p}.txt" for p in PROMPT_NAMES if not (org / "prompts" / f"{p}.txt").is_file()]
    if missing:
        raise DataError(f"{org} is missing: {', '.join(missing)}")
    return org


def describe_columns(data):
    """One line per file: which column holds each field."""
    return [f"{name}: " + ", ".join(f"{field}={col}" for field, col in cols.items())
            for name, cols in data["columns"].items()]
