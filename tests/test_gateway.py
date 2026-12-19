import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modelgate.data import TRAIN
from modelgate.evaluate import evaluate, request
from modelgate.gateway import (
    MAX_PER_MINUTE,
    MAX_REQUEST_BYTES,
    AuditUnavailable,
    Decision,
    Gateway,
)
from modelgate.model import train


class GatewayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "model.json"
        self.path.write_bytes(train(TRAIN))
        self.audit = io.StringIO()
        self.now = 0.0
        self.service = Gateway(self.path, self.audit, clock=lambda: self.now)
        self.valid = request("Please send my payment receipt")

    def test_tenant_scoped_destinations(self):
        for subject, tenant in (("luna-agent", "luna"), ("atlas-agent", "atlas")):
            for text, label in [
                ("payment receipt", "billing"),
                ("password reset code", "access"),
                ("shipment address", "delivery"),
            ]:
                with self.subTest(subject=subject, label=label):
                    result = self.service.route(subject, request(text, tenant))
                    self.assertEqual(result, Decision("routed", f"{tenant}/{label}"))

    def test_denied_actors_never_reach_inference(self):
        with patch("modelgate.model.Classifier.predict") as predict:
            for actor in ("unknown", "atlas-viewer", "luna-agent"):
                self.assertEqual(self.service.route(actor, self.valid), Decision("rejected"))
            predict.assert_not_called()

    def test_reject_malformed_requests_before_inference(self):
        bodies = [
            b"",
            b"\xff",
            b"[]",
            b'{"tenant":"atlas"}',
            b'{"tenant":"atlas","text":1}',
            b'{"tenant":"atlas","text":"password","text":"reset"}',
            b'{"tenant":"atlas","text":"password","scope":"route"}',
            request(""),
            request(" \t"),
            request("a" * 241),
            request("bad\nline"),
            request("\u2603"),
            b" " * (MAX_REQUEST_BYTES + 1),
        ]
        with patch("modelgate.model.Classifier.predict") as predict:
            for body in bodies:
                with self.subTest(body=body):
                    self.assertEqual(self.service.route("atlas-agent", body), Decision("rejected"))
            predict.assert_not_called()

    def test_request_size_boundary(self):
        body = self.valid.ljust(MAX_REQUEST_BYTES)
        self.assertEqual(self.service.route("atlas-agent", body).status, "routed")
        self.assertEqual(self.service.route("atlas-agent", body + b" ").status, "rejected")

    def test_sparse_and_ambiguous_requests_get_no_queue(self):
        for text in ("unfamiliar", "invoice invoice invoice", "My account and my invoice"):
            self.assertEqual(self.service.route("atlas-agent", request(text)), Decision("review"))

    def test_only_allowlisted_audit_fields_leave_gateway(self):
        self.service.route("atlas-agent", request("payment receipt person@example.invalid ID993"))
        self.service.route("private-subject", self.valid)
        events = [json.loads(row) for row in self.audit.getvalue().splitlines()]
        self.assertEqual(len(events), 2)
        for event in events:
            self.assertEqual(set(event), {"time", "status", "reason"})
        for token in ("atlas", "billing", "person", "ID993", "payment", "private-subject"):
            self.assertNotIn(token, self.audit.getvalue())

    def test_closed_audit_prevents_result(self):
        self.audit.close()
        with self.assertRaises(AuditUnavailable):
            self.service.route("atlas-agent", self.valid)

    def test_short_write_prevents_result(self):
        with patch.object(self.audit, "write", return_value=0), self.assertRaises(AuditUnavailable):
            self.service.route("atlas-agent", self.valid)

    def test_quota_is_per_principal_and_resets_at_sixty_seconds(self):
        for _ in range(MAX_PER_MINUTE):
            self.assertEqual(self.service.route("atlas-agent", self.valid).status, "routed")
        self.now = 59.99
        self.assertEqual(self.service.route("atlas-agent", self.valid), Decision("rejected"))
        other = request("payment receipt", "luna")
        self.assertEqual(self.service.route("luna-agent", other).queue, "luna/billing")
        self.now = 60.0
        self.assertEqual(self.service.route("atlas-agent", self.valid).queue, "atlas/billing")

    def test_demo_metrics_and_policy_checks(self):
        metrics = evaluate(self.path, self.audit)
        scope = metrics["in_scope"]
        self.assertEqual(scope["correct_routes"], 11)
        self.assertEqual(scope["coverage"], 0.6111)
        self.assertEqual(scope["accuracy_when_routed"], 1.0)
        self.assertEqual(scope["rejected"], 0)
        self.assertEqual(metrics["ambiguous_or_unrelated"], {"total": 6, "reviewed": 6})
        self.assertEqual(len(metrics["policy_checks"]), 8)
        self.assertTrue(all(metrics["policy_checks"].values()))
