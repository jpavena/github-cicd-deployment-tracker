# GitHub push triggers (Phase 4)

Pushes to `main` trigger Jenkins through GitHub's webhook and the Smee development relay. The Jenkins dashboard remains local. The gateway ignores pushes to other branches; Jenkins and the gateway both watch `main`.

```text
GitHub push -> signed HTTPS webhook -> Smee channel
    -> local Smee client -> Python signature/branch checks
    -> Jenkins GitHub plugin -> checkout -> Python unit tests -> test reports
```

## Configuration

- Repository: `jpavena/github-cicd-deployment-tracker`
- Jenkins job: `github-cicd-deployment-tracker`
- Jenkins SCM branch: `*/main`
- Jenkinsfile triggers: `githubPush()` and `pollSCM('H/2 * * * *')` (fallback)
- GitHub webhook event: `push`; content type: `application/json`; TLS verification: enabled
- Gateway address: `127.0.0.1:8787/github-webhook`
- Jenkins webhook destination: `127.0.0.1:8080/github-webhook/`
- Signing secret, Smee channel URL, and hook ID: `.jenkins-local/webhook-config.json` (ignored by Git)

Jenkins' GitHub plugin receives each accepted push and checks GitHub for a new revision. The GitHub CLI manages the hook using the developer's existing login; no GitHub API token is stored in Jenkins for this public repository.

## Start after a reboot

From the repository root in PowerShell:

```powershell
# Only if Jenkins is stopped:
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-jenkins.ps1

# Once Jenkins has finished starting:
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-webhook.ps1
```

The second command starts or reuses the gateway and Smee client, then configures the existing repository webhook. The same Smee channel is reused across restarts. If the saved hook was deleted on GitHub, the script creates a replacement and saves its new hook ID. It requires GitHub CLI authentication with permission to manage this repository's webhooks. Signing secrets are never printed.

Keep the computer, internet connection, Jenkins, gateway, and Smee client running for immediate webhook builds. Polling remains available when only the relay or gateway is down. Check `.jenkins-local/relay.out.log` for a successful connection and forwarded HTTP responses. Process IDs and logs are stored under `.jenkins-local/`.

## Set up another Windows machine

1. Complete [Jenkins setup](jenkins-setup.md), including the GitHub plugin and Python virtual environment.
2. Install Node.js compatible with `smee-client` 5.0.0 (this machine uses Node 22.12.0) and authenticate GitHub CLI.
3. Install the pinned relay client locally:

   ```powershell
   npm.cmd install --prefix .jenkins-local/relay --save-exact --ignore-scripts --no-audit --no-fund smee-client@5.0.0
   ```

4. Create `.jenkins-local/webhook-config.json` privately with `repository`, `branch`, and a randomly generated `secret`. Do not use a real credential as the signing secret. For example:

   ```powershell
   .\.venv\Scripts\python.exe -c "import json,secrets; from pathlib import Path; p=Path('.jenkins-local/webhook-config.json'); assert not p.exists(), 'Configuration already exists'; p.parent.mkdir(exist_ok=True); p.write_text(json.dumps({'repository':'jpavena/github-cicd-deployment-tracker','branch':'main','secret':secrets.token_hex(32)},indent=2))"
   ```

5. Configure Jenkins SCM to watch `*/main` and enable **GitHub hook trigger for GITScm polling**. A first manual pipeline build also installs the trigger declared in `Jenkinsfile`.
6. Run one manual build after selecting or changing the SCM branch. Jenkins polling uses SCM metadata from the last build; without this initialization it can continue checking the previous branch.
7. Run `scripts/start-webhook.ps1`. It creates a Smee channel if absent and registers the hook, then push a new commit to verify an automatic build.

Use one active relay client per demonstration. If moving an existing setup to another machine, transfer its local configuration privately and stop the old client so it does not continue forwarding the same events. Runtime files and credentials are not cloned from GitHub.

## Validation and limitations

The gateway verifies `X-Hub-Signature-256` with HMAC-SHA256 before accepting a payload, then checks repository and branch. It acknowledges valid pings without building. Unsupported events and branch deletions do not trigger Jenkins. Only the webhook path (with or without its trailing slash) is accepted; other paths return 404. The relay always targets that one local endpoint and exposes no Jenkins dashboard route.

The lab accepts at most 1 MiB per payload and uses Python's standard HTTP server for local development. Smee is a third-party development relay, and anyone who learns the channel URL can observe the events sent there. Keep the channel URL out of public documentation. Signature verification prevents an unsigned injected event from reaching Jenkins; this setup should not relay private production payloads.

Smee's HTTP success response to GitHub confirms relay receipt, not successful Jenkins execution. Verify all three:

1. GitHub **Settings -> Webhooks -> Recent Deliveries** shows the push delivery succeeded.
2. `.jenkins-local/relay.out.log` shows forwarding to the local gateway returned HTTP 200.
3. Jenkins shows **Started by GitHub push**, checks out the pushed commit, and publishes passing test results.

There is no durable local retry queue. Phase 7 adds a two-minute SCM polling fallback: while Jenkins and GitHub are reachable, it detects the latest unbuilt revision even if Smee misses a delivery. Its cause is **Started by an SCM change**, distinct from the normal GitHub push cause. It does not rebuild an unchanged revision every two minutes, guarantee one build per intermediate commit, or retry failed Webex messages. If Jenkins was offline, restore it and allow the next poll, or redeliver the webhook. Repeated deliveries without a new revision do not normally create another build because Jenkins compares revisions.

For troubleshooting, inspect `.jenkins-local/relay.err.log`, `.jenkins-local/webhook.err.log`, the GitHub delivery history, and Jenkins' Git polling log. Each line in `.jenkins-local/webhook.out.log` has the form `Webhook request: 200 event=push delivery=<GUID>`; search GitHub's **Recent Deliveries** for that GUID to match a gateway response with a specific delivery. The final route uses Smee because the attempted free tunnels encountered rate limits and rotating hostnames.

## Verified automatic build

On 11 December 2026 (Asia/Manila), pushing commit `a35be18f8aa1b8fcaa390834c17dd95711001d2d` to `phase-4-github-webhooks` automatically started Jenkins build **#5**. Jenkins recorded **Started by GitHub push by jpavena**, checked out that exact commit, and finished with **SUCCESS**: 31 tests, 0 failures, and 0 skipped. GitHub's push delivery and the relay's local forwarding both returned HTTP 200.

- [Local build #5](http://localhost:8080/job/github-cicd-deployment-tracker/5/)
- [Published test results](http://localhost:8080/job/github-cicd-deployment-tracker/5/testReport/)

Build #4 was the manual branch initialization; build #5 is the automatic-trigger evidence. These links require the local Jenkins installation to be running and its authenticated login.

## References

- [Jenkins GitHub plugin](https://plugins.jenkins.io/github/)
- [GitHub webhook signature validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [Official Smee client](https://github.com/probot/smee-client)
