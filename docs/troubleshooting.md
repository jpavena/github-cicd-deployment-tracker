# Configuration and recovery (Phase 7)

## Check Webex without sending

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m scripts.check_webex --config .jenkins-local/webex-config.json
```

Without `--config`, the command uses `WEBEX_ACCESS_TOKEN` and `WEBEX_ROOM_ID` environment variables. It reads the configured space through Webex and verifies its ID. Exit 0 confirms access; exit 1 reports a sanitized configuration or API error. It never posts a message. This checks local credentials; Jenkins uses its separately stored `webex-bot-token` and `webex-room-id` credentials.

## Configuration behavior

Settings must be UTF-8 JSON objects (a Windows UTF-8 BOM is accepted). Missing files, bad JSON, invalid credential types, and control/non-ASCII characters in credentials produce readable errors without printing file contents. Webhook configuration is validated before contacting services, including repository, branch, signing secret, hook ID, and the Smee channel URL. Use a random signing secret of at least 32 printable ASCII characters, such as `secrets.token_hex(32)`.

Setup writes a temporary file in the same private directory and replaces the destination only after writing completes. If replacement fails, the previous configuration remains intact and temporary files are cleaned up when filesystem permissions allow it. A cleanup failure is reported explicitly. Keep the ignored `.jenkins-local/` directory private. Update Jenkins credentials separately after rotating a bot token.

## API and notification errors

| Symptom | Action |
| --- | --- |
| Invalid or expired token (401) | Regenerate or obtain the correct bot token, rerun local setup, and update Jenkins `webex-bot-token`. |
| Access denied or space inaccessible (403/404) | Confirm the bot is a member of the intended space and the room ID is correct. |
| Bad request (400) | Check the room ID and build metadata. |
| Rate limit (429) | Follow the numeric Retry-After seconds shown when available; retry manually later. |
| Timeout, incomplete response, oversized response, or Webex 5xx | Inspect the space before retrying; message creation may already have happened. |
| Missing Jenkins credential | Add both exact Secret text IDs from the Jenkins integration guide. |
| GitHub CLI unavailable, unauthorized, or timed out | Check `gh` installation/login and network access. Inspect existing repository webhooks before retrying a creation request. |

The client uses a 15-second socket timeout and caps response reads at 1 MiB. It never follows redirects or automatically retries message POSTs. Server response bodies and secrets are not included in errors. An otherwise successful pipeline becomes UNSTABLE when delivery fails; an existing FAILURE remains FAILURE. An interrupted/aborted pipeline is not relabeled as success.

## Missed webhook recovery

The normal route remains GitHub -> Smee -> local gateway -> Jenkins. GitHub reporting HTTP 200 confirms Smee receipt, not local delivery. Jenkins also polls the configured branch every two minutes using `pollSCM('H/2 * * * *')`. When it finds a new revision, it builds and notifies Webex through the same pipeline. No-change polls do not queue builds.

Allow roughly two minutes plus queue/build time while Jenkins and GitHub are available. Polling catches the latest revision, not every intermediate commit. It does not deliver notifications for runs Jenkins never executed, recover an offline computer, or retry uncertain Webex sends. Keep the immediate webhook route running for the demo; polling is the fallback.

Restart services using `scripts/start-jenkins.ps1` and `scripts/start-webhook.ps1`. The webhook startup helper validates settings and can be invoked from outside the repository. Run synchronization directly as `python -m scripts.sync_webhook` from the repository root.

## Verification

The expanded local suite covers malformed settings, atomic-save failures, CLI errors, rate limits, oversized/truncated responses, credential validation, destination checks, and gateway forwarding failures. Live Jenkins and relay-outage checks are recorded here after completion.

References: [Jenkins SCM polling triggers](https://www.jenkins.io/doc/book/pipeline/syntax/#triggers), [Webex API basics](https://developer.webex.com/docs/basics).
