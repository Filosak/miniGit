from collections.abc import Iterator
from dataclasses import dataclass

import json
from pathlib import Path
from minigit.branch import head_commit_id, load_commit_files
from minigit.constants import INDEX_FILE, MINIGIT_DIR
from minigit.objects import hash_bytes
from minigit.repository import find_repo_root

# dataclasses
@dataclass
class Status:
    modified: list[str]
    new: list[str]
    deleted: list[str]


# logic

# 
# input: {"file1.txt": "hash1"}, {"file1.txt": "hash2"}
# output: Status(modified=["file1.txt"], new=[], deleted=[]), get_working_status()
# 
def compare_working_stored(committed: dict[str, str], working: dict[str, str]) -> Status:
    """ Compares the commited files and the working files and returns a Status object """
    return Status(
        modified=sorted(p for p in committed.keys() & working.keys() if committed[p] != working[p]), # Checks for files that are in committed and working snapshots but have different hashes.
        new=sorted(working.keys() - committed.keys()), # If there are no keys for a file in the committed snapshot but there are keys for it in the working snapshot its new.
        deleted=sorted(committed.keys() - working.keys()), # vice versa
    )


# 
# input : Path("path/to/dir")
# output: Iterator[Path] of all files under the directory except the .minigit directory
# 
def iter_working_files(root: Path) -> Iterator[Path]:
    """ Yeild all files under root except the .minigit directory """
    for path in sorted(root.iterdir()):
        if path.name in {
            MINIGIT_DIR,
            ".git",
            ".venv",
            ".pytest_cache",
            "__pycache__",
            "miniGit",
        }:
            continue
        if path.is_dir():
            yield from iter_working_files(path)
        elif path.is_file():
            yield path


# 
# input : Path("path/to/dir")
# output: dict[str, str] of all files under the directory and their hashes
# 
def get_working_status(path: Path) -> dict[str, str]:
    """ Returns a dictionary of the files in the working directory and their hashes """
    final = {}

    for p in iter_working_files(path):
        final[p.relative_to(path).as_posix()] = hash_bytes(p.read_bytes())

    return final

#
# output: dict[str, str] of all files under the last commit and their hashes
#
def get_stored_status() -> dict[str, str]:
    """ Returns a dictionary of the files in the last commit and their hashes """
    repo_root = find_repo_root(Path.cwd())
    return load_commit_files(repo_root, head_commit_id(repo_root))


def get_index_status(repo_root: Path) -> dict[str, str]:
    index_path = repo_root / MINIGIT_DIR / INDEX_FILE
    return json.loads(index_path.read_text(encoding="utf-8"))


def compare_with_index(committed, staged, working) -> Status:
    status = compare_working_stored({**committed, **staged}, working)
    status.staged = sorted(p for p, h in staged.items() if committed.get(p) != h)
    return status