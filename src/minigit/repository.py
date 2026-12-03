"""Creating a repository and locating its root directory"""

import json
from pathlib import Path

from minigit.constants import (
    COMMITS_DIR,
    DEFAULT_BRANCH,
    HEAD_FILE,
    INDEX_FILE,
    MINIGIT_DIR,
    OBJECTS_DIR,
    REFS_DIR,
)
from minigit.exceptions import NotARepositoryError, RepositoryExistsError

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