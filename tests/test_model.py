import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modelgate.data import REVIEW, TEST, TRAIN
from modelgate.features import MAX_CHARS, MAX_WORDS, BadText, extract
from modelgate.model import Classifier, train
from modelgate.release import (
    APPROVED_SHA256,
    MAX_MODEL_BYTES,
    ModelRejected,
    load_approved,
)


class TrainingTests(unittest.TestCase):
    def test_training_is_repeatable_and_matches_release(self):
        data = train(TRAIN)
        self.assertEqual(data, train(dict(reversed(list(TRAIN.items())))))
        self.assertEqual(hashlib.sha256(data).hexdigest(), APPROVED_SHA256)

    def test_training_and_evaluation_examples_do_not_overlap(self):
        training = {row.lower() for rows in TRAIN.values() for row in rows}
        evaluation = {row.lower() for rows in TEST.values() for row in rows}
        self.assertFalse(training.intersection(evaluation | {row.lower() for row in REVIEW}))

    def test_learned_counts_and_unknown_input(self):
        model = Classifier(train(TRAIN))
        self.assertEqual(model.counts["billing"]["invoice"], 3)
        self.assertEqual(model.predict(extract("payment receipt")).label, "billing")
        unknown = model.predict(("unseen",))
        self.assertEqual(unknown.known_words, 0)
        self.assertAlmostEqual(unknown.score, 1 / 3)

    def test_reject_unsupported_version_bad_counts_and_extra_fields(self):
        for value in (True, 0, -1, 0.1, "1", 1_000_001):
            with self.subTest(value=value), self.assertRaises(ValueError):
                payload = json.loads(train(TRAIN))
                payload["classes"]["billing"]["counts"]["invoice"] = value
                Classifier(json.dumps(payload).encode())
        for field in ("version", "extra"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                payload = json.loads(train(TRAIN))
                payload[field] = 2
                Classifier(json.dumps(payload).encode())

    def test_contact_and_id_chunks_do_not_enter_features(self):
        text = "Payment receipt demo@example.invalid ID001 https://unit.invalid 123-456 www.unit.invalid"
        self.assertEqual(extract(text), ("payment", "receipt"))

    def test_text_limits(self):
        extract("a" * MAX_CHARS)
        extract(" ".join(["word"] * MAX_WORDS))
        for value in ("", " ", "new\nline", "a" * (MAX_CHARS + 1), "x " * (MAX_WORDS + 1)):
            with self.subTest(value=value), self.assertRaises(BadText):
                extract(value)


class ReleaseTests(unittest.TestCase):
    def test_missing_model_stops_startup(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ModelRejected):
            load_approved(Path(tmp) / "missing.json")

    def test_change_even_to_valid_json_fails_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            path.write_bytes(train(TRAIN) + b" ")
            with patch("modelgate.release.Classifier") as parser:
                with self.assertRaisesRegex(ModelRejected, "digest"):
                    load_approved(path)
                parser.assert_not_called()

    def test_oversized_model_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.json"
            path.write_bytes(b" " * (MAX_MODEL_BYTES + 1))
            with self.assertRaisesRegex(ModelRejected, "byte limit"):
                load_approved(path)
