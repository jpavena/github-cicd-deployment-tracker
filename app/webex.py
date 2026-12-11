"""Small Webex REST client for listing spaces and sending build notifications."""

import http.client
import json
import os
from urllib.parse import quote

from app.configuration import ConfigurationError, read_settings


MAX_RESPONSE_BYTES = 1024 * 1024


class WebexError(Exception):
    """An actionable error safe to display without response bodies or credentials."""


def require_value(value, name):
    if not isinstance(value, str) or not value.strip() or any(not 33 <= ord(char) <= 126 for char in value.strip()):
        raise WebexError(f"{name} must be nonempty printable ASCII without whitespace.")
    return value.strip()


def load_credentials(config_path=None):
    if config_path is None:
        values = os.environ
    else:
        try:
            values = read_settings(config_path)
        except ConfigurationError as error:
            raise WebexError(f"{error} Run python -m scripts.configure_webex.") from None
    token = require_value(values.get("WEBEX_ACCESS_TOKEN"), "WEBEX_ACCESS_TOKEN")
    room_id = require_value(values.get("WEBEX_ROOM_ID"), "WEBEX_ROOM_ID")
    return token, room_id


class WebexClient:
    def __init__(self, token, timeout=15):
        self.token = require_value(token, "WEBEX_ACCESS_TOKEN")
        self.timeout = timeout

    def _request(self, method, path, payload=None):
        connection = http.client.HTTPSConnection("webexapis.com", timeout=self.timeout)
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            if not 200 <= response.status < 300:
                self._raise_http_error(response.status, response.getheader("Retry-After"))
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise WebexError("Webex response exceeded the size limit. Check the space before retrying.")
        except (OSError, http.client.HTTPException):
            raise WebexError("Webex connection failed or timed out. Delivery may be uncertain; check the space before retrying.") from None
        finally:
            connection.close()
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise WebexError("Webex returned an invalid response. Check the space before retrying.") from None
        if not isinstance(data, dict):
            raise WebexError("Webex returned an unexpected response.")
        return data

    @staticmethod
    def _raise_http_error(status, retry_after=None):
        if status == 429 and isinstance(retry_after, str) and retry_after.isascii() and retry_after.isdecimal() and len(retry_after) <= 5:
            raise WebexError(f"Webex rate limit reached. Wait at least {int(retry_after)} seconds before retrying.")
        messages = {
            400: "Webex rejected the request. Check the space ID and notification fields.",
            401: "Webex token is invalid or expired. Update the local token or Jenkins webex-bot-token credential.",
            403: "Webex denied access. Check messaging permissions and bot membership in the space.",
            404: "Webex space was not found or is inaccessible to this token.",
            429: "Webex rate limit reached. Wait before retrying.",
        }
        if status >= 500:
            raise WebexError("Webex service is unavailable. Delivery may be uncertain; check the space before retrying.")
        raise WebexError(messages.get(status, f"Webex request failed (HTTP {status}). Check the space before retrying."))

    def list_rooms(self):
        """Return up to 100 accessible spaces for the interactive bot setup."""
        data = self._request("GET", "/v1/rooms?max=100")
        rooms = data.get("items")
        if not isinstance(rooms, list) or any(
            not isinstance(room, dict) or not isinstance(room.get("id"), str) or not room["id"].strip()
            or not isinstance(room.get("title"), str) or not room["title"].strip() for room in rooms
        ):
            raise WebexError("Webex returned an invalid space list.")
        return rooms

    def check_destination(self, room_id):
        room_id = require_value(room_id, "WEBEX_ROOM_ID")
        data = self._request("GET", "/v1/rooms/" + quote(room_id, safe=""))
        if data.get("id") != room_id:
            raise WebexError("Webex did not confirm the configured destination space.")

    def send_message(self, room_id, text):
        room_id = require_value(room_id, "WEBEX_ROOM_ID")
        if not isinstance(text, str) or not text.strip():
            raise WebexError("Notification text cannot be empty.")
        data = self._request("POST", "/v1/messages", {"roomId": room_id, "text": text})
        if not isinstance(data.get("id"), str) or not data["id"]:
            raise WebexError("Webex did not return a message ID. Check the space before retrying.")
        return data["id"]
