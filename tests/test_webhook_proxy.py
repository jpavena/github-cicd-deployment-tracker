"""Exercise the HTTP boundary without contacting Jenkins or GitHub."""

import hashlib
import hmac
import http.client
import json
import threading
import unittest
from unittest.mock import patch
import urllib.error

from app.webhook_proxy import (
    JENKINS_WEBHOOK, MAX_BODY_BYTES, WebhookServer, signature_for, targets_branch, verify_signature,
)


class WebhookProxyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.secret = "unit-test-secret"
        cls.server = WebhookServer(("127.0.0.1", 0), cls.secret, "owner/repo", "demo")
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def send(self, payload=None, event="push", path="/github-webhook/", signature=None, method="POST",
             delivery="test-delivery"):
        if payload is None:
            payload = {"repository": {"full_name": "owner/repo"}, "ref": "refs/heads/demo"}
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        if signature is None:
            signature = "sha256=" + hmac.new(self.secret.encode(), body, hashlib.sha256).hexdigest()
        headers = {"X-Hub-Signature-256": signature, "X-GitHub-Event": event, "X-GitHub-Delivery": delivery}
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def test_signed_push_is_forwarded_to_fixed_jenkins_endpoint(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            self.assertEqual(self.send()[0], 200)
        request = forward.call_args.args[0]
        self.assertEqual(request.full_url, JENKINS_WEBHOOK)
        self.assertEqual(request.get_header("X-github-event"), "push")
        self.assertEqual(json.loads(request.data)["ref"], "refs/heads/demo")

    def test_log_records_event_and_delivery_but_not_payload_or_signature(self):
        with patch("app.webhook_proxy.urllib.request.urlopen"), \
                patch("app.webhook_proxy.print", create=True) as log:
            self.assertEqual(self.send(delivery="72d3162e-cc78-11e3-81ab-4c9367dc0958")[0], 200)
        lines = " ".join(str(call.args[0]) for call in log.call_args_list)
        self.assertIn("200 event=push delivery=72d3162e-cc78-11e3-81ab-4c9367dc0958", lines)
        self.assertNotIn("sha256=", lines)
        self.assertNotIn("refs/heads", lines)

    def test_unsafe_header_values_are_not_written_to_the_log(self):
        with patch("app.webhook_proxy.print", create=True) as log:
            self.send(event="push forged=1", delivery="x" * 65, signature="sha256=bad")
        lines = " ".join(str(call.args[0]) for call in log.call_args_list)
        self.assertIn("403 event=- delivery=-", lines)
        self.assertNotIn("forged", lines)

    def test_unsigned_and_invalid_signatures_never_reach_jenkins(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            for signature in ("", "sha256=bad", "sha1=bad"):
                with self.subTest(signature=signature):
                    self.assertEqual(self.send(signature=signature)[0], 403)
            forward.assert_not_called()

    def test_relay_target_without_trailing_slash_is_supported(self):
        with patch("app.webhook_proxy.urllib.request.urlopen"):
            self.assertEqual(self.send(path="/github-webhook")[0], 200)

    def test_signature_from_different_payload_is_rejected(self):
        signature = "sha256=" + hmac.new(self.secret.encode(), b"old payload", hashlib.sha256).hexdigest()
        self.assertEqual(self.send(signature=signature)[0], 403)

    def test_signed_ping_is_acknowledged_without_build(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            self.assertEqual(self.send(event="ping")[0], 200)
            forward.assert_not_called()

    def test_other_repository_is_rejected(self):
        self.assertEqual(self.send(payload={"repository": {"full_name": "other/repo"}})[0], 403)

    def test_other_branches_and_deleted_branches_are_ignored(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            for payload in (
                {"repository": {"full_name": "owner/repo"}, "ref": "refs/heads/main"},
                {"repository": {"full_name": "owner/repo"}, "ref": "refs/heads/demo", "deleted": True},
            ):
                self.assertEqual(self.send(payload=payload)[0], 202)
            forward.assert_not_called()

    def test_other_events_do_not_trigger_builds(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            self.assertEqual(self.send(event="pull_request")[0], 202)
            forward.assert_not_called()

    def test_dashboard_and_other_paths_are_not_forwarded(self):
        with patch("app.webhook_proxy.urllib.request.urlopen") as forward:
            for path in ("/", "/login", "/script", "/github-webhook/?extra=1"):
                with self.subTest(path=path):
                    # These routes reject at the headers; no body is needed to verify routing.
                    self.assertEqual(self.send(path=path, payload=b"")[0], 404)
            self.assertEqual(self.send(method="GET", payload=b"")[0], 404)
            forward.assert_not_called()

    def test_malformed_json_and_wrong_payload_shape_are_rejected(self):
        self.assertEqual(self.send(payload=b"invalid json")[0], 400)
        for payload in ([], {"repository": "owner/repo"}, {}):
            self.assertEqual(self.send(payload=payload)[0], 403)

    def test_oversized_payload_is_rejected_before_forwarding(self):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request("POST", "/github-webhook/", headers={"Content-Length": str(MAX_BODY_BYTES + 1)})
            response = connection.getresponse()
            self.assertEqual(response.status, 413)
            response.read()
        finally:
            connection.close()

    def test_jenkins_unavailable_returns_failure_for_redelivery(self):
        with patch("app.webhook_proxy.urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            self.assertEqual(self.send()[0], 502)

    def test_empty_secret_is_rejected(self):
        with self.assertRaises(ValueError):
            WebhookServer(("127.0.0.1", 0), "", "owner/repo", "demo")

    def test_incomplete_jenkins_response_is_a_gateway_error(self):
        with patch('app.webhook_proxy.urllib.request.urlopen') as forward:
            forward.return_value.__enter__.return_value.read.side_effect = http.client.IncompleteRead(b'private-response')
            status, body = self.send()
        self.assertEqual(status, 502)
        self.assertNotIn(b'private-response', body)

    def test_incomplete_payload_is_rejected_before_forwarding(self):
        import socket
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request('POST', '/github-webhook', body=b'{}', headers={'Content-Length': '10'})
            connection.sock.shutdown(socket.SHUT_WR)
            with patch('app.webhook_proxy.urllib.request.urlopen') as forward:
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
                forward.assert_not_called()
        finally:
            connection.close()


class SignatureHelperTests(unittest.TestCase):
    secret = b"unit-test-secret"
    body = b'{"ref": "refs/heads/main"}'

    def test_signature_matches_github_reference_value(self):
        # Example from GitHub's "Validating webhook deliveries" documentation.
        self.assertEqual(
            signature_for(b"It's a Secret to Everybody", b"Hello, World!"),
            "sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17",
        )

    def test_valid_signature_is_accepted(self):
        self.assertTrue(verify_signature(self.secret, self.body, signature_for(self.secret, self.body)))

    def test_missing_malformed_and_wrong_signatures_are_rejected(self):
        valid = signature_for(self.secret, self.body)
        for supplied in (None, "", valid[len("sha256="):], "sha1=" + valid[len("sha256="):],
                         valid.upper(), valid + "0", signature_for(b"other-secret", self.body),
                         "sha256=\u00e9"):
            with self.subTest(supplied=supplied):
                self.assertFalse(verify_signature(self.secret, self.body, supplied))


class BranchFilterTests(unittest.TestCase):
    def test_push_to_watched_branch_is_targeted(self):
        self.assertTrue(targets_branch("push", {"ref": "refs/heads/main"}, "main"))

    def test_nested_branch_names_must_match_exactly(self):
        self.assertTrue(targets_branch("push", {"ref": "refs/heads/release/v1"}, "release/v1"))
        self.assertFalse(targets_branch("push", {"ref": "refs/heads/release/v1"}, "release"))

    def test_non_targets_are_ignored(self):
        cases = (
            ("pull_request", {"ref": "refs/heads/main"}),
            ("push", {"ref": "refs/heads/feature"}),
            ("push", {"ref": "refs/tags/main"}),
            ("push", {"ref": "refs/heads/main", "deleted": True}),
            ("push", {}),
            ("push", []),
            (None, {"ref": "refs/heads/main"}),
        )
        for event, payload in cases:
            with self.subTest(event=event, payload=payload):
                self.assertFalse(targets_branch(event, payload, "main"))
