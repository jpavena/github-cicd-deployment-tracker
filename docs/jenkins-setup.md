# Jenkins pipeline setup (Phase 3)

The pipeline loads `Jenkinsfile` from GitHub, checks out that branch into a clean workspace, creates a Python virtual environment, installs CI dependencies, runs the unit tests, and publishes JUnit XML test results. Phase 3 was verified with a manually started Jenkins build. Phase 4 now adds automatic push triggers; see [GitHub webhook setup](github-webhook.md). Phase 6 adds automatic Webex delivery; see [Jenkins Webex integration](jenkins-webex.md).

## Prerequisites

- Jenkins LTS with a supported Java runtime. The project-local installation uses Jenkins 2.580.3 and Java 21.
- Git and Python 3.13 available on the build machine's PATH. On Windows the pipeline uses `python`; on Linux/macOS it uses `python3`.
- The Pipeline, Git, JUnit, and Pipeline Stage View, and GitHub plugins and their dependencies.
- Credentials Binding and Plain Credentials plugins for the Webex Secret text credentials.
- Outbound access to GitHub, PyPI, and `webexapis.com`.

The Windows lab runs one build at a time on Jenkins' built-in node. It is bound to `127.0.0.1:8080` and requires login. This is a local, single-machine assessment setup; a shared installation should use a separate build agent. The Phase 4 gateway forwards signed webhook deliveries to Jenkins without exposing the dashboard.

## This machine's portable installation

Runtime files, Jenkins home, logs, and credentials are under the checkout's ignored `.jenkins-local/` directory. They are not in GitHub and must not be added to commits.

- Dashboard: http://localhost:8080/
- Job name: `github-cicd-deployment-tracker`
- Local administrator username: `local-admin`
- Generated local login details: `.jenkins-local/admin-credentials.json` (open privately; do not share or record it).
- Jenkins home: `.jenkins-local/home/`

When Jenkins is stopped, start it from PowerShell in the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1
```

The script starts the existing installation in the background without changing the system Java installation. Jenkins is not installed as a Windows service and must be restarted after a reboot. For shutdown, use Jenkins' authenticated shutdown controls after active builds finish.

## Reproduce on another machine

For a complete Windows walkthrough, including Java/WAR placement and your own first-run administrator account, follow [Co-developer setup](co-developer-setup.md#6-optional-install-your-own-local-jenkins). The runtime and credentials described above belong only to the original PC and are not downloaded by Git.

1. Install a Java version supported by the selected Jenkins release and download Jenkins from its official site.
2. Run Jenkins and finish its initial setup wizard with a private administrator account.
3. Install the plugins listed above.
4. Ensure the Jenkins build process can run Git and Python 3.13; a Windows service may have a different PATH from your own terminal.
5. Create a **Pipeline** job named `github-cicd-deployment-tracker`.
6. Choose **Pipeline script from SCM**, then **Git**.
7. Set the repository URL to `https://github.com/jpavena/github-cicd-deployment-tracker.git`. Public read-only checkout needs no GitHub credential.
8. Set the branch specifier to `*/main` and the script path to `Jenkinsfile`.
9. Configure the two Webex credentials described in [Jenkins Webex integration](jenkins-webex.md).
10. Save the job and choose **Build Now** (or **Build with Parameters** with `VERIFY_FAILURE` unchecked).

The completed project is on `main`. Use `*/main` for Jenkins and `main` in the local webhook configuration. Run one manual build after changing the watched branch so Jenkins initializes its SCM metadata.

## Validate a build

Open the build's console and test results. Confirm that:

1. Checkout identifies the expected GitHub commit.
2. Environment creation and dependency installation finish successfully.
3. All unit tests pass and Jenkins shows their test cases.
4. The final build result is **SUCCESS**.

Test reports are published even if the test command fails. A failing test returns a nonzero exit status and fails the pipeline. Empty or missing reports are not accepted as a successful test run. Each build starts with a clean workspace so old reports cannot make a later run appear successful.

To run the CI test command locally:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.\.venv\Scripts\python.exe -m xmlrunner discover -s tests -o reports -v
```

Ordinary local development can still use `python -m unittest discover -s tests -v` without the XML reporter. `requirements-ci.txt` adds the report generator for Jenkins. Generated reports and `.venv` are ignored by Git.

## Verified result

On 10 December 2026 (Asia/Manila), Jenkins build **#2** completed with **SUCCESS**: 18 tests passed, 0 failed, and 0 skipped. It checked out commit `5d39859cceb2a7173d84ac87ef09fc0ce3969cea` from `phase-3-jenkins-pipeline`.

- [Local build #2](http://localhost:8080/job/github-cicd-deployment-tracker/2/)
- [Published test results](http://localhost:8080/job/github-cicd-deployment-tracker/2/testReport/)

These links work on the machine running Jenkins and require its local login.

The first build stopped before testing because Jenkins inherited temporary `GIT_CONFIG_*` command overrides from the shell that launched it. The launcher now removes those temporary overrides from the Jenkins process environment and restores the parent shell's values afterward. Restarting Jenkins with the corrected launcher resolved checkout, and build #2 verified the complete pipeline. This was a setup failure, not an intentionally failing application test.

## References

- [Jenkins WAR installation](https://www.jenkins.io/doc/book/installing/war-file/)
- [Jenkins Java support policy](https://www.jenkins.io/doc/book/platform-information/support-policy-java/)
- [Declarative Pipeline syntax](https://www.jenkins.io/doc/book/pipeline/syntax/)
- [Jenkins JUnit report step](https://www.jenkins.io/doc/pipeline/steps/junit/)
- [Python unittest XML reporting](https://pypi.org/project/unittest-xml-reporting/)
