# End-to-end verification (Phase 8)

Verified on December 11, 2026 (Asia/Manila) using the real GitHub repository, local Jenkins job, and configured Webex project space.

## Results

| Jenkins build | Result | Tests passed | Tests failed | Commit | Webex notification |
| --- | --- | --- | --- | --- | --- |
| [13](http://localhost:8080/job/github-cicd-deployment-tracker/13/) | SUCCESS | 69 | 0 | `4e45718` | Accepted |
| [14](http://localhost:8080/job/github-cicd-deployment-tracker/14/) | FAILURE | 69 | 1 | `add5586` | Accepted |
| [15](http://localhost:8080/job/github-cicd-deployment-tracker/15/) | SUCCESS | 69 | 0 | `cdbf4f9` | Accepted |

All three builds recorded **Started by GitHub push by jpavena**, checked out the matching commit, published JUnit reports, and logged exactly one Webex API acceptance. Their logs contained no saved Webex credential values. `VERIFY_FAILURE` remained false throughout this exercise.

Build #13 is the verified passing baseline. Build #14 added one explicitly labeled temporary failing unittest, `test_phase8_failure.Phase8FailureProbe.test_intentional_failure_reaches_jenkins_and_webex`. Jenkins published its failure message and ended FAILURE; this tested the actual test-command failure path, independently of the optional Phase 6 verification stage.

Commit `cdbf4f9b86fc02e3cd847fce8cb1500856ee9a19` reverted only that temporary test. Its source tree exactly matched the passing baseline before the evidence documentation was added. Build #15 then ran the original 69 tests, all passed, and automatically posted SUCCESS. The failing test is absent from the final branch; its deliberate failure and revert remain visible in Git history.

GitHub reported HTTP 200 for both the failure and recovery push deliveries, without redelivery. No manual build was needed. Read-only private evidence is stored in `.jenkins-local/phase8-build-13.json`, `phase8-build-14.json`, and `phase8-build-15.json` (ignored by Git).

## Review the evidence

- Open the linked Jenkins builds and their **Test Result** and **Console Output** pages. The links require this machine's Jenkins installation and login.
- In Webex **IT26210 Build Notifications.**, inspect the FAILURE message for #14 followed by SUCCESS for #15. Confirm each repository, commit, build number, and local build link matches the table.
- Webex API acceptance is verified by the sender requiring a successful response with a message ID. Visual confirmation of these Phase 8 messages remains a user check; API acceptance does not establish that a person read them.

## Scope

Phase 8 verifies a working build, a real unit-test failure, and recovery across GitHub -> Jenkins -> Webex. Phase 7 separately verified error handling and polling recovery during a stopped relay. Fresh-clone setup, final documentation review, and demo preparation remain Phase 9. Keep the local services running during demonstrations.

## Final main-branch handoff

On December 11, 2026 (Asia/Manila), [PR #1](https://github.com/jpavena/github-cicd-deployment-tracker/pull/1) merged the completed project into `main` at commit `929566bce58d0297007eb083cae3a523cc3aa4af`. Jenkins SCM was changed to `*/main`; the local webhook branch filter was changed to `main` and the gateway restarted. Manual initialization [build #20](http://localhost:8080/job/github-cicd-deployment-tracker/20/) passed all 69 tests and Webex accepted its SUCCESS notification. The implementation branch is retained as historical evidence. Use [the co-developer guide](co-developer-setup.md) to clone and run main.

## Known limitations

- **Two-status notification scope:** Only `SUCCESS` and `FAILURE` Jenkins build results trigger Webex notifications; `ABORTED` and `UNSTABLE` builds are intentionally skipped and logged in the Jenkins console.
- **Local Jenkins build URLs:** Build links reported to Webex use `http://localhost:8080/...`, which are only accessible on the machine hosting Jenkins unless exposed via a shared server.
- **No production deployment:** The pipeline runs automated unit tests and reports build status; deploying artifacts to a production server is outside the current scope.
