"""Preview a build notification locally without contacting external services."""

import argparse

from app.cli import add_build_arguments, build_result_from_args


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate build metadata and preview a Webex notification locally."
    )
    add_build_arguments(parser)
    args = parser.parse_args(argv)
    result = build_result_from_args(parser, args)
    print("LOCAL PREVIEW ONLY - no message was sent.\n")
    print(result.format_message())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
