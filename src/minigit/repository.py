"""Creating a repository and locating its root directory"""

import json
from pathlib import Path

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
        isinstance(path, str) and isinstance(obj_hash, str)
        for path, obj_hash in files.items()
    ):
        raise ValueError("The staging index must map file paths to object hashes")
    if not files:
        raise NothingToCommitError("There are no staged files to commit")
    if not message.strip():
        raise ValueError("Commit message cannot be empty")

    parent_id = ref_path.read_text(encoding="utf-8").strip() or None
    commit = Commit.create(message, parent_id, files)
    save_commit(commit, repo_root)
    ref_path.write_text(commit.id, encoding="utf-8")
    index_path.write_text("{}", encoding="utf-8")
    return commit
