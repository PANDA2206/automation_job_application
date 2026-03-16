#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create sent_log.csv if missing")
    parser.add_argument("--path", required=True, help="Path to sent_log.csv")
    args = parser.parse_args()

    out = Path(args.path)
    out.parent.mkdir(parents=True, exist_ok=True)

    if not out.exists() or out.stat().st_size == 0:
        out.write_text("email\n", encoding="utf-8")
        print(f"Created {out}")
    else:
        print(f"Validation file already exists: {out}")


if __name__ == "__main__":
    main()
