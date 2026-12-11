"""Send a build result to Webex; credentials are never accepted as CLI arguments."""

import argparse
from pathlib import Path
import sys

from app.cli import add_build_arguments, build_result_from_args
from app.webex import WebexClient, WebexError, load_credentials


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_build_arguments(parser)
    parser.add_argument("--config", type=Path, help="Private JSON config; otherwise use environment variables")
    parser.add_argument("--dry-run", action="store_true", help="Preview without credentials or network access")
    args = parser.parse_args(argv)
    result = build_result_from_args(parser, args)
    if args.dry_run:
        print("LOCAL PREVIEW ONLY - no message was sent.\n")
        print(result.format_message())
        return 0
    try:
        token, room_id = load_credentials(args.config)
        WebexClient(token).send_message(room_id, result.format_message())
    except WebexError as error:
        print(f"Notification failed: {error}", file=sys.stderr)
        return 1
    print("Webex confirmed that the build notification was created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
