"""Command line interface"""

import argparse
import sys
from pathlib import Path

from minigit.exceptions import MiniGitError
from minigit.repository import init_repo

from minigit.repository import find_repo_root, init_repo
from minigit.verify import verify_repo


def cmd_init(args: argparse.Namespace) -> None:
    minigit_dir = init_repo(Path.cwd())
    print(f"Initialized empty MiniGit repository in {minigit_dir}")

def cmd_verify(args: argparse.Namespace) -> None:
    """Check the repository for corrupted and missing objects."""
    report = verify_repo(find_repo_root(Path.cwd()))
    for obj_hash in report.corrupted:
        print(f"corrupted object: {obj_hash}")
    for obj_hash in report.missing:
        print(f"missing object: {obj_hash}")
    if not report.ok:
        raise MiniGitError(
            f"repository is damaged ({len(report.corrupted)} corrupted, "
            f"{len(report.missing)} missing)"
        )
    print("OK: all objects are valid")


def cmd_not_implemented(args: argparse.Namespace) -> None:
    raise MiniGitError(f"'{args.command}' is not implemented yet")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="minigit")
    commands = parser.add_subparsers(dest="command", required=True)

    def register(name, help_text, handler=cmd_not_implemented):
        command = commands.add_parser(name, help=help_text)
        command.set_defaults(handler=handler)
        return command

    register("init", "create a new repository", cmd_init)
    register("add", "stage files").add_argument("files", nargs="+")
    register("commit", "record staged changes").add_argument("-m", "--message", required=True)
    register("status", "show changed files")
    register("log", "show commit history")
    register("diff", "show changes in text files").add_argument("files", nargs="*")
    register("branch", "list or create branches").add_argument("name", nargs="?")
    register("checkout", "switch to a branch or commit").add_argument("target")

    # Register the "verify" command and connect it to cmd_verify
    register("verify", "check repository integrity", cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except MiniGitError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)