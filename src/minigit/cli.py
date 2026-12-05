"""Command line interface"""

import argparse
import sys
from pathlib import Path

from minigit.exceptions import MiniGitError
from minigit.repository import checkout, init_repo


def cmd_init(args: argparse.Namespace) -> None:
    minigit_dir = init_repo(Path.cwd())
    print(f"Initialized empty MiniGit repository in {minigit_dir}")


def cmd_checkout(args: argparse.Namespace) -> None:
    checkout(args.target, Path.cwd())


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
    register("checkout", "switch to a branch or commit", cmd_checkout).add_argument(
        "target"
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except MiniGitError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)