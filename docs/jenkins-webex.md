# Jenkins Webex integration (Phase 6)

The pipeline sends one Webex notification after a SUCCESS or FAILURE result using the existing Python sender. The payload contains the repository, actual checked-out commit, Jenkins build number, result, and build URL. Notifications happen automatically even when a build is started manually. GitHub pushes to the configured branch continue to trigger builds through the Phase 4 webhook, with a two-minute SCM polling fallback added in Phase 7.

## Jenkins credentials

In **Manage Jenkins > Credentials > System > Global credentials**, add two **Secret text** entries:

| ID | Secret |
| --- | --- |
| `webex-bot-token` | The current Webex bot access token |
| `webex-room-id` | The ID of the project space the bot has joined |

On this machine, the values were copied privately from the ignored `.jenkins-local/webex-config.json` into Jenkins' credential store. For another installation, use the private setup procedure in [Webex setup](webex-setup.md) to identify the destination. Do not put either value in the Jenkinsfile, command arguments, Git, or screenshots. Update the `webex-bot-token` entry if the bot token is regenerated.

The pipeline requires Credentials Binding and Plain Credentials plugins. `withCredentials` supplies `WEBEX_ACCESS_TOKEN` and `WEBEX_ROOM_ID` only inside the notification block. The sender reads these variables directly; credentials are not interpolated into a shell command. Jenkins masks the bound values in its log. Use only trusted pipeline code and build jobs on this local node.

## Normal builds

Leave **VERIFY_FAILURE** unchecked. The job checks out source, creates its Python environment, installs CI dependencies, runs tests, publishes JUnit reports, then calls `python -m scripts.notify_webex` (`python3` on Unix). The notifier uses the system Python and standard library so a dependency-install or virtual-environment failure after checkout can still be reported.

The console must contain `Webex confirmed that the build notification was created.` to confirm that the API accepted the message. Check the Webex space for the matching build number. The localhost build URL opens only on the computer running Jenkins.

## Deliberate failure check

1. In Jenkins, choose **Build with Parameters**.
2. Check **VERIFY_FAILURE** and start the build.
3. Unit tests run normally. A separate verification stage then deliberately fails the pipeline.
4. Confirm the build is FAILURE and Webex receives the matching FAILURE message.
5. Run another build with **VERIFY_FAILURE** unchecked and confirm SUCCESS.

The parameter defaults to false, including normal GitHub-triggered builds. It tests notification handling for a real pipeline failure; it does not claim that an application unit test failed. Full failing-test and recovery scenarios belong to Phase 8.

## Failure behavior and limits

- The post-build block runs after stages, including failed stages. The checked-out commit is recorded only after checkout succeeds.
- If checkout fails before the sender and commit are available, the console reports that notification is unavailable. Agent outages or Jenkinsfile parse errors can also prevent delivery.
- ABORTED, UNSTABLE, and other unsupported results are explicitly skipped. They are never relabeled as SUCCESS.
- A notification failure changes an otherwise successful build to UNSTABLE; an existing FAILURE stays FAILURE. The console identifies the notification problem separately.
- No automatic delivery retries are made. After a timeout, check the space before retrying to avoid duplicate messages.
- Python, Jenkins, and outbound Webex access must be available. The webhook relay enables immediate triggers; SCM polling recovers the latest missed revision. Restart the local services after reboot as described in the setup guides.

## Verification

Verified on December 11, 2026 (Asia/Manila), using commit `30d58fd8952ed2457553f31a03614b7aa8944d84`:

| Build | Trigger | Result | Tests | Webex API result |
| --- | --- | --- | --- | --- |
| [#8](http://localhost:8080/job/github-cicd-deployment-tracker/8/) | GitHub push | SUCCESS | 47 passed | Notification created |
| [#9](http://localhost:8080/job/github-cicd-deployment-tracker/9/) | Manual, VERIFY_FAILURE=true | FAILURE (intentional verification stage) | 47 passed | Notification created |

Jenkins validated the Declarative Pipeline syntax. Both build logs confirmed credential masking, contained no saved Webex secret values, and reported successful message creation. The user visually confirmed all three Phase 6 messages: #8 SUCCESS, #9 intentional FAILURE, and #10 recovery SUCCESS. Phase 5's standalone message was also visually confirmed by the user. Private verification records are stored under the ignored `.jenkins-local/` directory.

## References

- [Jenkins Declarative Pipeline post conditions](https://www.jenkins.io/doc/book/pipeline/syntax/#post)
- [Jenkins Credentials Binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/)
- [Jenkins catchError behavior](https://www.jenkins.io/doc/pipeline/steps/workflow-basic-steps/#catcherror-catch-error-and-set-build-result-to-failure)
