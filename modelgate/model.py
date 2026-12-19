"""Train a count model and evaluate multinomial Naive Bayes with Laplace smoothing."""

import json
import math
import re
from collections import Counter
from dataclasses import dataclass

from .features import extract

LABELS = ("access", "billing", "delivery")


def train(samples: dict[str, tuple[str, ...]]) -> bytes:
    classes = {}
    for label, tickets in samples.items():
        words = Counter(word for text in tickets for word in extract(text))
        classes[label] = {"documents": len(tickets), "counts": dict(words)}
    payload = {"version": 1, "classes": classes}
    # Canonical, integer-only data. Reproducible across platforms and hash seeds.
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("ascii")


def unique_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _positive_count(value: object) -> bool:
    return type(value) is int and 1 <= value <= 1_000_000


@dataclass(frozen=True)
class Prediction:
    label: str
    score: float
    known_words: int


class Classifier:
    """Construct only after the release digest has been verified."""

    def __init__(self, data: bytes):
        payload = json.loads(data.decode("ascii"), object_pairs_hook=unique_keys)
        if not isinstance(payload, dict) or set(payload) != {"version", "classes"}:
            raise ValueError("Unknown schema")
        if type(payload["version"]) is not int or payload["version"] != 1:
            raise ValueError("Unsupported model version")
        classes = payload["classes"]
        if not isinstance(classes, dict) or set(classes) != set(LABELS):
            raise ValueError("Unexpected classes")

        self.vocabulary: set[str] = set()
        for row in classes.values():
            if not isinstance(row, dict) or set(row) != {"documents", "counts"}:
                raise ValueError("Unexpected class fields")
            counts = row["counts"]
            if not _positive_count(row["documents"]) or not isinstance(counts, dict) or not counts:
                raise ValueError("Invalid training statistics")
            for word, count in counts.items():
                if not re.fullmatch("[a-z]{2,24}", word) or not _positive_count(count):
                    raise ValueError("Invalid token statistics")
            self.vocabulary.update(counts)

        total = sum(row["documents"] for row in classes.values())
        self.priors = {name: math.log(row["documents"] / total) for name, row in classes.items()}
        self.counts = {name: row["counts"] for name, row in classes.items()}
        self.denominators = {
            name: sum(counts.values()) + len(self.vocabulary)
            for name, counts in self.counts.items()
        }

    def predict(self, words: tuple[str, ...]) -> Prediction:
        known = [word for word in words if word in self.vocabulary]
        scores = {}
        for label in LABELS:
            counts = self.counts[label]
            denominator = self.denominators[label]
            scores[label] = self.priors[label] + sum(
                math.log((counts.get(word, 0) + 1) / denominator) for word in known
            )
        best = max(scores, key=scores.get)
        # Shift by the best log score before exponentiating for numerical stability.
        score = 1 / sum(math.exp(value - scores[best]) for value in scores.values())
        return Prediction(best, score, len(set(known)))
