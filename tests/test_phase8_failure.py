"""Temporary Phase 8 end-to-end failure probe; reverted after verification."""

import unittest


class Phase8FailureProbe(unittest.TestCase):
    def test_intentional_failure_reaches_jenkins_and_webex(self):
        self.fail("Intentional Phase 8 test failure: verify JUnit reporting and Webex FAILURE delivery.")
