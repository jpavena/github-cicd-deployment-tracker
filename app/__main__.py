"""Preview a build notification locally without contacting external services."""

import argparse

from app.build_result import BuildResult


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate build metadata and preview a Webex notification locally."
    )
    parser.add_argument("--repository", required=True, help="GitHub owner/name")
    parser.add_argument("--commit", required=True, help="7-40 character Git SHA-1 commit")
    parser.add_argument("--build-number", required=True, type=int)
    parser.add_argument("--status", required=True, type=str.upper, choices=("SUCCESS", "FAILURE"))
    parser.add_argument("--build-url", required=True, help="Jenkins HTTP(S) build URL")
    args = parser.parse_args(argv)

    try:
        result = BuildResult(**vars(args))
    except ValueError as error:
        parser.error(str(error))

    print("LOCAL PREVIEW ONLY - no message was sent.\n")
    print(result.format_message())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
