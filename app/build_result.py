"""Validate build metadata and prepare a plain-text notification."""

from dataclasses import dataclass
import re
from urllib.parse import urlsplit


@dataclass(frozen=True)
class BuildResult:
    repository: str
    commit: str
    build_number: int
    status: str
    build_url: str

    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository):
            raise ValueError("Repository must use the owner/name format.")
        if not re.fullmatch(r"[0-9a-fA-F]{7,40}", self.commit):
            raise ValueError("Commit must contain 7 to 40 hexadecimal characters.")
        if type(self.build_number) is not int or self.build_number < 1:
            raise ValueError("Build number must be a positive integer.")
        if self.status not in {"SUCCESS", "FAILURE"}:
            raise ValueError("Status must be SUCCESS or FAILURE.")
        self._validate_build_url()

    @property
    def is_success(self):
        return self.status == "SUCCESS"

    def to_dict(self):
        return {
            "repository": self.repository,
            "commit": self.commit,
            "build_number": self.build_number,
            "status": self.status,
            "build_url": self.build_url,
            "is_success": self.is_success,
        }

    def _validate_build_url(self):
        try:
            url = urlsplit(self.build_url)
            valid = (
                url.scheme in {"http", "https"}
                and bool(url.hostname)
                and url.username is None
                and url.password is None
                and not any(character.isspace() for character in self.build_url)
            )
            # Accessing port also rejects malformed or out-of-range port numbers.
            url.port
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Build URL must be an HTTP(S) URL without credentials or whitespace.")

    def format_message(self):
        """Return text that can later be sent through the Webex messages API."""
        return "\n".join(
            (
                f"CI/CD build {self.status}",
                f"Repository: {self.repository}",
                f"Commit: {self.commit}",
                f"Build: #{self.build_number}",
                f"Build URL: {self.build_url}",
            )
        )
