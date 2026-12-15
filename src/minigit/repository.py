"""Creating a repository and locating its root directory"""

import json
from datetime import datetime
from pathlib import Path

from minigit.branch import load_commit_files
from minigit.commit import Commit
from minigit.constants import (
    COMMITS_DIR,
    DEFAULT_BRANCH,
    HEAD_FILE,
    INDEX_FILE,
    MINIGIT_DIR,
    OBJECTS_DIR,
    REFS_DIR,
)
from minigit.exceptions import (
    NothingToCommitError,
    NotARepositoryError,
    RepositoryExistsError,
)

#check if the repository already exists, if not, it creates the necessary directories and files for a new repository
def init_repo(path: Path) -> Path:
    """Create a new repository in path and return the path to its .minigit directory."""
    minigit_dir = path / MINIGIT_DIR
    if minigit_dir.exists():
        raise RepositoryExistsError(f"Repository already exists in {path}")

    (minigit_dir / OBJECTS_DIR).mkdir(parents=True)
    (minigit_dir / COMMITS_DIR).mkdir()
    (minigit_dir / REFS_DIR).mkdir()

    # Branch file is empty until the first commit is created
    (minigit_dir / REFS_DIR / DEFAULT_BRANCH).write_text("", encoding="utf-8")
    # HEAD points to the current branch
    (minigit_dir / HEAD_FILE).write_text(f"ref: {REFS_DIR}/{DEFAULT_BRANCH}", encoding="utf-8")
    # Empty staging area
    (minigit_dir / INDEX_FILE).write_text(json.dumps({}), encoding="utf-8")

    return minigit_dir

#takes a starting directory and searches for the .minigit directory in that directory and its parent directories
def find_repo_root(start: Path) -> Path:
    """Return the repository root containing start, searching parent directories."""
    start = start.resolve() #get the absolute path of the starting directory
    for directory in [start, *start.parents]:
        if (directory / MINIGIT_DIR).is_dir():
            return directory
    raise NotARepositoryError(f"Not a MiniGit repository: {start}")


def save_commit(commit: Commit, path: Path | None = None) -> None:
    """Persist a commit in the repository's commits directory."""
    start = path if path is not None else Path.cwd()
    minigit_dir = find_repo_root(start) / MINIGIT_DIR
    commit_path = minigit_dir / COMMITS_DIR / f"{commit.id}.json"
    commit_path.write_text(
        json.dumps(commit.to_dict(), sort_keys=True, indent=2), encoding="utf-8"
    )


def create_commit(message: str, path: Path | None = None) -> Commit:
    """Create and persist a commit from the staged index."""
    start = path if path is not None else Path.cwd()
    repo_root = find_repo_root(start)
    minigit_dir = repo_root / MINIGIT_DIR
    head = (minigit_dir / HEAD_FILE).read_text(encoding="utf-8").strip()
    if not head.startswith(f"ref: {REFS_DIR}/"):
        raise ValueError(f"Invalid HEAD reference: {head}")

    ref_path = (minigit_dir / head.removeprefix("ref: ")).resolve()
    refs_dir = (minigit_dir / REFS_DIR).resolve()
    if not ref_path.is_relative_to(refs_dir):
        raise ValueError(f"HEAD reference is outside {REFS_DIR}/: {head}")

    index_path = minigit_dir / INDEX_FILE
    files = json.loads(index_path.read_text(encoding="utf-8"))
    if not isinstance(files, dict) or not all(
        isinstance(path, str) and (obj_hash is None or isinstance(obj_hash, str))
        for path, obj_hash in files.items()
    ):
        raise ValueError(
            "The staging index must map file paths to object hashes (null = deletion)"
        )
    if not files:
        raise NothingToCommitError("There are no staged files to commit")
    if not message.strip():
        raise ValueError("Commit message must not be empty")

    parent_id = ref_path.read_text(encoding="utf-8").strip() or None
    snapshot = load_commit_files(repo_root, parent_id)
    for rel_path, obj_hash in files.items():
        if obj_hash is None:
            snapshot.pop(rel_path, None)  # staged deletion
        else:
            snapshot[rel_path] = obj_hash
    commit = Commit.create(message, parent_id, snapshot)
    save_commit(commit, repo_root)
    ref_path.write_text(commit.id, encoding="utf-8")
    index_path.write_text("{}", encoding="utf-8")
    return commit


def get_commit_history(path: Path | None = None) -> list[Commit]:
    """Return commits on the current branch, starting with the latest."""
    start = path if path is not None else Path.cwd()
    repo_root = find_repo_root(start)
    minigit_dir = repo_root / MINIGIT_DIR
    head = (minigit_dir / HEAD_FILE).read_text(encoding="utf-8").strip()
    if head.startswith(f"ref: {REFS_DIR}/"):
        ref_path = (minigit_dir / head.removeprefix("ref: ")).resolve()
        refs_dir = (minigit_dir / REFS_DIR).resolve()
        if not ref_path.is_relative_to(refs_dir):
            raise ValueError(f"HEAD reference is outside {REFS_DIR}/: {head}")
        commit_id = ref_path.read_text(encoding="utf-8").strip()
    else:
        commit_id = head  # detached HEAD holds the commit ID itself
    if not commit_id:
        return []

    commits_dir = minigit_dir / COMMITS_DIR
    visited: set[str] = set()
    history: list[Commit] = []
    while commit_id:
        if (
            len(commit_id) != 64
            or any(character not in "0123456789abcdef" for character in commit_id)
        ):
            raise ValueError(f"Invalid commit ID: {commit_id}")
        if commit_id in visited:
            raise ValueError(f"Commit history contains a cycle at {commit_id}")
        visited.add(commit_id)

        commit_data = json.loads(
            (commits_dir / f"{commit_id}.json").read_text(encoding="utf-8")
        )
        if (
            not isinstance(commit_data, dict)
            or commit_data.get("id") != commit_id
            or not isinstance(commit_data.get("message"), str)
            or not isinstance(commit_data.get("timestamp"), str)
            or not isinstance(commit_data.get("files"), dict)
            or not all(
                isinstance(file_path, str) and isinstance(obj_hash, str)
                for file_path, obj_hash in commit_data["files"].items()
            )
        ):
            raise ValueError(f"Invalid commit data for {commit_id}")

        parent_id = commit_data.get("parent_id")
        if parent_id is not None and (
            not isinstance(parent_id, str) or not parent_id
        ):
            raise ValueError(f"Invalid parent ID in commit {commit_id}")

        try:
            timestamp = datetime.fromisoformat(commit_data["timestamp"])
        except ValueError as error:
            raise ValueError(f"Invalid timestamp in commit {commit_id}") from error

        history.append(
            Commit(
                commit_id,
                commit_data["message"],
                timestamp,
                parent_id,
                commit_data["files"],
            )
        )
        commit_id = parent_id or ""

    return history


def print_commit_history(path: Path | None = None) -> None:
    """Print commits on the current branch, starting with the latest."""
    history = get_commit_history(path)
    if not history:
        print("No commits yet.")
        return

    for commit in history:
        print(
            f"commit {commit.id}\n"
            f"Date: {commit.timestamp.isoformat()}\n"
            f"    {commit.message}\n"
        )