"""Prepare a Smee channel and configure GitHub without printing signing secrets."""

import argparse
import http.client
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

from app.configuration import ConfigurationError, save_settings
from app.webhook_config import load_webhook_settings, validate_relay_url


def call_github(endpoint, method, payload):
    """Send a hook request through the GitHub CLI; the secret travels only on stdin."""
    return subprocess.run(
        ["gh", "api", endpoint, "--method", method, "--input", "-"],
        input=json.dumps(payload), text=True, capture_output=True, timeout=30,
    )


def hook_was_deleted(result):
    return result.returncode != 0 and "(HTTP 404)" in (result.stderr or "")


def sync(config_path, prepare=False):
    config = load_webhook_settings(config_path)
    if not config.get("relay_url"):
        request = urllib.request.Request("https://smee.io/new", method="HEAD")
        with urllib.request.urlopen(request, timeout=20) as response:
            config["relay_url"] = response.url
    validate_relay_url(config["relay_url"])
    save_settings(config_path, config)
    if prepare:
        print("Webhook relay channel is ready.")
        return
    hooks = f"repos/{config['repository']}/hooks"
    payload = {
        "active": True, "events": ["push"],
        "config": {"url": config["relay_url"], "content_type": "json",
                   "secret": config["secret"], "insecure_ssl": "0"},
    }
    result = None
    if config.get("hook_id"):
        result = call_github(f"{hooks}/{config['hook_id']}", "PATCH", payload)
        if hook_was_deleted(result):
            # The saved hook was removed on GitHub; register a replacement instead of
            # failing on every start until someone edits the private configuration.
            print("Saved GitHub webhook no longer exists; creating a replacement.")
            result = None
    if result is None:
        result = call_github(hooks, "POST", {**payload, "name": "web"})
    if result.returncode:
        raise ConfigurationError("GitHub webhook update failed. Check gh authentication and webhook permissions.")
    try:
        hook_id = json.loads(result.stdout)["id"]
        if type(hook_id) is not int or hook_id < 1:
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise ConfigurationError("GitHub returned an invalid hook response. Check repository webhooks before retrying.") from None
    config["hook_id"] = hook_id
    config["public_url"] = config["relay_url"]
    save_settings(config_path, config)
    print(f"GitHub webhook {hook_id} configured for {config['repository']}.")
    print("Relay channel URL saved in .jenkins-local/webhook-config.json.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Prepare the channel without updating GitHub")
    args = parser.parse_args(argv)
    config_path = Path(__file__).resolve().parents[1] / ".jenkins-local/webhook-config.json"
    try:
        sync(config_path, args.prepare)
    except ConfigurationError as error:
        print(f"Webhook setup failed: {error}", file=sys.stderr)
        return 1
    except (OSError, subprocess.TimeoutExpired, http.client.HTTPException):
        print("Webhook setup failed: service or GitHub CLI unavailable. Check network access and gh installation; inspect existing webhooks before retrying.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
