"""Command line interface"""

import argparse
import sys
from pathlib import Path

from minigit.exceptions import MiniGitError
from minigit.repository import init_repo


def main() -> None:
    parser = argparse.ArgumentParser(prog="minigit")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="create a new repository")
    args = parser.parse_args()

    try:
        if args.command == "init":
            minigit_dir = init_repo(Path.cwd())
            print(f"Initialized empty MiniGit repository in {minigit_dir}")
    except MiniGitError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)