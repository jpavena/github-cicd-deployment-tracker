"""Prepare a Smee channel and configure GitHub without printing signing secrets."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import urllib.request
from urllib.parse import urlsplit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="Prepare the channel without updating GitHub")
    args = parser.parse_args()
    config_path = Path(__file__).resolve().parents[1] / ".jenkins-local/webhook-config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not config.get("relay_url"):
        request = urllib.request.Request("https://smee.io/new", method="HEAD")
        with urllib.request.urlopen(request, timeout=20) as response:
            config["relay_url"] = response.url
    url = urlsplit(config["relay_url"])
    if url.scheme != "https" or url.hostname != "smee.io" or not re.fullmatch(r"/[A-Za-z0-9]+", url.path) or url.query or url.fragment or url.username or url.password:
        raise SystemExit("Expected a valid HTTPS smee.io channel in the local configuration.")
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    if args.prepare:
        print("Webhook relay channel is ready.")
        return
    endpoint = f"repos/{config['repository']}/hooks"
    method = "POST"
    if config.get("hook_id"):
        endpoint += f"/{config['hook_id']}"
        method = "PATCH"
    payload = {
        "active": True,
        "events": ["push"],
        "config": {
            "url": config["relay_url"], "content_type": "json",
            "secret": config["secret"], "insecure_ssl": "0",
        },
    }
    if method == "POST":
        payload["name"] = "web"
    result = subprocess.run(
        ["gh", "api", endpoint, "--method", method, "--input", "-"],
        input=json.dumps(payload), text=True, capture_output=True,
    )
    if result.returncode:
        raise SystemExit("GitHub webhook update failed. Check gh authentication and webhook permissions.")
    config["hook_id"] = json.loads(result.stdout)["id"]
    config["public_url"] = config["relay_url"]
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"GitHub webhook {config['hook_id']} configured for {config['repository']}.")
    print("Relay channel URL saved in .jenkins-local/webhook-config.json.")


if __name__ == "__main__":
    main()
