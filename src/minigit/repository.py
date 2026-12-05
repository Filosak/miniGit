"""Creating a repository and locating its root directory"""

import json
from datetime import datetime
from pathlib import Path
from pathlib import PurePosixPath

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
    CommitNotFoundError,
    DirtyWorkingTreeError,
    NothingToCommitError,
    NotARepositoryError,
    RepositoryExistsError,
)
from minigit.objects import hash_bytes, read_object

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


def _read_head(minigit_dir: Path) -> tuple[str, Path | None]:
    """Return the HEAD commit ID and its branch ref, if HEAD is attached."""
    head = (minigit_dir / HEAD_FILE).read_text(encoding="utf-8").strip()
    if head.startswith(f"ref: {REFS_DIR}/"):
        ref_path = (minigit_dir / head.removeprefix("ref: ")).resolve()
        refs_dir = (minigit_dir / REFS_DIR).resolve()
        if not ref_path.is_relative_to(refs_dir):
            raise ValueError(f"HEAD reference is outside {REFS_DIR}/: {head}")
        return ref_path.read_text(encoding="utf-8").strip(), ref_path
    if _is_commit_id(head):
        return head, None
    raise ValueError(f"Invalid HEAD reference: {head}")


def _is_commit_id(commit_id: str) -> bool:
    return len(commit_id) == 64 and all(
        character in "0123456789abcdef" for character in commit_id
    )


def _read_commit(commits_dir: Path, commit_id: str) -> Commit:
    if not _is_commit_id(commit_id):
        raise ValueError(f"Invalid commit ID: {commit_id}")
    commit_path = commits_dir / f"{commit_id}.json"
    if not commit_path.is_file():
        raise CommitNotFoundError(f"Commit {commit_id} does not exist")
    commit_data = json.loads(commit_path.read_text(encoding="utf-8"))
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
        not isinstance(parent_id, str) or not _is_commit_id(parent_id)
    ):
        raise ValueError(f"Invalid parent ID in commit {commit_id}")
    try:
        timestamp = datetime.fromisoformat(commit_data["timestamp"])
    except ValueError as error:
        raise ValueError(f"Invalid timestamp in commit {commit_id}") from error

    return Commit(
        commit_id,
        commit_data["message"],
        timestamp,
        parent_id,
        commit_data["files"],
    )


def _get_commit_snapshot(minigit_dir: Path, commit_id: str) -> dict[str, str]:
    """Reconstruct a commit tree from the historical staged-file snapshots."""
    commits_dir = minigit_dir / COMMITS_DIR
    commits: list[Commit] = []
    visited: set[str] = set()
    while commit_id:
        if commit_id in visited:
            raise ValueError(f"Commit history contains a cycle at {commit_id}")
        visited.add(commit_id)
        commit = _read_commit(commits_dir, commit_id)
        commits.append(commit)
        commit_id = commit.parent_id or ""

    snapshot: dict[str, str] = {}
    for commit in reversed(commits):
        snapshot.update(commit.files)
    return snapshot


def _repository_file(repo_root: Path, file_path: str) -> Path:
    """Resolve a commit path inside the repository and reject unsafe paths."""
    relative_path = PurePosixPath(file_path)
    if (
        not file_path
        or relative_path.as_posix() != file_path
        or "\\" in file_path
        or ":" in file_path
        or relative_path.is_absolute()
        or not relative_path.parts
        or relative_path.parts[0] == MINIGIT_DIR
        or any(part in ("", ".", "..") for part in relative_path.parts)
    ):
        raise ValueError(f"Invalid file path in commit: {file_path}")
    working_path = repo_root / Path(*relative_path.parts)
    resolved_path = working_path.resolve()
    if not resolved_path.is_relative_to(repo_root.resolve()):
        raise ValueError(f"File path is outside the repository: {file_path}")
    parent = working_path
    while parent != repo_root:
        if parent.is_symlink():
            raise ValueError(f"Symlink in commit path: {file_path}")
        parent = parent.parent
    return working_path


def create_commit(message: str, path: Path | None = None) -> Commit:
    """Create and persist a commit from the staged index."""
    start = path if path is not None else Path.cwd()
    repo_root = find_repo_root(start)
    minigit_dir = repo_root / MINIGIT_DIR
    parent_id, ref_path = _read_head(minigit_dir)
    parent_id = parent_id or None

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

    snapshot = (
        _get_commit_snapshot(minigit_dir, parent_id) if parent_id is not None else {}
    )
    snapshot.update(files)
    commit = Commit.create(message, parent_id, snapshot)
    save_commit(commit, repo_root)
    if ref_path is None:
        (minigit_dir / HEAD_FILE).write_text(commit.id, encoding="utf-8")
    else:
        ref_path.write_text(commit.id, encoding="utf-8")
    index_path.write_text("{}", encoding="utf-8")
    return commit


def get_commit_history(path: Path | None = None) -> list[Commit]:
    """Return commits on the current branch, starting with the latest."""
    start = path if path is not None else Path.cwd()
    repo_root = find_repo_root(start)
    minigit_dir = repo_root / MINIGIT_DIR
    commit_id, _ = _read_head(minigit_dir)
    if not commit_id:
        return []

    commits_dir = minigit_dir / COMMITS_DIR
    visited: set[str] = set()
    history: list[Commit] = []
    while commit_id:
        if commit_id in visited:
            raise ValueError(f"Commit history contains a cycle at {commit_id}")
        visited.add(commit_id)
        commit = _read_commit(commits_dir, commit_id)
        history.append(commit)
        commit_id = commit.parent_id or ""

    return history


def checkout(target: str, path: Path | None = None) -> None:
    """Switch to a branch or commit and restore its project files."""
    start = path if path is not None else Path.cwd()
    repo_root = find_repo_root(start)
    minigit_dir = repo_root / MINIGIT_DIR
    commits_dir = minigit_dir / COMMITS_DIR

    target_ref: Path | None = None
    target_commit_id: str
    if _is_commit_id(target):
        target_commit_id = target
        _read_commit(commits_dir, target_commit_id)
    else:
        target_ref = (minigit_dir / REFS_DIR / target).resolve()
        refs_dir = (minigit_dir / REFS_DIR).resolve()
        if not target_ref.is_relative_to(refs_dir) or not target_ref.is_file():
            raise CommitNotFoundError(f"Branch or commit '{target}' does not exist")
        target_commit_id = target_ref.read_text(encoding="utf-8").strip()
        if target_commit_id:
            _read_commit(commits_dir, target_commit_id)

    current_commit_id, _ = _read_head(minigit_dir)
    current_snapshot = (
        _get_commit_snapshot(minigit_dir, current_commit_id)
        if current_commit_id
        else {}
    )
    target_snapshot = (
        _get_commit_snapshot(minigit_dir, target_commit_id)
        if target_commit_id
        else {}
    )
    index_path = minigit_dir / INDEX_FILE
    staged = json.loads(index_path.read_text(encoding="utf-8"))
    if staged:
        raise DirtyWorkingTreeError("Cannot checkout with staged changes")

    current_paths: dict[str, Path] = {}
    for file_path, obj_hash in current_snapshot.items():
        working_path = _repository_file(repo_root, file_path)
        current_paths[file_path] = working_path
        if not working_path.is_file() or hash_bytes(working_path.read_bytes()) != obj_hash:
            raise DirtyWorkingTreeError(
                f"Cannot checkout: '{file_path}' has uncommitted changes"
            )

    target_data: dict[str, bytes] = {}
    target_paths: dict[str, Path] = {}
    for file_path, obj_hash in target_snapshot.items():
        if not _is_commit_id(obj_hash):
            raise ValueError(f"Invalid object hash for '{file_path}': {obj_hash}")
        working_path = _repository_file(repo_root, file_path)
        target_paths[file_path] = working_path
        target_data[file_path] = read_object(repo_root, obj_hash)
        if file_path not in current_paths and working_path.exists():
            if not working_path.is_file() or working_path.read_bytes() != target_data[file_path]:
                raise DirtyWorkingTreeError(
                    f"Cannot checkout: '{file_path}' would be overwritten"
                )

    for file_path, working_path in current_paths.items():
        if file_path not in target_snapshot:
            working_path.unlink()
            parent = working_path.parent
            while parent != repo_root and parent != minigit_dir:
                try:
                    parent.rmdir()
                except OSError:
                    break
                parent = parent.parent

    for file_path, data in target_data.items():
        working_path = target_paths[file_path]
        working_path.parent.mkdir(parents=True, exist_ok=True)
        working_path.write_bytes(data)

    if target_ref is None:
        (minigit_dir / HEAD_FILE).write_text(target_commit_id, encoding="utf-8")
    else:
        ref_name = target_ref.relative_to(minigit_dir).as_posix()
        (minigit_dir / HEAD_FILE).write_text(f"ref: {ref_name}", encoding="utf-8")
    index_path.write_text("{}", encoding="utf-8")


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
