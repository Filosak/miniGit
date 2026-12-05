"""Branches and checkout (switching branches / restoring older commits)."""

import json
import re
from pathlib import Path

from minigit.constants import (
    COMMITS_DIR,
    HEAD_FILE,
    INDEX_FILE,
    MINIGIT_DIR,
    REFS_DIR,
)
from minigit.exceptions import (
    BranchExistsError,
    InvalidBranchNameError,
    UncommittedChangesError,
    UnknownTargetError,
)
from minigit.objects import hash_bytes, read_object

HEAD_PREFIX = f"ref: {REFS_DIR}/"
VALID_BRANCH_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _minigit_dir(repo_root: Path) -> Path:
    return repo_root / MINIGIT_DIR


def current_branch(repo_root: Path) -> str | None:
    """Return the checked-out branch name, or None when HEAD is detached."""
    head = (_minigit_dir(repo_root) / HEAD_FILE).read_text(encoding="utf-8").strip()
    if head.startswith(HEAD_PREFIX):
        return head.removeprefix(HEAD_PREFIX)
    return None


def head_commit_id(repo_root: Path) -> str | None:
    """Return the id of the commit HEAD points to (None before the first commit)."""
    minigit_dir = _minigit_dir(repo_root)
    head = (minigit_dir / HEAD_FILE).read_text(encoding="utf-8").strip()
    if head.startswith(HEAD_PREFIX):
        ref = minigit_dir / REFS_DIR / head.removeprefix(HEAD_PREFIX)
        return ref.read_text(encoding="utf-8").strip() or None
    return head or None


def list_branches(repo_root: Path) -> list[str]:
    """Return the sorted names of all branches."""
    refs_dir = _minigit_dir(repo_root) / REFS_DIR
    return sorted(path.name for path in refs_dir.iterdir() if path.is_file())


def create_branch(repo_root: Path, name: str) -> None:
    """Create a branch pointing at the current commit (it is not checked out)."""
    if not VALID_BRANCH_NAME.match(name) or name.endswith(".lock") or ".." in name:
        raise InvalidBranchNameError(f"Invalid branch name: {name!r}")
    ref = _minigit_dir(repo_root) / REFS_DIR / name
    if ref.exists():
        raise BranchExistsError(f"Branch '{name}' already exists")
    ref.write_text(head_commit_id(repo_root) or "", encoding="utf-8")


def resolve_commit_id(repo_root: Path, prefix: str) -> str | None:
    """Return the full commit id for a (short) id, or None if there is no match."""
    commits_dir = _minigit_dir(repo_root) / COMMITS_DIR
    matches = [p.stem for p in commits_dir.glob("*.json") if p.stem.startswith(prefix)]
    return matches[0] if len(matches) == 1 else None


def load_commit_files(repo_root: Path, commit_id: str | None) -> dict[str, str]:
    """Return the path -> object hash map of a commit ({} for no commit)."""
    if commit_id is None:
        return {}
    path = _minigit_dir(repo_root) / COMMITS_DIR / f"{commit_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))["files"]


def _check_no_modified_files(repo_root: Path, files: dict[str, str]) -> None:
    """Refuse to continue if a tracked file differs from the current commit."""
    modified = []
    for rel_path, obj_hash in files.items():
        path = repo_root / rel_path
        if path.is_file() and hash_bytes(path.read_bytes()) != obj_hash:
            modified.append(rel_path)
    if modified:
        raise UncommittedChangesError(
            "Uncommitted changes would be lost: " + ", ".join(sorted(modified))
        )


def _restore_files(repo_root: Path, old: dict[str, str], new: dict[str, str]) -> None:
    """Make the working directory match the files of the new commit."""
    for rel_path in old.keys() - new.keys():
        path = repo_root / rel_path
        path.unlink(missing_ok=True)
        for parent in path.parents:  # remove directories left empty
            if parent == repo_root or any(parent.iterdir()):
                break
            parent.rmdir()
    for rel_path, obj_hash in new.items():
        path = repo_root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read_object(repo_root, obj_hash))


def checkout(repo_root: Path, target: str) -> str:
    """Switch to a branch or restore a commit; return a message describing it.

    A branch name moves HEAD to that branch. A commit id (or its prefix) detaches
    HEAD at that commit. Either way the working directory is restored.
    """
    minigit_dir = _minigit_dir(repo_root)
    ref = minigit_dir / REFS_DIR / target
    if target in list_branches(repo_root):
        commit_id = ref.read_text(encoding="utf-8").strip() or None
        new_head = f"{HEAD_PREFIX}{target}"
        message = f"Switched to branch '{target}'"
    else:
        commit_id = resolve_commit_id(repo_root, target)
        if commit_id is None:
            raise UnknownTargetError(f"Unknown branch or commit: {target}")
        new_head = commit_id
        message = f"HEAD is now at {commit_id[:7]} (detached)"

    old_files = load_commit_files(repo_root, head_commit_id(repo_root))
    new_files = load_commit_files(repo_root, commit_id)
    _check_no_modified_files(repo_root, old_files)

    _restore_files(repo_root, old_files, new_files)
    (minigit_dir / HEAD_FILE).write_text(new_head, encoding="utf-8")
    (minigit_dir / INDEX_FILE).write_text("{}", encoding="utf-8")
    return message