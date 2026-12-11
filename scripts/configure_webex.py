"""Privately enter a bot token and select a Webex space without posting messages."""

import getpass
from pathlib import Path
import sys

from app.webex import WebexClient, WebexError
from app.configuration import ConfigurationError, save_settings


def main():
    print("Add your Webex bot to IT26210 Build Notifications before continuing.")
    try:
        token = getpass.getpass("Bot access token (hidden input): ").strip()
        rooms = WebexClient(token).list_rooms()
        if not rooms:
            raise WebexError("No spaces found. Add the bot to your project space, then rerun setup.")
        print("Available spaces (up to 100):")
        for number, room in enumerate(rooms, 1):
            print(f"{number}. {room['title']}")
        choice = input("Select the project space number: ").strip()
        if not choice.isdecimal() or not 1 <= int(choice) <= len(rooms):
            raise WebexError("Invalid selection. No configuration was saved.")
        room = rooms[int(choice) - 1]
        destination = Path(__file__).resolve().parents[1] / ".jenkins-local/webex-config.json"
        print(f"Selected: {room['title']}")
        print("The token will be saved in a local Git-ignored JSON file. Keep it private.")
        if input("Save this configuration? [y/N]: ").strip().lower() != "y":
            print("Cancelled. No configuration was saved.")
            return 0
        save_settings(destination, {
            "WEBEX_ACCESS_TOKEN": token, "WEBEX_ROOM_ID": room["id"],
        })
        print("Webex configuration saved. No message has been sent.")
        return 0
    except (WebexError, ConfigurationError) as error:
        print(f"Setup failed: {error}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nSetup cancelled.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
