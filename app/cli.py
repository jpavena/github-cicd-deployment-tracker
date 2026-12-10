"""Shared command-line fields for previewing and sending build results."""

from app.build_result import BuildResult


def add_build_arguments(parser):
    parser.add_argument("--repository", required=True, help="GitHub owner/name")
    parser.add_argument("--commit", required=True, help="7-40 character Git SHA-1 commit")
    parser.add_argument("--build-number", required=True, type=int)
    parser.add_argument("--status", required=True, type=str.upper, choices=("SUCCESS", "FAILURE"))
    parser.add_argument("--build-url", required=True, help="Jenkins HTTP(S) build URL")


def build_result_from_args(parser, args):
    try:
        return BuildResult(args.repository, args.commit, args.build_number, args.status, args.build_url)
    except ValueError as error:
        parser.error(str(error))
