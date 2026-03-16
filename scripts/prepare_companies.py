#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

EMAIL_RE = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.I)
TARGET_COLUMNS = [
    "company_name",
    "contact_name",
    "email",
    "location",
    "job_title",
    "notes",
]

ALIASES = {
    "company_name": {"company_name", "company", "organisation", "organization", "employer"},
    "contact_name": {"contact_name", "contact", "name", "hr_name", "person"},
    "email": {"email", "email_address", "mail", "mail_id", "contact_email"},
    "location": {"location", "city", "place", "region"},
    "job_title": {"job_title", "role", "position", "designation", "title"},
    "notes": {"notes", "note", "remarks", "comment", "comments"},
}


def normalize_col(col: str) -> str:
    c = str(col).strip().lower().replace(" ", "_")
    for target, variants in ALIASES.items():
        if c in variants:
            return target
    return c


def clean_email(value: str) -> str:
    v = str(value or "").strip().lower()
    return v


def validate_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value))


def normalize_rows(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    seen_emails: set[str] = set()

    for raw in rows:
        key_normalized: dict[str, str] = {}
        for k, v in raw.items():
            nk = normalize_col(k)
            if v is None:
                key_normalized[nk] = ""
            else:
                key_normalized[nk] = str(v).strip()

        out: dict[str, str] = {c: str(key_normalized.get(c, "") or "").strip() for c in TARGET_COLUMNS}
        out["email"] = clean_email(out["email"])

        if not validate_email(out["email"]):
            continue
        if out["email"] in seen_emails:
            continue

        seen_emails.add(out["email"])
        normalized.append(out)

    return normalized


def parse_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return normalize_rows(rows)


def parse_xlsx(path: Path) -> list[dict[str, str]]:
    try:
        from openpyxl import load_workbook  # type: ignore[import-not-found]
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            "Missing dependency for .xlsx: openpyxl. Install it (pip install openpyxl) or convert your file to .csv/.txt."
        ) from e

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active

    rows_iter = ws.iter_rows(values_only=True)
    headers = next(rows_iter, None)
    if not headers:
        return []

    header_names: list[str] = [str(h).strip() if h is not None else "" for h in headers]
    data_rows: list[dict[str, Any]] = []

    for row in rows_iter:
        if row is None:
            continue
        values = list(row)
        # Skip fully-empty rows
        if not any(v is not None and str(v).strip() for v in values):
            continue

        mapped: dict[str, Any] = {}
        for idx, key in enumerate(header_names):
            if not key:
                continue
            mapped[key] = values[idx] if idx < len(values) else ""
        data_rows.append(mapped)

    return normalize_rows(data_rows)


def parse_txt(lines: Iterable[str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    header_seen = False

    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        lower = line.lower().replace(" ", "")
        if not header_seen and (lower.startswith("company_name,") or lower.startswith("company_name|")):
            header_seen = True
            continue

        if "|" in line:
            parts = [p.strip() for p in line.split("|")]
        elif "," in line:
            parts = next(csv.reader([line]))
            parts = [p.strip() for p in parts]
        else:
            parts = ["", "", line.strip(), "", "", ""]

        while len(parts) < 6:
            parts.append("")

        rows.append(
            {
                "company_name": parts[0],
                "contact_name": parts[1],
                "email": clean_email(parts[2]),
                "location": parts[3],
                "job_title": parts[4],
                "notes": parts[5],
            }
        )

    return normalize_rows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize company list to a standard CSV for n8n")
    parser.add_argument("--input", required=True, help="Input .txt/.csv/.xlsx file")
    parser.add_argument("--output", required=True, help="Output normalized CSV path")
    args = parser.parse_args()

    src = Path(args.input)
    dst = Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        raise FileNotFoundError(f"Input file not found: {src}")

    ext = src.suffix.lower()
    if ext == ".csv":
        rows = parse_csv(src)
    elif ext == ".xlsx":
        rows = parse_xlsx(src)
    elif ext == ".xls":
        raise ValueError("Legacy .xls is not supported by default. Convert to .xlsx/.csv, or extend the script to use pandas/xlrd.")
    elif ext == ".txt":
        rows = parse_txt(src.read_text(encoding="utf-8").splitlines())
    else:
        raise ValueError("Supported input formats: .txt, .csv, .xlsx")

    with dst.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=TARGET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} unique valid rows to {dst}")


if __name__ == "__main__":
    main()
