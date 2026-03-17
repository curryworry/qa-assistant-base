#!/usr/bin/env python3
import json
import sys
from pathlib import Path

from dotenv import load_dotenv


def main():
    backend_dir = Path(__file__).resolve().parents[1]
    load_dotenv(backend_dir / ".env")

    # Local import after env load.
    from app import _run_nightly_rule_evaluation  # noqa: PLC0415

    summary, run_error = _run_nightly_rule_evaluation()
    if run_error:
        print(json.dumps({"error": run_error}, indent=2))
        return 1
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
