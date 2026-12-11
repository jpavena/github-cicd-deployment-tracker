# Set up the project on your PC (Windows)

Start here if you are joining the project. This guide uses PowerShell and Python 3.13, matching the tested Windows environment.

**Clone branch `phase-4-github-webhooks`.** Despite its name, it contains the completed phases. `main` still contains the starter project. These instructions remain on that branch until the team reviews and merges it.

## Choose what you need

| Goal | Complete |
| --- | --- |
| Edit Python code, run tests, preview a notification | Sections 1–4 |
| Test your own Webex bot locally | Also section 5 |
| Run a complete Jenkins demonstration on your PC | Also sections 6–8 |

This project is a command-line notifier and CI pipeline. There is no standalone web frontend, database, `npm start`, or Python web server. Jenkins supplies the build dashboard at `http://localhost:8080` when installed.

## 1. Install the development tools

- [Git for Windows](https://git-scm.com/downloads/win).
- [Python for Windows](https://www.python.org/downloads/windows/): install Python **3.13** with pip and venv. Make Python available on PATH, then reopen PowerShell. The project was tested with 3.13; newer versions are not yet verified here.
- An editor, such as VS Code, is optional.

Check:

```powershell
git --version
python --version
python -m pip --version
```

`python --version` should report 3.13.x. If several versions are installed, use `py -3.13 -m venv .venv` in section 3. For Jenkins, `python` itself must resolve to Python 3.13 because the Jenkinsfile invokes that command.

The repository is public, so cloning does not require write access. Accept the repository owner's collaborator invitation before pushing work. Webhook administration needs additional repository permissions; cloning alone does not grant them.

## 2. Clone the implementation branch

```powershell
Set-Location "$env:USERPROFILE\Downloads"
git clone --branch phase-4-github-webhooks https://github.com/jpavena/github-cicd-deployment-tracker.git
Set-Location github-cicd-deployment-tracker
git branch --show-current
```

Expected branch: `phase-4-github-webhooks`.

If you already cloned it, enter that folder and run `git status` first. Commit or otherwise preserve your edits before switching branches. Then:

```powershell
git fetch origin
git switch phase-4-github-webhooks
git pull --ff-only origin phase-4-github-webhooks
```

Run the remaining commands from the repository root. Do not clone into an existing nonempty folder.

## 3. Create your own Python environment

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Expected result: **69 tests pass**. The application uses Python's standard library, so `requirements.txt` currently installs no application packages. Some tests open a local temporary HTTP port, but they do not contact GitHub, Jenkins, or Webex.

These commands invoke the virtual environment directly; activating it and changing your system execution policy are unnecessary. In VS Code, select `.venv\Scripts\python.exe` as the interpreter.

## 4. Preview a notification without credentials

```powershell
.\.venv\Scripts\python.exe -m scripts.notify_webex --repository jpavena/github-cicd-deployment-tracker --commit a1b2c3d --build-number 1 --status SUCCESS --build-url http://localhost:8080/job/github-cicd-deployment-tracker/1/ --dry-run
```

Expected first line: `LOCAL PREVIEW ONLY - no message was sent.` The metadata is illustrative; no Jenkins build is created. Change SUCCESS to FAILURE to preview that format.

To reproduce Jenkins' XML test reporting locally:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.\.venv\Scripts\python.exe -m xmlrunner discover -s tests -o reports -v
.\.venv\Scripts\python.exe -m pip check
```

Expected: 69 passing tests, XML files under `reports/`, and no broken package requirements. You can now develop locally without installing Jenkins or configuring Webex.

## 5. Optional: configure Webex on your PC

1. Create your own bot in [Webex My Apps](https://developer.webex.com/my-apps), or obtain the team's bot token through an agreed private channel. Do not regenerate the team's bot token without coordinating; that would invalidate the running Jenkins credential.
2. In the **Webex Messaging app**, create a development space, such as **IT26210 Dev Notifications**, and add the bot using its `...@webex.bot` username. A bot must join the space before it appears in setup.
3. Run:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.configure_webex
   ```

4. Paste the bot access token at the hidden prompt and press Enter. No visible text while pasting is normal. Select your space number and answer `y` to save.
5. Verify access without posting:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.check_webex --config .jenkins-local/webex-config.json
   ```

Expected: `Webex credentials and destination verified. No message was sent.` The ignored JSON file stores both the token and room ID locally. `.env.example` is reference documentation only; copying it to `.env` does not load settings automatically.

For a real send, follow [Webex setup](webex-setup.md) and use metadata from an actual build. The Webex bot ID is different from the destination room ID. Never put a token in a command-line argument, commit, chat, or screenshot.

## 6. Optional: install your own local Jenkins

A fresh clone does **not** contain Java, `jenkins.war`, Jenkins plugins, an administrator account, or the original PC's runtime. `start-jenkins.ps1` is a launcher for an already prepared portable installation; it does not download Jenkins.

Prepare this layout inside your clone:

```text
.jenkins-local/
|-- jenkins.war
|-- java/
|   `-- <extracted JDK directory>/bin/java.exe
`-- home/                  # created by Jenkins on first start
```

1. Download a **Windows JDK 21 ZIP** matching your PC's architecture from [Eclipse Temurin](https://adoptium.net/temurin/releases/?version=21). Extract it under `.jenkins-local/java/`, including its full directory contents. The launcher searches recursively for `java.exe`.
2. Download the **Jenkins LTS WAR** from [Jenkins downloads](https://www.jenkins.io/download/) and save it as `.jenkins-local/jenkins.war`. This project's verified installation is Jenkins **2.580.3** with Java **21**. If choosing a different release, check its [Java support requirements](https://www.jenkins.io/doc/book/platform-information/support-policy-java/) and verify its published checksum.
3. Make sure `git` and `python` work in the same PowerShell window, and port 8080 is available. From the repository root:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1
   ```

4. Open `http://localhost:8080`. The first-run unlock password is in `.jenkins-local/home/secrets/initialAdminPassword`; view it privately. Complete the setup wizard and create **your own administrator account**. The `local-admin` account mentioned in the existing-machine guide is not created automatically on your PC.
5. Install suggested plugins, then ensure these are installed: **Pipeline**, **Git**, **JUnit**, **Pipeline Stage View**, **GitHub**, **Credentials Binding**, and **Plain Credentials**. Restart Jenkins if requested.
6. Set the Jenkins URL under its system configuration to `http://localhost:8080/` for this lab.
7. Under **Manage Jenkins > Credentials > System > Global credentials**, add two **Secret text** entries:

   | Credential ID | Value |
   | --- | --- |
   | `webex-bot-token` | `WEBEX_ACCESS_TOKEN` from your private Webex setup file |
   | `webex-room-id` | `WEBEX_ROOM_ID` from that file |

   View the JSON privately in your editor and copy only the values into Jenkins. Jenkins does not automatically read this file. Use your own development space to avoid confusing the team's demo messages.

8. Create a **Pipeline** job named `github-cicd-deployment-tracker` with:

   | Setting | Value |
   | --- | --- |
   | Definition | Pipeline script from SCM |
   | SCM | Git |
   | Repository URL | `https://github.com/jpavena/github-cicd-deployment-tracker.git` |
   | Branch specifier | `*/phase-4-github-webhooks` |
   | Script path | `Jenkinsfile` |

9. Save and choose **Build Now**. After the first run, use **Build with Parameters**, keeping `VERIFY_FAILURE` unchecked. Expect 69 passing tests and a SUCCESS notification. Check Console Output if the result is UNSTABLE; that usually means notification delivery needs attention.

The first run installs the Jenkinsfile's webhook and two-minute SCM polling triggers. Polling can detect later commits without a relay. Job build numbers start afresh on your PC; they will differ from this repository's recorded evidence.

Jenkins starts in the background and is not installed as a Windows service by this method. Run the launcher again after reboot. Do not run two Jenkins instances on port 8080. This setup follows the [official WAR installation workflow](https://www.jenkins.io/doc/book/installing/war-file/).

## 7. Optional: enable immediate GitHub webhook builds

For normal co-development, you can push a feature branch for review and let the existing team Jenkins build the integration branch. You do not need to administer a second webhook.

For a separate full demonstration, install [Node.js](https://nodejs.org/en/download) and [GitHub CLI](https://cli.github.com/). The tested relay uses Node 22.12.0 and `smee-client` 5.0.0. Run `gh auth login`, then follow [GitHub webhook setup — another Windows machine](github-webhook.md#set-up-another-windows-machine) to install the relay and generate your own webhook settings.

Coordinate with the repository owner first: adding a hook affects the shared repository and requires webhook-management permission. Use your own Smee channel, signing secret, and hook ID. Do not copy the original PC's `.jenkins-local` directory or hook ID into a parallel installation; the synchronization script would update the existing hook. Both Jenkins installations may otherwise send messages for the same shared-branch push.

If you cannot manage webhooks, keep the two-minute polling trigger or ask the repository owner to configure a separate hook. Pushes on a personal feature branch do not trigger the team's job, which watches `phase-4-github-webhooks`. A fork or different branch requires coordinated changes to Jenkins SCM, `TRACKER_REPOSITORY` in Jenkinsfile, and webhook repository/branch settings.

## 8. Collaborate and restart safely

Start your work from the current implementation branch:

```powershell
git switch phase-4-github-webhooks
git pull --ff-only origin phase-4-github-webhooks
git switch -c feature/your-change
# Edit files, then run the 69-test suite.
git add <specific-files-you-changed>
git commit -m "Describe the change"
git push -u origin feature/your-change
```

Replace the angle-bracket placeholder before running `git add`. Open a pull request targeting **phase-4-github-webhooks** until the project is merged into main. Do not force-push shared branches. Jenkins currently builds the integration branch, not every PR automatically.

After a reboot, start your existing Jenkins, wait for its dashboard, then run the webhook launcher only if you set up the relay:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-webhook.ps1
```

Your `.venv`, `.jenkins-local`, `.env`, and `reports` remain local and ignored. Do not copy virtual environments between PCs. `http://localhost:8080` always means the PC opening the link; a build link from another PC will not open that other machine's Jenkins.

## Common first-run problems

| Problem | Fix |
| --- | --- |
| `No module named app` or missing scripts | Check `git branch --show-current` and run commands from the repository root. |
| `python` opens Microsoft Store or is not found | Install/configure Python 3.13 on PATH and reopen PowerShell; check `Get-Command python`. |
| `.venv` missing | Run section 3 on your own PC. |
| `No module named xmlrunner` | Install `requirements-ci.txt` using the same venv interpreter. |
| No Webex spaces found | Add the bot to your Messaging space, then rerun setup. |
| Jenkins says credential not found | Add both exact credential IDs from section 6. |
| Portable Jenkins not installed | Download the WAR and extract Java into the required layout first. |
| Port 8080 is already in use | Check whether your Jenkins is already running; do not launch another instance. |
| Push does not start a build | Check the watched branch, wait for SCM polling, then inspect relay logs if using webhooks. |

See [Troubleshooting](troubleshooting.md) for API failures and [Demo guide](demo-guide.md) for the presentation sequence.

## Validation scope

Phase 9 verified a separate fresh GitHub clone on the original Windows PC, with a newly created venv and no copied Webex credentials or Jenkins runtime. Local tests, dry-run output, CI dependency installation, XML test reports, and `pip check` passed. The existing full Jenkins/Webex integration was verified separately. A second physical PC, its firewall, and its fresh Jenkins account/plugin installation still need to be checked by the co-developer.
