# Webex notifications (Phase 5)

Phase 5 is complete. On December 11, 2026 (Asia/Manila), the standalone Python sender successfully posted a notification for Jenkins build #7 (SUCCESS, commit `dbacde1c20730d15d87be1bc7182b02810933c7c`) to the configured project space. Webex returned a successful response containing a message ID, and the CLI exited with code 0. The build record reports 47 tests passed. The user also confirmed the message was visible in the Webex app. Automatic Jenkins notifications are implemented in Phase 6; see [Jenkins Webex integration](jenkins-webex.md).

## Create the bot and space

1. Sign in to [Webex My Apps](https://developer.webex.com/my-apps) and create a **Bot**.
2. Suggested display name: **CI/CD Deployment Tracker**. Choose an available bot username, such as `jpavena-cicd-tracker`, and describe it as a Jenkins build notification bot for IT26210.
3. Save the generated bot access token privately. Do not paste it into chat, source code, screenshots, or a Git commit. The bot ID and bot email are not the access token.
4. In Webex Messaging, create a space named **IT26210 Build Notifications** and add the bot using its `@webex.bot` email address. Add team members only as needed.

The bot must be a member of the destination space. Signing in to the Webex Meetings app alone does not supply API credentials or guarantee that Messaging is enabled. If no Messaging/Spaces option is available, check that the account has Webex Messaging access before proceeding.

## Private local setup

From PowerShell:

```powershell
cd "$env:USERPROFILE\Downloads\github-cicd-deployment-tracker"
.\.venv\Scripts\python.exe -m scripts.configure_webex
```

Paste the bot token at the hidden prompt, choose the project space from the numbered list, and confirm saving. Setup queries up to 100 accessible spaces and stores the token and room ID in `.jenkins-local/webex-config.json`, which is ignored by Git. No message is sent during setup. The local JSON file is plaintext: do not share it, record it, or force-add it to Git. Jenkins uses its own credential store; see [Jenkins Webex integration](jenkins-webex.md).

If the bot's space is absent, confirm it was added to that space and rerun setup. No accessible spaces usually means the bot has not joined any space. A 401 response means the token is invalid or expired. Personal developer tokens may work for a quick test but expire after 12 hours; a dedicated bot is preferable for this notification identity.

## Preview without sending

```powershell
.\.venv\Scripts\python.exe -m scripts.notify_webex --repository jpavena/github-cicd-deployment-tracker --commit a35be18 --build-number 5 --status SUCCESS --build-url http://localhost:8080/job/github-cicd-deployment-tracker/5/ --dry-run
```

Dry runs do not load credentials or contact Webex. The sample refers to the project's verified Phase 4 build #5; use actual build metadata for subsequent sends.

## Send one live notification

After configuration, removing `--dry-run` and adding the private configuration path sends a real message:

```powershell
.\.venv\Scripts\python.exe -m scripts.notify_webex --config .jenkins-local/webex-config.json --repository jpavena/github-cicd-deployment-tracker --commit a35be18 --build-number 5 --status SUCCESS --build-url http://localhost:8080/job/github-cicd-deployment-tracker/5/
```

Expected result: the command reports that Webex created the notification, and the selected space displays the build status, repository, commit, number, and URL. The localhost build URL works only on the computer running Jenkins; it is not a team-accessible public dashboard.

Without `--config`, the sender reads `WEBEX_ACCESS_TOKEN` and `WEBEX_ROOM_ID` from environment variables. `.env.example` is documentation only and is not loaded automatically. Credentials cannot be passed directly as command-line arguments. An explicit config file is used as-is and is not overridden by environment variables.

The sender POSTs plain text and `roomId` to `https://webexapis.com/v1/messages` over verified HTTPS with a Bearer token. It requires a successful HTTP response containing a message ID before reporting success. It uses a 15-second request timeout and displays sanitized errors for invalid tokens, inaccessible spaces, rate limits, and network failures. It does not follow redirects or automatically retry POST requests: after an uncertain timeout, inspect the space before retrying to avoid duplicate messages.

Exit codes: `0` for a successful send or preview, `1` for configuration/delivery errors, and `2` for invalid command-line arguments or build metadata. A valid notification describing a failed Jenkins build still exits `0` when its delivery succeeds.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Webex tests mock the HTTPS connection. They verify request fields, failure statuses, malformed responses, missing credentials, timeout behavior, and the sender CLI. They never send live messages. Passing the tests does not prove the account or space is configured.

## References

- [Webex bot accounts](https://developer.webex.com/messaging/docs/bots)
- [Webex Messages API](https://developer.webex.com/messaging/docs/api/v1/messages)
- [Personal access token lifetime](https://developer.webex.com/messaging/docs/getting-your-personal-access-token)
