"""Validate the local webhook settings before contacting services."""

import re
from urllib.parse import urlsplit

from app.configuration import ConfigurationError, read_settings


def validate_relay_url(value):
    try:
        url = urlsplit(value)
        valid = (isinstance(value, str) and url.scheme == "https" and url.hostname == "smee.io"
                 and url.port in (None, 443) and re.fullmatch(r"/[A-Za-z0-9]+", url.path)
                 and not (url.query or url.fragment or url.username or url.password)
                 and not any(character.isspace() for character in value))
    except (TypeError, ValueError, AttributeError):
        valid = False
    if not valid:
        raise ConfigurationError("Expected a valid HTTPS smee.io channel in the local configuration.")


def load_webhook_settings(path):
    config = read_settings(path)
    repository, branch, secret = (config.get(key) for key in ("repository", "branch", "secret"))
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ConfigurationError("Webhook repository must use the owner/name format.")
    if (not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", branch)
            or ".." in branch or "//" in branch or branch.endswith(("/", ".", ".lock"))
            or any(part.startswith('.') or part.endswith('.lock') for part in branch.split('/'))):
        raise ConfigurationError("Webhook branch must be a valid branch name using letters, numbers, dots, slashes, underscores, or hyphens.")
    if not isinstance(secret, str) or len(secret) < 32 or any(not 33 <= ord(c) <= 126 for c in secret):
        raise ConfigurationError("Webhook secret must contain at least 32 printable ASCII characters without whitespace.")
    if "hook_id" in config and (type(config["hook_id"]) is not int or config["hook_id"] < 1):
        raise ConfigurationError("Webhook hook_id must be a positive integer.")
    if config.get("relay_url") is not None:
        validate_relay_url(config["relay_url"])
    return config
