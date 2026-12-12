"""Check the local preview interface and its error behavior."""

from contextlib import redirect_stderr, redirect_stdout
import io
import unittest

from app.__main__ import main


class PreviewCliTests(unittest.TestCase):
    def arguments(self, status="SUCCESS", build_number="1"):
        return [
            "--repository", "jpavena/github-cicd-deployment-tracker",
            "--commit", "a1b2c3d",
            "--build-number", build_number,
            "--status", status,
            "--build-url", "http://localhost:8080/job/tracker/1/",
        ]

    def test_preview_clearly_states_that_nothing_was_sent(self):
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(self.arguments())
        self.assertEqual(exit_code, 0)
        self.assertIn("LOCAL PREVIEW ONLY - no message was sent.", output.getvalue())
        self.assertIn("CI/CD build SUCCESS", output.getvalue())

    def test_lowercase_failure_is_normalized(self):
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(self.arguments(status="failure"))
        self.assertEqual(exit_code, 0)
        self.assertIn("CI/CD build FAILURE", output.getvalue())

    def test_missing_arguments_exit_with_usage_error(self):
        errors = io.StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
            main([])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("required", errors.getvalue())

    def test_invalid_build_number_is_reported_without_traceback(self):
        errors = io.StringIO()
        with redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
            main(self.arguments(build_number="0"))
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("positive integer", errors.getvalue())
        self.assertNotIn("Traceback", errors.getvalue())

    def test_noninteger_build_number_is_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            main(self.arguments(build_number="abc"))
        self.assertEqual(raised.exception.code, 2)

    def test_unknown_status_is_rejected(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            main(self.arguments(status="UNKNOWN"))
        self.assertEqual(raised.exception.code, 2)

    def test_lowercase_success_is_normalized(self):
        output = io.StringIO()
        with redirect_stdout(output):
            exit_code = main(self.arguments(status="success"))
        self.assertEqual(exit_code, 0)
        self.assertIn("CI/CD build SUCCESS", output.getvalue())
        self.assertIn("LOCAL PREVIEW ONLY - no message was sent.", output.getvalue())
