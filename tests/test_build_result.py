"""Behavior and boundary tests for build notifications."""

from dataclasses import replace
import unittest

from app.build_result import BuildResult


class BuildResultTests(unittest.TestCase):
    def setUp(self):
        self.result = BuildResult(
            repository="jpavena/github-cicd-deployment-tracker",
            commit="a1b2c3d",
            build_number=1,
            status="SUCCESS",
            build_url="http://localhost:8080/job/deployment-tracker/1/",
        )

    def test_success_message_includes_traceable_build_details(self):
        self.assertEqual(
            self.result.format_message(),
            "CI/CD build SUCCESS\n"
            "Repository: jpavena/github-cicd-deployment-tracker\n"
            "Commit: a1b2c3d\n"
            "Build: #1\n"
            "Build URL: http://localhost:8080/job/deployment-tracker/1/",
        )

    def test_failure_is_not_reported_as_success(self):
        message = replace(self.result, status="FAILURE").format_message()
        self.assertIn("CI/CD build FAILURE", message)
        self.assertNotIn("SUCCESS", message)

    def test_full_commit_is_preserved(self):
        commit = "a1b2c3d4" * 5
        self.assertIn(f"Commit: {commit}", replace(self.result, commit=commit).format_message())

    def test_uppercase_commit_is_accepted(self):
        self.assertEqual(replace(self.result, commit="A1B2C3D").commit, "A1B2C3D")

    def test_invalid_repositories_are_rejected(self):
        for repository in ("", "repo", "owner/", "/repo", "owner/repo/extra", "owner/repo\n"):
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                replace(self.result, repository=repository)

    def test_invalid_commits_are_rejected(self):
        for commit in ("", "abc123", "a" * 41, "zzzzzzz", "abc1234\n"):
            with self.subTest(commit=commit), self.assertRaises(ValueError):
                replace(self.result, commit=commit)

    def test_invalid_build_numbers_are_rejected(self):
        for number in (0, -1, 1.5, True, "1"):
            with self.subTest(number=number), self.assertRaises(ValueError):
                replace(self.result, build_number=number)

    def test_unknown_status_never_defaults_to_success(self):
        for status in ("", "success", "PENDING", "ABORTED"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                replace(self.result, status=status)

    def test_http_and_https_build_urls_are_supported(self):
        for url in ("http://localhost:8080/job/tracker/1/", "https://ci.example.com/job/tracker/1/"):
            with self.subTest(url=url):
                self.assertEqual(replace(self.result, build_url=url).build_url, url)

    def test_invalid_build_urls_are_rejected(self):
        for url in ("", "localhost:8080", "https://", "ftp://ci.example.com/1", "https://ci.example.com:bad/", "http://[broken", "https://ci.example.com:99999/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                replace(self.result, build_url=url)

    def test_credentials_are_rejected_in_build_urls(self):
        for url in ("https://user:secret@ci.example.com/1/", "https://token@ci.example.com/1/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                replace(self.result, build_url=url)

    def test_whitespace_is_rejected_in_build_urls(self):
        for url in (" https://ci.example.com/1", "https://ci.example.com/a b", "https://ci.example.com/\n"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                replace(self.result, build_url=url)

    def test_failure_message_includes_all_traceable_build_details(self):
        message = replace(self.result, status="FAILURE", build_number=42).format_message()
        self.assertEqual(
            message,
            "CI/CD build FAILURE\n"
            "Repository: jpavena/github-cicd-deployment-tracker\n"
            "Commit: a1b2c3d\n"
            "Build: #42\n"
            "Build URL: http://localhost:8080/job/deployment-tracker/1/",
        )
