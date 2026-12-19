"""Run with python -m modelgate from the repository root."""

import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .data import TRAIN
from .evaluate import evaluate
from .gateway import DIRECTORY, MAX_REQUEST_BYTES, AuditUnavailable, Gateway
from .model import train
from .release import ModelRejected

OUTPUT = Path("artifacts")
MODEL = OUTPUT / "model.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Local ticket routing security lab")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Train, verify and evaluate on synthetic data")
    commands.add_parser("train", help="Rebuild the JSON model without changing its trusted pin")
    route = commands.add_parser("route", help="Read one synthetic JSON ticket from stdin")
    route.add_argument(
        "--as-user",
        required=True,
        choices=sorted(DIRECTORY),
        help="Simulate an upstream identity. This is not authentication.",
    )
    args = parser.parse_args()
    try:
        OUTPUT.mkdir(exist_ok=True)
        if args.command == "route":
            body = sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 3).removesuffix(b"\n")
            body = body.removesuffix(b"\r")
            with (OUTPUT / "audit.jsonl").open("a", encoding="utf-8") as audit:
                result = Gateway(MODEL, audit).route(args.as_user, body)
            print(json.dumps(asdict(result)))
            return 0 if result.status != "rejected" else 1

        data = train(TRAIN)
        MODEL.write_bytes(data)
        if args.command == "train":
            print(f"Candidate SHA-256: {hashlib.sha256(data).hexdigest()}")
            print("The approved digest has not been changed.")
            return 0

        with (OUTPUT / "demo-audit.jsonl").open("w", encoding="utf-8") as audit:
            metrics = evaluate(MODEL, audit)
        report = json.dumps(metrics, indent=2, sort_keys=True)
        (OUTPUT / "metrics.json").write_text(report + "\n", encoding="utf-8")
        print(report)
        return 0 if all(metrics["policy_checks"].values()) else 1
    except ModelRejected as error:
        print(f"Serving disabled: {error}", file=sys.stderr)
    except (OSError, AuditUnavailable):
        print("Storage or audit unavailable. No decision released.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
