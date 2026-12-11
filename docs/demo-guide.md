# Demo and handoff guide

## Before presenting

1. Use branch `phase-4-github-webhooks` and run `git status`; preserve any uncommitted work.
2. If Jenkins is stopped, run `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1`. Wait for `http://localhost:8080` to load.
3. Run `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-webhook.ps1` to start or reuse the configured relay.
4. Run `.\.venv\Scripts\python.exe -m scripts.check_webex --config .jenkins-local/webex-config.json`. This checks local settings without posting; Jenkins has its own saved credentials.
5. Open the repository branch, Jenkins job, and Webex project space. Keep tokens, private configuration files, administrator passwords, and developer token pages out of the presentation.

## Explain the working flow

GitHub push -> signed webhook -> Smee relay -> local Python signature/repository/branch validation -> Jenkins checkout -> Python tests and JUnit reports -> Python sender -> Webex build result.

The tracker integrates these systems and reports CI build outcomes. It does not deploy an application to a production server. A two-minute SCM polling fallback recovers the latest missed revision when the relay is unavailable.

## Show the verified evidence

| Build | Demonstration |
| --- | --- |
| #12 | Relay intentionally stopped; SCM polling recovered the missed commit and sent SUCCESS. |
| #13 | Passing baseline: 69 tests and SUCCESS. |
| #14 | Real temporary failing unit test: 69 passed, 1 failed, JUnit failure report and FAILURE notification. |
| #15 | Temporary test reverted: 69 passed and SUCCESS notification. |

See [end-to-end verification](end-to-end-verification.md) for exact commits and build links. Match the build number, commit, repository, result, and build link in Webex to Jenkins. The failing test is absent from the current branch. Logs are subject to the job's 20-build retention setting; retain appropriate screenshots or exported evidence for your assessment before older runs expire.

## Optional live demonstration

For a quick live success, choose **Build with Parameters**, leave `VERIFY_FAILURE` unchecked, and start the build. This shows Jenkins -> Webex; its cause is a manual start, not a GitHub push.

For the full push demonstration, agree on a small documentation change with the team, commit it to the watched integration branch, and show the GitHub-triggered build and new Webex message. Avoid unnecessary changes to application logic during the presentation.

To demonstrate a controlled pipeline failure, run with `VERIFY_FAILURE` checked. Tests still pass, then a separate stage fails deliberately and sends FAILURE. Immediately rerun with it unchecked to restore SUCCESS. Explain that this differs from Phase 8's genuine failing unit test, whose evidence is already recorded.

## Limits to state accurately

- The PC, Jenkins, and network must stay available. The relay enables immediate webhook delivery; polling provides a fallback.
- Localhost build links work only on the Jenkins PC. A teammate needs their own installation or a separately configured shared server.
- Webex acceptance confirms message creation, not that a person read it. Check the space visually.
- Missing or invalid notification credentials are visible as UNSTABLE on an otherwise successful build; an existing FAILURE stays FAILURE.
- There is no automatic retry for uncertain Webex sends, and polling does not guarantee a build for every intermediate commit.

## Handoff

Send your co-developer [Set up the project on your PC](co-developer-setup.md). The complete implementation is on `phase-4-github-webhooks`; main remains the starter branch until team review and merge. No private credentials or runtime files are included in Git. The nine building phases do not replace any separate written report, video, or submission requirements in the assessment.
