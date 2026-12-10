# GitHub-Triggered CI/CD Deployment Tracker

Final project for **IT26210 - System Integration and Architecture**.

A Python project for a GitHub-triggered Jenkins testing pipeline that reports build success or failure to a designated Webex Teams space.

## Current status

**Phase 4: GitHub-triggered Jenkins pipeline.** See [GitHub webhook setup](docs/github-webhook.md) for the active branch, webhook services, and restart instructions. See [Jenkins setup](docs/jenkins-setup.md) for the local dashboard, job configuration, and restart instructions.

**Tracker logic:** The application validates build metadata and previews the plain-text notification that will later be sent to Webex. It includes unit tests for success/failure messages, invalid metadata, and command-line behavior.

The Jenkins pipeline checks out GitHub source, creates a Python environment, runs the unit tests, and publishes test reports. Pushes to `phase-4-github-webhooks` trigger Jenkins through a signed webhook. Actual Webex message delivery is not implemented yet. No deployment to a production server is included in the initial scope.

## Planned workflow

```text
GitHub push
    -> GitHub webhook
    -> Jenkins checks out the commit
    -> Python unit tests run
    -> Python notification script calls the Webex REST API
    -> Webex space receives the build result and link
```

## Prerequisites

- Git
- Python 3.13 with pip and venv support
- A GitHub account with repository access for collaboration

Jenkins is used for pipeline builds. Webex access is needed in a later phase. Neither is needed to run local tracker previews or unit tests.

## Windows PowerShell setup

Clone the repository once:

```powershell
Set-Location "$env:USERPROFILE\Downloads"
git clone https://github.com/jpavena/github-cicd-deployment-tracker.git
Set-Location github-cicd-deployment-tracker
```

If the repository is already cloned, change into its directory instead. Run all remaining commands from the repository root.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app --help
```

These commands use the virtual environment's interpreter directly, so PowerShell script activation is unnecessary.

## Preview a build notification

Run this from the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m app --repository jpavena/github-cicd-deployment-tracker --commit a1b2c3d --build-number 1 --status SUCCESS --build-url http://localhost:8080/job/deployment-tracker/1/
```

Expected output:

```text
LOCAL PREVIEW ONLY - no message was sent.

CI/CD build SUCCESS
Repository: jpavena/github-cicd-deployment-tracker
Commit: a1b2c3d
Build: #1
Build URL: http://localhost:8080/job/deployment-tracker/1/
```

The commit and URL above are illustrative; this command does not contact GitHub or Jenkins. Change `--status SUCCESS` to `--status FAILURE` to preview a failed build. Both valid previews exit with status 0 because formatting succeeded; the command's exit status does not represent the Jenkins test result. Invalid input exits with status 2 and a readable error.

Supported metadata:

- Repository in `owner/name` form.
- A short or full Git SHA-1 commit identifier (7-40 hexadecimal characters).
- A positive integer build number.
- `SUCCESS` or `FAILURE` status (CLI input is case-insensitive).
- An HTTP(S) build URL without embedded credentials or whitespace. HTTP is permitted for a local Jenkins lab.

Other Jenkins results, such as aborted or unstable builds, are outside the current two-status scope. They must be handled explicitly when the pipeline is implemented; unknown values are rejected rather than reported as success.

The core logic lives in `app/build_result.py` and can be reused by the future Webex notification script. It does not make network requests.

## macOS / Linux setup

From the cloned repository root, using Python 3.13:

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m app --help
```

The setup has initially been verified on Windows. Other platforms require verification by the team.

## Tests

Use Python's built-in `unittest` framework. Add test modules named `test_*.py` inside `tests/` as application behavior is implemented.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

On macOS/Linux, use `.venv/bin/python` instead. The suite covers message contents, success versus failure, full commit preservation, invalid repositories and commits, build-number boundaries, URL validation, and CLI output/error behavior. Tests run locally without credentials or external services. Webhook tests use a local ephemeral HTTP port and mock Jenkins; they cover signature validation, branch filtering, restricted paths, and upstream errors. Passing these tests verifies tracker logic, not a functioning Jenkins/Webex integration.

## Project structure

```text
github-cicd-deployment-tracker/
|-- app/
|   |-- __init__.py
|   |-- __main__.py
|   |-- build_result.py
|   `-- webhook_proxy.py
|-- tests/
|   |-- __init__.py
|   |-- test_build_result.py
|   |-- test_cli.py
|   `-- test_webhook_proxy.py
|-- scripts/
|   |-- .gitkeep
|   |-- start-jenkins.ps1
|   |-- start-webhook.ps1
|   `-- sync_webhook.py
|-- docs/
|   |-- jenkins-setup.md
|   `-- github-webhook.md
|-- Jenkinsfile
|-- .env.example
|-- .gitignore
|-- .python-version
|-- requirements-ci.txt
|-- requirements.txt
`-- README.md
```

`scripts/start-jenkins.ps1` restarts the project-local Windows Jenkins installation. `Jenkinsfile` defines the CI stages. The tracker itself uses the standard library; `requirements-ci.txt` adds the XML test reporter for Jenkins. The Webex notification script will be added in a later phase.

## Configuration and credentials

`.env.example` documents the planned `WEBEX_ACCESS_TOKEN` and `WEBEX_ROOM_ID` variables. It contains no credentials and is not automatically loaded. Later integration code will read configuration from the environment; Jenkins will supply the token through its credential store.

Do not commit tokens, local `.env` files, virtual environments, or build reports. The repository ignore rules cover these local files while allowing `.env.example` to be tracked.

## Team workflow

1. Create an issue for a concrete task and assign its owner.
2. Create a feature branch from the latest `main`.
3. Implement the task and run the relevant checks locally.
4. Open a pull request with a short explanation and validation results.
5. Ask another team member to review before merging.

Record actual contributions and blockers as the team works. Team members need collaborator access before pushing their branches.

## Build milestones

- [x] Phase 1: repository, local Python environment, folders, and setup instructions
- [x] Phase 2: application behavior and meaningful unit tests
- [x] Phase 3: Jenkins checkout and test pipeline (build #2: 18 tests passed)
- [x] Phase 4: GitHub webhook triggers (automatic build #5: 31 tests passed)
- [ ] Phase 5: Python Webex notification script
- [ ] Phase 6: success and failure notifications integrated with Jenkins
- [ ] Phase 7: configuration and API error handling
- [ ] Phase 8: end-to-end success, failure, and recovery checks
- [ ] Phase 9: stabilization and fresh-clone setup verification
