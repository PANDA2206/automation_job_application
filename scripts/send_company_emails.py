#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import mimetypes
import os
import re
import smtplib
import sys
import time
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Iterable, Mapping

EMAIL_RE = re.compile(r"^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$", re.I)
PLACEHOLDER_RE = re.compile(r"{{\s*([a-zA-Z0-9_]+)\s*}}")

TARGET_FIELDS = [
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
    return str(value or "").strip().lower()


def validate_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value))


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if value and value[0] in {"'", '"'} and value[-1] == value[0]:
            value = value[1:-1]
        os.environ.setdefault(key, value)


def ensure_sent_log(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.stat().st_size == 0:
        path.write_text("email\n", encoding="utf-8")


def load_sent_set(path: Path) -> set[str]:
    ensure_sent_log(path)
    sent: set[str] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.lower() == "email":
            continue
        sent.add(line.lower())
    return sent


def append_sent(path: Path, email: str) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{email}\n")


def read_companies_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows_raw = list(reader)

    rows: list[dict[str, str]] = []
    seen: set[str] = set()

    for raw in rows_raw:
        normalized: dict[str, str] = {}
        for k, v in raw.items():
            nk = normalize_col(k)
            if v is None:
                normalized[nk] = ""
            else:
                normalized[nk] = str(v).strip()

        company_name = (normalized.get("company_name") or "").strip()
        contact_name = (normalized.get("contact_name") or "").strip() or "Hiring Team"
        email = clean_email(normalized.get("email") or "")
        location = (normalized.get("location") or "").strip()
        job_title = (normalized.get("job_title") or "").strip()
        notes = (normalized.get("notes") or "").strip()

        if not validate_email(email):
            continue
        if email in seen:
            continue
        seen.add(email)

        rows.append(
            {
                "company_name": company_name,
                "contact_name": contact_name,
                "email": email,
                "location": location,
                "job_title": job_title,
                "notes": notes,
            }
        )

    return rows


def render_template(template: str, data: Mapping[str, str]) -> str:
    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        return str(data.get(key, ""))

    return PLACEHOLDER_RE.sub(repl, template)


def load_template(path: Path) -> str:
    return path.read_text(encoding="utf-8").rstrip() + "\n"


def find_default_resume() -> Path | None:
    preferred = Path("resume/pankaj_resume_de.pdf")
    if preferred.exists():
        return preferred

    resume_dir = Path("resume")
    if not resume_dir.exists():
        return None

    pdfs = sorted([p for p in resume_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"])
    if len(pdfs) == 1:
        return pdfs[0]
    return None


def build_email(
    *,
    from_name: str,
    from_email: str,
    to_email: str,
    subject: str,
    body: str,
    attachment_path: Path | None,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    if attachment_path:
        data = attachment_path.read_bytes()
        content_type, _ = mimetypes.guess_type(str(attachment_path))
        if not content_type:
            content_type = "application/octet-stream"
        maintype, subtype = content_type.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=attachment_path.name)

    return msg


def smtp_connect(host: str, port: int, mode: str) -> smtplib.SMTP:
    m = (mode or "").strip().lower()
    if m in {"ssl", "smtps"}:
        return smtplib.SMTP_SSL(host, port, timeout=30)

    client = smtplib.SMTP(host, port, timeout=30)
    client.ehlo()
    if m in {"starttls", "tls"}:
        client.starttls()
        client.ehlo()
    return client


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send templated emails from a companies CSV (no n8n).")
    parser.add_argument("--input", default="data/companies_normalized.csv", help="CSV with at least company_name,email columns")
    parser.add_argument("--sent-log", default="data/sent_log.csv", help="Path to sent_log.csv (1 email per line)")
    parser.add_argument("--resume", default="", help="PDF path to attach (defaults to resume/*.pdf if found)")
    parser.add_argument("--subject-template", default="templates/general_email_subject.txt", help="Subject template file")
    parser.add_argument("--body-template", default="templates/general_email_body.txt", help="Body template file")
    parser.add_argument("--sleep-seconds", type=int, default=60, help="Delay between emails")
    parser.add_argument("--limit", type=int, default=0, help="Max emails to send (0 = no limit)")
    parser.add_argument("--dry-run", action="store_true", help="Print what would be sent; do not send")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Actually send emails (required unless --dry-run is set)",
    )
    parser.add_argument("--env-file", default=".env", help="Optional .env file to load (default: .env)")
    args = parser.parse_args(list(argv) if argv is not None else None)

    env_path = Path(args.env_file)
    if env_path.name and env_path.exists():
        load_env_file(env_path)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Input CSV not found: {input_path}", file=sys.stderr)
        return 2

    sent_log_path = Path(args.sent_log)
    sent = load_sent_set(sent_log_path)

    resume_path: Path | None
    if args.resume:
        resume_path = Path(args.resume)
    else:
        resume_path = find_default_resume()

    if resume_path and not resume_path.exists():
        print(f"Resume file not found: {resume_path}", file=sys.stderr)
        return 2

    subject_template_path = Path(args.subject_template)
    body_template_path = Path(args.body_template)
    if not subject_template_path.exists():
        print(f"Subject template not found: {subject_template_path}", file=sys.stderr)
        return 2
    if not body_template_path.exists():
        print(f"Body template not found: {body_template_path}", file=sys.stderr)
        return 2

    subject_template = load_template(subject_template_path)
    body_template = load_template(body_template_path)

    companies = read_companies_csv(input_path)
    queue = [c for c in companies if c["email"] not in sent]
    if args.limit and args.limit > 0:
        queue = queue[: args.limit]

    print(f"Loaded {len(companies)} valid unique rows from {input_path}")
    print(f"Already sent (will skip): {len(sent)}")
    print(f"To send now: {len(queue)}")
    print(f"Sent log: {sent_log_path}")
    print(f"Resume: {resume_path if resume_path else '(no attachment)'}")

    if args.dry_run:
        for row in queue:
            data = {
                **row,
                "company_name": row["company_name"] or "your company",
                "contact_name": row["contact_name"] or "Hiring Team",
                "location": row["location"] or "Germany",
            }
            subject = render_template(subject_template, data).strip()
            body = render_template(body_template, data).rstrip()
            print("-" * 40)
            print(f"TO: {row['email']}")
            print(f"SUBJECT: {subject}")
            print(body)
        return 0

    if not args.yes:
        print("Refusing to send without --yes. Use --dry-run first, then re-run with --yes.", file=sys.stderr)
        return 2

    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port_raw = os.getenv("SMTP_PORT", "465").strip()
    smtp_mode = os.getenv("SMTP_MODE", "ssl").strip()

    if not smtp_user or not smtp_password:
        print("Missing SMTP credentials. Set SMTP_USER and SMTP_PASSWORD (use a Gmail App Password).", file=sys.stderr)
        return 2

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        print(f"Invalid SMTP_PORT: {smtp_port_raw}", file=sys.stderr)
        return 2

    from_name = os.getenv("SENDER_NAME", "").strip()
    from_email = os.getenv("SENDER_EMAIL", "").strip() or smtp_user

    try:
        with smtp_connect(smtp_host, smtp_port, smtp_mode) as smtp:
            smtp.login(smtp_user, smtp_password)

            for idx, row in enumerate(queue, start=1):
                data = {
                    **row,
                    "company_name": row["company_name"] or "your company",
                    "contact_name": row["contact_name"] or "Hiring Team",
                    "location": row["location"] or "Germany",
                }
                subject = render_template(subject_template, data).strip()
                body = render_template(body_template, data).rstrip()

                msg = build_email(
                    from_name=from_name,
                    from_email=from_email,
                    to_email=row["email"],
                    subject=subject,
                    body=body,
                    attachment_path=resume_path,
                )
                smtp.send_message(msg)
                append_sent(sent_log_path, row["email"])
                print(f"[{idx}/{len(queue)}] sent -> {row['email']}")

                if args.sleep_seconds > 0 and idx < len(queue):
                    time.sleep(args.sleep_seconds)

    except smtplib.SMTPException as e:
        print(f"SMTP error: {e}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

