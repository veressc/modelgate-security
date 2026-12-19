"""Exercise the actual gateway, not an unrestricted classifier shortcut."""

import json
from pathlib import Path
from typing import TextIO

from .data import REVIEW, TEST, TRAIN
from .gateway import (
    MAX_PER_MINUTE,
    MAX_REQUEST_BYTES,
    MIN_KNOWN_WORDS,
    MIN_SCORE,
    Decision,
    Gateway,
)
from .release import APPROVED_SHA256


def request(text: str, tenant: str = "atlas") -> bytes:
    return json.dumps({"tenant": tenant, "text": text}).encode("utf-8")


def policy_checks(path: Path, audit: TextIO) -> dict[str, bool]:
    service = Gateway(path, audit, clock=lambda: 0.0)
    valid = request("Please send my payment receipt")
    deny = Decision("rejected")
    checks = {
        "unknown_identity": service.route("unregistered", valid) == deny,
        "role_denied": service.route("atlas-viewer", valid) == deny,
        "other_tenant_denied": service.route("luna-agent", valid) == deny,
        "oversized_body": service.route("atlas-agent", b" " * (MAX_REQUEST_BYTES + 1)) == deny,
        "extra_field": service.route(
            "atlas-agent", b'{"tenant":"atlas","text":"payment receipt","role":"agent"}'
        )
        == deny,
        "contact_only_review": service.route(
            "atlas-agent", request("sample@example.invalid 123456")
        )
        == Decision("review"),
        "tenant_queue": service.route(
            "luna-agent", request("Please send my payment receipt", "luna")
        )
        == Decision("routed", "luna/billing"),
    }
    # Exercise the quota in an isolated window without waiting a minute.
    limited = Gateway(path, audit, clock=lambda: 0.0)
    for _ in range(MAX_PER_MINUTE):
        limited.route("atlas-agent", valid)
    checks["quota"] = limited.route("atlas-agent", valid) == deny
    return checks


def evaluate(path: Path, audit: TextIO) -> dict:
    service = Gateway(path, audit)
    total = sum(len(texts) for texts in TEST.values())
    routed = correct = reviewed = 0
    for label, texts in TEST.items():
        for text in texts:
            decision = service.route("atlas-agent", request(text))
            routed += decision.status == "routed"
            reviewed += decision.status == "review"
            correct += decision.queue == f"atlas/{label}"
    ambiguous_reviewed = sum(
        service.route("atlas-agent", request(text)).status == "review" for text in REVIEW
    )
    return {
        "approved_sha256": APPROVED_SHA256,
        "training_examples": sum(len(texts) for texts in TRAIN.values()),
        "min_distinct_known_words": MIN_KNOWN_WORDS,
        "min_score": MIN_SCORE,
        "in_scope": {
            "total": total,
            "routed": routed,
            "reviewed": reviewed,
            "rejected": total - routed - reviewed,
            "correct_routes": correct,
            "coverage": round(routed / total, 4),
            "accuracy_when_routed": round(correct / routed, 4) if routed else None,
        },
        "ambiguous_or_unrelated": {"total": len(REVIEW), "reviewed": ambiguous_reviewed},
        "policy_checks": policy_checks(path, audit),
    }
