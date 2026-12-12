"""Verify the Webex API contract and sanitized failures without live messages."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.webex import MAX_RESPONSE_BYTES, WebexClient, WebexError, load_credentials
from scripts.check_webex import main as check_main
from scripts.notify_webex import main


class WebexClientTests(unittest.TestCase):
    def setUp(self):
        self.connection_patch = patch("app.webex.http.client.HTTPSConnection")
        self.connection_type = self.connection_patch.start()
        self.addCleanup(self.connection_patch.stop)
        self.connection = self.connection_type.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"id":"message-123"}'
        self.client = WebexClient("test-token")

    def test_message_uses_https_bearer_auth_and_json_room_and_text(self):
        self.assertEqual(self.client.send_message("room-123", "Build SUCCESS\nCommit: abc1234"), "message-123")
        self.connection_type.assert_called_once_with("webexapis.com", timeout=15)
        args, kwargs = self.connection.request.call_args
        self.assertEqual(args, ("POST", "/v1/messages"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(json.loads(kwargs["body"]), {"roomId": "room-123", "text": "Build SUCCESS\nCommit: abc1234"})
        self.connection.close.assert_called_once()

    def test_unicode_message_round_trips(self):
        self.client.send_message("room", "Build completed ✓")
        self.assertEqual(json.loads(self.connection.request.call_args.kwargs["body"])["text"], "Build completed ✓")

    def test_non_ascii_and_control_character_credentials_fail_before_network(self):
        for token in ('secret\x00', 'secret\x7f', 'token🙂'):
            with self.subTest(token=token), self.assertRaises(WebexError) as error:
                WebexClient(token)
            self.assertNotIn(token, str(error.exception))
        self.connection_type.assert_not_called()

    def test_oversized_response_is_bounded_and_does_not_claim_success(self):
        self.response.read.return_value = b'x' * (MAX_RESPONSE_BYTES + 1)
        with self.assertRaisesRegex(WebexError, 'size limit'):
            self.client.send_message('room', 'text')
        self.response.read.assert_called_once_with(MAX_RESPONSE_BYTES + 1)

    def test_rate_limit_reports_numeric_retry_after_without_retrying_post(self):
        self.response.status = 429
        self.response.getheader.return_value = '60'
        with self.assertRaisesRegex(WebexError, '60 seconds'):
            self.client.send_message('room', 'text')
        self.connection.request.assert_called_once()

    def test_untrusted_retry_after_is_not_echoed(self):
        self.response.status = 429
        self.response.getheader.return_value = 'private-server-response test-token'
        with self.assertRaises(WebexError) as error:
            self.client.send_message('room', 'text')
        self.assertNotIn('private-server-response', str(error.exception))

    def test_destination_check_is_read_only_and_checks_exact_room(self):
        self.response.read.return_value = b'{"id":"room/123"}'
        self.client.check_destination('room/123')
        self.assertEqual(self.connection.request.call_args.args, ('GET', '/v1/rooms/room%2F123'))
        self.response.read.return_value = b'{"id":"different-room"}'
        with self.assertRaises(WebexError):
            self.client.check_destination('room/123')

    def test_truncated_response_is_uncertain_and_not_retried(self):
        from http.client import IncompleteRead
        self.response.read.side_effect = IncompleteRead(b'private-response')
        with self.assertRaisesRegex(WebexError, 'Delivery may be uncertain'):
            self.client.send_message('room', 'text')
        self.connection.request.assert_called_once()

    def test_room_listing_uses_get_and_validates_items(self):
        self.response.read.return_value = b'{"items":[{"id":"r1","title":"Project"}]}'
        self.assertEqual(self.client.list_rooms(), [{"id": "r1", "title": "Project"}])
        self.assertEqual(self.connection.request.call_args.args, ("GET", "/v1/rooms?max=100"))

    def test_bad_room_lists_are_rejected(self):
        for data in ({}, {"items": {}}, {"items": ["bad"]}, {"items": [{"id": "r"}]}):
            with self.subTest(data=data), self.assertRaises(WebexError):
                self.response.read.return_value = json.dumps(data).encode()
                self.client.list_rooms()

    def test_error_statuses_do_not_leak_tokens_or_response_bodies(self):
        self.response.read.return_value = b'{"detail":"private-server-response test-token"}'
        for status in (301, 400, 401, 403, 404, 429, 500):
            with self.subTest(status=status):
                self.response.status = status
                with self.assertRaises(WebexError) as error:
                    self.client.send_message("room", "text")
                self.assertNotIn("test-token", str(error.exception))
                self.assertNotIn("private-server-response", str(error.exception))
        self.assertEqual(self.connection.request.call_count, 7)  # No redirects or retries.

    def test_timeout_is_reported_as_uncertain_delivery_without_retry(self):
        self.connection.request.side_effect = TimeoutError("private test-token")
        with self.assertRaisesRegex(WebexError, "Delivery may be uncertain") as error:
            self.client.send_message("room", "text")
        self.assertNotIn("test-token", str(error.exception))
        self.connection.request.assert_called_once()
        self.connection.close.assert_called_once()

    def test_invalid_success_responses_do_not_claim_delivery(self):
        for raw in (b"not json", b"[]", b"{}", b'{"id":""}'):
            with self.subTest(raw=raw), self.assertRaises(WebexError):
                self.response.read.return_value = raw
                self.client.send_message("room", "text")

    def test_missing_values_are_rejected_before_network_access(self):
        for token in (None, "", " \n", "abc\ndef"):
            with self.subTest(token=token), self.assertRaises(WebexError):
                WebexClient(token)
        for room, text in (("", "text"), ("room", ""), ("bad\nroom", "text")):
            with self.subTest(room=room, text=text), self.assertRaises(WebexError):
                self.client.send_message(room, text)
        self.connection_type.assert_not_called()


class WebexConfigurationTests(unittest.TestCase):
    def test_environment_credentials(self):
        with patch.dict("os.environ", {"WEBEX_ACCESS_TOKEN": "token", "WEBEX_ROOM_ID": "room"}, clear=True):
            self.assertEqual(load_credentials(), ("token", "room"))

    def test_missing_environment_does_not_expose_other_values(self):
        with patch.dict("os.environ", {"WEBEX_ACCESS_TOKEN": "hidden-token"}, clear=True):
            with self.assertRaises(WebexError) as error:
                load_credentials()
            self.assertNotIn("hidden-token", str(error.exception))

    def test_explicit_config_is_read_without_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"WEBEX_ACCESS_TOKEN": "file-token", "WEBEX_ROOM_ID": "file-room"}))
            with patch.dict("os.environ", {"WEBEX_ACCESS_TOKEN": "other", "WEBEX_ROOM_ID": "other"}):
                self.assertEqual(load_credentials(path), ("file-token", "file-room"))

    def test_invalid_config_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            for content in ("invalid-json", "[]", "{}"):
                path.write_text(content)
                with self.subTest(content=content), self.assertRaises(WebexError):
                    load_credentials(path)


class NotificationCliTests(unittest.TestCase):
    def test_check_cli_uses_credentials_without_sending_a_message(self):
        with patch('scripts.check_webex.load_credentials', return_value=('token', 'room')), \
             patch('scripts.check_webex.WebexClient') as client, redirect_stdout(io.StringIO()):
            self.assertEqual(check_main([]), 0)
        client.return_value.check_destination.assert_called_once_with('room')
        client.return_value.send_message.assert_not_called()

    def test_check_cli_reports_failure_without_success_output(self):
        output, errors = io.StringIO(), io.StringIO()
        with patch('scripts.check_webex.load_credentials', side_effect=WebexError('Missing settings')), \
             redirect_stdout(output), redirect_stderr(errors):
            self.assertEqual(check_main([]), 1)
        self.assertEqual(output.getvalue(), '')
        self.assertIn('Missing settings', errors.getvalue())

    def arguments(self):
        return ["--repository", "owner/repo", "--commit", "abc1234", "--build-number", "5",
                "--status", "FAILURE", "--build-url", "http://localhost:8080/job/test/5/"]

    def test_dry_run_does_not_load_credentials_or_send(self):
        with patch("scripts.notify_webex.load_credentials") as credentials, patch("scripts.notify_webex.WebexClient") as client:
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(self.arguments() + ["--dry-run"]), 0)
            self.assertIn("no message was sent", output.getvalue())
            self.assertIn("CI/CD build FAILURE", output.getvalue())
            credentials.assert_not_called()
            client.assert_not_called()

    def test_send_uses_validated_build_result(self):
        with patch("scripts.notify_webex.load_credentials", return_value=("token", "room")), patch("scripts.notify_webex.WebexClient") as client:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(self.arguments()), 0)
            room, text = client.return_value.send_message.call_args.args
            self.assertEqual(room, "room")
            self.assertIn("CI/CD build FAILURE", text)
            self.assertIn("Commit: abc1234", text)

    def test_delivery_error_returns_failure_and_never_prints_success(self):
        output, errors = io.StringIO(), io.StringIO()
        with patch("scripts.notify_webex.load_credentials", side_effect=WebexError("Missing configuration")):
            with redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(self.arguments()), 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("Missing configuration", errors.getvalue())

    def test_invalid_metadata_does_not_send(self):
        with patch("scripts.notify_webex.WebexClient") as client, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                main(self.arguments() + ["--build-number", "0"])
            self.assertEqual(error.exception.code, 2)
            client.assert_not_called()

    def test_send_success_status_formats_complete_notification(self):
        args = ["--repository", "owner/repo", "--commit", "abc1234", "--build-number", "7",
                "--status", "SUCCESS", "--build-url", "http://localhost:8080/job/test/7/"]
        with patch("scripts.notify_webex.load_credentials", return_value=("token", "room")), \
             patch("scripts.notify_webex.WebexClient") as client, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(args), 0)
        room, text = client.return_value.send_message.call_args.args
        self.assertEqual(room, "room")
        self.assertIn("CI/CD build SUCCESS", text)
        self.assertIn("Build: #7", text)
        self.assertIn("Webex confirmed", output.getvalue())

    def test_send_webex_api_error_returns_failure_without_success_message(self):
        output, errors = io.StringIO(), io.StringIO()
        with patch("scripts.notify_webex.load_credentials", return_value=("token", "room")), \
             patch("scripts.notify_webex.WebexClient") as client:
            client.return_value.send_message.side_effect = WebexError("Webex service is unavailable.")
            with redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(self.arguments()), 1)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("Notification failed: Webex service is unavailable.", errors.getvalue())
