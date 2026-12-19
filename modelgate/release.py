"""The digest is part of the trusted code release, outside the writable model."""

import hashlib
import hmac
from pathlib import Path

from .model import Classifier

APPROVED_SHA256 = "8cc5d1248f635a85913193a52cdb5f6e5408c7c81460baa70423a75a413f3d57"
MAX_MODEL_BYTES = 64 * 1024


class ModelRejected(Exception):
    """No model may serve when release validation fails."""


def load_approved(path: Path) -> Classifier:
    try:
        with path.open("rb") as source:
            data = source.read(MAX_MODEL_BYTES + 1)
        if len(data) > MAX_MODEL_BYTES:
            raise ModelRejected("Model exceeds the byte limit.")
        digest = hashlib.sha256(data).hexdigest()
        if not hmac.compare_digest(digest, APPROVED_SHA256):
            raise ModelRejected("Unapproved model digest.")
        # Parse the exact same bytes. Do not reopen a path after checking it.
        return Classifier(data)
    except (OSError, ValueError, RecursionError) as error:
        raise ModelRejected("Model unavailable or malformed.") from error
