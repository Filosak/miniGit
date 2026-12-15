"""Command line interface"""

import argparse
import sys
from pathlib import Path

from minigit.branch import (
    checkout,
    create_branch,
    current_branch,
    head_commit_id,
    list_branches,
    load_commit_files,
)
from minigit.diff import diff_file
from minigit.exceptions import MiniGitError
from minigit.index import Index
from minigit.repository import (
    create_commit,
    find_repo_root,
    get_commit_history,
    init_repo,
    print_commit_history,
)
from minigit.status import compare_working_stored, get_stored_status, get_working_status
from minigit.verify import verify_repo

SHORT_ID_LENGTH = 7


def cmd_init(args: argparse.Namespace) -> None:
    """Create a new repository in the current directory."""
    minigit_dir = init_repo(Path.cwd())
    print(f"Initialized empty MiniGit repository in {minigit_dir}")


def cmd_add(args: argparse.Namespace) -> None:
    """Stage the given files."""
    try:
        Index().add([Path(name) for name in args.files])
    except (OSError, ValueError) as error:
        # Index.add raises plain OSError/ValueError (missing file, outside repo)
        raise MiniGitError(str(error)) from error


def cmd_commit(args: argparse.Namespace) -> None:
    """Create a commit from the staged files."""
    try:
        commit = create_commit(args.message)
    except (OSError, ValueError) as error:
        raise MiniGitError(str(error)) from error
    print(f"commit {commit.id[:SHORT_ID_LENGTH]}")
    print(f"Message: {commit.message}")


def cmd_status(args: argparse.Namespace) -> None:
    """Show staged, modified, untracked and deleted files."""
    try:
        repo_root = find_repo_root(Path.cwd())
        status = compare_working_stored(
            get_stored_status(), get_working_status(repo_root)
        )
        index = Index().index
    except OSError as error:
        raise MiniGitError(str(error)) from error

    # staged files are listed once, in their own section
    staged = sorted(index)
    staged_labels = [f"{path} (deleted)" if index[path] is None else path for path in staged]
    modified = [path for path in status.modified if path not in staged]
    untracked = [path for path in status.new if path not in staged]
    deleted = [path for path in status.deleted if path not in staged]

    sections = (
        ("Staged", staged_labels),
        ("Modified", modified),
        ("Untracked", untracked),
        ("Deleted", deleted),
    )
    printed = False
    for title, paths in sections:
        if paths:
            if printed:
                print()
            print(f"{title}:")
            for path in paths:
                print(f"    {path}")
            printed = True
    if not printed:
        print("Nothing changed")


def cmd_branch(args: argparse.Namespace) -> None:
    """List branches, or create a new one when a name is given."""
    repo_root = find_repo_root(Path.cwd())
    if args.name:
        create_branch(repo_root, args.name)
        return
    current = current_branch(repo_root)
    for name in list_branches(repo_root):
        print(f"{'*' if name == current else ' '} {name}")


def cmd_checkout(args: argparse.Namespace) -> None:
    """Switch to a branch or restore the state of a commit."""
    try:
        print(checkout(find_repo_root(Path.cwd()), args.target))
    except (OSError, ValueError) as error:
        raise MiniGitError(str(error)) from error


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


def cmd_log(args: argparse.Namespace) -> None:
    """Show the commit history, latest first."""
    try:
        print_commit_history(Path.cwd())
    except (OSError, ValueError) as error:
        raise MiniGitError(str(error)) from error


def cmd_diff(args: argparse.Namespace) -> None:
    """Show changes in the given files, or in all tracked files."""
    try:
        repo_root = find_repo_root(Path.cwd())
        history = get_commit_history(repo_root)
        tracked = set(load_commit_files(repo_root, head_commit_id(repo_root)))
        if len(history) > 1:
            tracked |= set(history[1].files)

        if args.files:
            # paths are relative to the current directory, commits use the root
            paths = []
            for name in args.files:
                path = Path(name).resolve()
                if not path.is_relative_to(repo_root):
                    raise ValueError(f"File is outside the repository: {name}")
                rel_path = path.relative_to(repo_root).as_posix()
                if rel_path not in tracked and not path.is_file():
                    raise ValueError(f"No such file: {name}")
                paths.append(rel_path)
        else:
            paths = sorted(tracked)

        for rel_path in paths:
            try:
                output = diff_file(repo_root, rel_path)
            except ValueError as error:
                if args.files:
                    raise
                print(error)  # one binary file must not stop the others
                continue
            print(output, end="")
    except (OSError, ValueError) as error:
        raise MiniGitError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="minigit")
    commands = parser.add_subparsers(dest="command", required=True)

    def register(name, help_text, handler):
        command = commands.add_parser(name, help=help_text)
        command.set_defaults(handler=handler)
        return command

    register("init", "create a new repository", cmd_init)
    register("add", "stage files", cmd_add).add_argument("files", nargs="+")
    register("commit", "record staged changes", cmd_commit).add_argument(
        "-m", "--message", required=True
    )
    register("status", "show changed files", cmd_status)
    register("log", "show commit history", cmd_log)
    register("diff", "show changes in text files", cmd_diff).add_argument(
        "files", nargs="*"
    )
    register("branch", "list or create branches", cmd_branch).add_argument(
        "name", nargs="?"
    )
    register("checkout", "switch to a branch or commit", cmd_checkout).add_argument(
        "target"
    )
    register("verify", "check repository integrity", cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except MiniGitError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)