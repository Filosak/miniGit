"""Detection of corrupted and missing objects.

Example of a check:
    referenced_hashes   -> {"2cf24d...", "9f20a1..."}
    iter_stored_objects -> ("2cf24d...", objects/2c/f24d...)
    find_corrupted      -> recalculated hash of 2cf24d... does not match -> ["2cf24d..."]
    find_missing        -> 9f20a1... does not exist -> ["9f20a1..."]
    VerifyReport(corrupted=["2cf24d..."], missing=["9f20a1..."]).ok -> False
"""


import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from minigit.constants import COMMITS_DIR, INDEX_FILE, MINIGIT_DIR, OBJECTS_DIR
from minigit.objects import hash_bytes, object_exists


@dataclass
class VerifyReport:
    """Result of a repository integrity check."""

    # hashes of stored objects whose content does not match their hash
    corrupted: list[str] = field(default_factory=list)
    # hashes referenced by the index or commits that are not stored
    missing: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True if no problems were found."""
        return not self.corrupted and not self.missing

#goes through all stored objects in the repository and yields their hash and path
def iter_stored_objects(repo_root: Path) -> Iterator[tuple[str, Path]]:
    """Yield (obj_hash, path) for every object file stored in the repository."""
    objects_dir = repo_root / MINIGIT_DIR / OBJECTS_DIR
    for subdir in sorted(objects_dir.iterdir()):
        if subdir.is_dir():
            for file in sorted(subdir.iterdir()):
                yield subdir.name + file.name, file

#find all stored objects whose content does not match their hash
def find_corrupted_objects(repo_root: Path) -> list[str]:
    """Return hashes of stored objects whose content does not match their hash."""
    result = []
    for obj_hash, path in iter_stored_objects(repo_root):
        if hash_bytes(path.read_bytes()) != obj_hash:
            result.append(obj_hash)
    return result

#find all referenced objects that are missing from the repository
def find_missing_objects(repo_root: Path, hashes: Iterable[str]) -> list[str]:
    """Return hashes from the given ones that have no stored object."""
    result = set()
    for obj_hash in hashes:
        if not object_exists(repo_root, obj_hash):
            result.add(obj_hash)
    return sorted(result)

#collect all object hashes referenced by the index and by commits
def referenced_hashes(repo_root: Path) -> set[str]:
    """Return all object hashes referenced by the index and by commits."""
    minigit_dir = repo_root / MINIGIT_DIR
    index = json.loads((minigit_dir / INDEX_FILE).read_text(encoding="utf-8"))
    hashes = {obj_hash for obj_hash in index.values() if obj_hash is not None}
    for commit_path in sorted((minigit_dir / COMMITS_DIR).glob("*.json")):
        commit_data = json.loads(commit_path.read_text(encoding="utf-8"))
        hashes.update(commit_data["files"].values())
    return hashes

#whole repository check for corrupted and missing objects
def verify_repo(repo_root: Path) -> VerifyReport:
    """Check the whole repository for corrupted and missing objects."""
    return VerifyReport(
        corrupted=find_corrupted_objects(repo_root),
        missing=find_missing_objects(repo_root, referenced_hashes(repo_root)),
    )