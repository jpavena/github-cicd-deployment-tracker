"""Check credentials and destination access without posting a message."""

import argparse
from pathlib import Path
import sys

from app.webex import WebexClient, WebexError, load_credentials


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Private JSON file; otherwise use environment variables")
    args = parser.parse_args(argv)
    try:
        token, room_id = load_credentials(args.config)
        WebexClient(token).check_destination(room_id)
    except WebexError as error:
        print(f"Webex check failed: {error}", file=sys.stderr)
        return 1
    print("Webex credentials and destination verified. No message was sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
