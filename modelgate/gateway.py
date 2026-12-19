"""Single-process policy boundary for local inference. No HTTP or network I/O."""

import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from .features import BadText, extract
from .model import unique_keys
from .release import load_approved

MAX_REQUEST_BYTES = 1024
MAX_PER_MINUTE = 30
MIN_KNOWN_WORDS = 2
MIN_SCORE = 0.80


@dataclass(frozen=True)
class Principal:
    tenant: str
    can_route: bool


# A trusted upstream application would supply the authenticated subject.
# In this offline lab we have a small, static directory and no login system.
DIRECTORY = {
    "atlas-agent": Principal("atlas", True),
    "atlas-viewer": Principal("atlas", False),
    "luna-agent": Principal("luna", True),
}


@dataclass(frozen=True)
class Decision:
    status: str
    queue: str | None = None


class AuditUnavailable(Exception):
    """Fail closed if we cannot record the decision."""


def _parse(body: bytes) -> dict:
    obj = json.loads(body.decode("utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(obj, dict) or set(obj) != {"tenant", "text"}:
        raise ValueError
    if not isinstance(obj["tenant"], str) or not isinstance(obj["text"], str):
        raise ValueError
    return obj


class Gateway:
    def __init__(self, path: Path, audit: TextIO, clock: Callable[[], float] = time.monotonic):
        self._model = load_approved(path)
        self._audit = audit
        self._clock = clock
        self._windows: dict[str, tuple[float, int]] = {}

    def _allowed(self, subject: str) -> bool:
        # Fixed 60-second windows. Only known authorized identities reach this code.
        now = self._clock()
        start, used = self._windows.get(subject, (now, 0))
        if now - start >= 60:
            start, used = now, 0
        if used >= MAX_PER_MINUTE:
            return False
        self._windows[subject] = (start, used + 1)
        return True

    def _finish(self, status: str, reason: str, queue: str | None = None) -> Decision:
        # Only constants and a server timestamp enter the log. Never log the body,
        # subject, tenant, queue, recognized words, model scores or exception text.
        event = {
            "time": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "reason": reason,
        }
        line = json.dumps(event, sort_keys=True) + "\n"
        try:
            if self._audit.write(line) != len(line):
                raise AuditUnavailable
            self._audit.flush()
        except (OSError, ValueError) as error:
            raise AuditUnavailable from error
        return Decision(status, queue)

    def route(self, subject: str, body: bytes) -> Decision:
        actor = DIRECTORY.get(subject)
        if actor is None or not actor.can_route:
            return self._finish("rejected", "permission")
        if not self._allowed(subject):
            return self._finish("rejected", "quota")
        if not isinstance(body, bytes) or len(body) > MAX_REQUEST_BYTES:
            return self._finish("rejected", "size_or_type")
        try:
            ticket = _parse(body)
        except (ValueError, RecursionError):
            return self._finish("rejected", "invalid_json_or_fields")
        if actor.tenant != ticket["tenant"]:
            return self._finish("rejected", "tenant")
        try:
            words = extract(ticket["text"])
        except BadText:
            return self._finish("rejected", "unsupported_text")
        result = self._model.predict(words)
        if result.known_words < MIN_KNOWN_WORDS:
            return self._finish("review", "sparse_evidence")
        if result.score < MIN_SCORE:
            return self._finish("review", "low_score")
        # No client-supplied values appear in either component of the queue.
        queue = f"{actor.tenant}/{result.label}"
        return self._finish("routed", "accepted", queue)
