"""Verify relayed GitHub webhooks before forwarding them to local Jenkins."""

import argparse
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import urllib.error
import urllib.request
import sys

from app.configuration import ConfigurationError
from app.webhook_config import load_webhook_settings


JENKINS_WEBHOOK = "http://127.0.0.1:8080/github-webhook/"
MAX_BODY_BYTES = 1024 * 1024
LOG_SAFE_VALUE = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def log_safe(value):
    """Return a header value only if it is short and cannot inject log lines."""
    return value if isinstance(value, str) and LOG_SAFE_VALUE.fullmatch(value) else "-"


def signature_for(secret, body):
    """Return the GitHub-style ``sha256=`` HMAC signature for a payload."""
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def verify_signature(secret, body, supplied):
    """Check an ``X-Hub-Signature-256`` header value in constant time."""
    if not isinstance(supplied, str) or not supplied.startswith("sha256="):
        return False
    return hmac.compare_digest(signature_for(secret, body).encode("ascii"), supplied.encode("utf-8"))


def targets_branch(event, payload, branch):
    """Return True only for a push that updates (not deletes) the watched branch."""
    return (event == "push" and isinstance(payload, dict) and not payload.get("deleted")
            and payload.get("ref") == f"refs/heads/{branch}")


class WebhookServer(ThreadingHTTPServer):
    def __init__(self, address, secret, repository, branch):
        if not secret:
            raise ValueError("A webhook secret is required.")
        self.secret = secret.encode("utf-8")
        self.repository = repository
        self.branch = branch
        super().__init__(address, WebhookHandler)


class WebhookHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def respond(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.respond(404, "Not found")

    def do_POST(self):
        if self.path not in {"/github-webhook", "/github-webhook/"}:
            self.respond(404, "Not found")
            return
        if self.headers.get("Transfer-Encoding"):
            self.respond(400, "Content-Length is required")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.respond(400, "Invalid Content-Length")
            return
        if not 0 < size <= MAX_BODY_BYTES:
            self.respond(413, "Payload must be between 1 byte and 1 MiB")
            return
        try:
            body = self.rfile.read(size)
        except (TimeoutError, OSError):
            self.respond(408, "Payload read timed out")
            return
        if len(body) != size:
            self.respond(400, "Incomplete payload")
            return
        if not verify_signature(self.server.secret, body, self.headers.get("X-Hub-Signature-256")):
            self.respond(403, "Invalid webhook signature")
            return
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            self.respond(400, "Invalid JSON")
            return
        repository = payload.get("repository") if isinstance(payload, dict) else None
        if not isinstance(repository, dict) or repository.get("full_name") != self.server.repository:
            self.respond(403, "Unexpected repository")
            return
        event = self.headers.get("X-GitHub-Event")
        if event == "ping":
            self.respond(200, "Webhook signature and repository verified")
            return
        if not targets_branch(event, payload, self.server.branch):
            self.respond(202, "Event does not target the configured branch")
            return
        headers = {
            "Content-Type": "application/json",
            "X-GitHub-Event": "push",
            "X-GitHub-Delivery": self.headers.get("X-GitHub-Delivery", ""),
            "X-Hub-Signature-256": self.headers.get("X-Hub-Signature-256"),
        }
        request = urllib.request.Request(JENKINS_WEBHOOK, data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                response.read(4096)
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
            self.respond(502, "Jenkins webhook could not be reached; redeliver after recovery")
            return
        self.respond(200, "Push event forwarded to Jenkins")

    def log_request(self, code="-", size="-"):
        # The event type and delivery ID are not secret and match GitHub's Recent Deliveries
        # list. Request bodies, signatures, and all other headers stay out of the logs.
        headers = getattr(self, "headers", None)
        event = log_safe(headers.get("X-GitHub-Event")) if headers else "-"
        delivery = log_safe(headers.get("X-GitHub-Delivery")) if headers else "-"
        print(f"Webhook request: {int(code) if isinstance(code, int) else code} "
              f"event={event} delivery={delivery}", flush=True)

    def log_message(self, format_string, *args):
        # Only protocol errors reach here; their messages can echo request data.
        print(f"Webhook request: {int(args[0]) if args and isinstance(args[0], int) else 'error'}", flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        config = load_webhook_settings(args.config)
        with WebhookServer(
            ("127.0.0.1", 8787), config["secret"], config["repository"], config["branch"]
        ) as server:
            print("Webhook gateway listening on 127.0.0.1:8787", flush=True)
            server.serve_forever()
    except ConfigurationError as error:
        print(f"Webhook setup failed: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("Webhook server failed. Check whether local port 8787 is already in use.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
