"""Staging area for files in a MiniGit repository."""

import json
from pathlib import Path

from minigit.branch import head_commit_id, load_commit_files
from minigit.constants import INDEX_FILE, MINIGIT_DIR
from minigit.objects import store_object
from minigit.repository import find_repo_root


class Index:
    def __init__(self) -> None:
        self.repo_root = find_repo_root(Path.cwd())
        self.index_path = self.repo_root / MINIGIT_DIR / INDEX_FILE
        self.index: dict[str, str | None] = json.loads(
            self.index_path.read_text(encoding="utf-8")
        )

    def add(self, files: list[Path]) -> None:
        committed = load_commit_files(self.repo_root, head_commit_id(self.repo_root))
        for file in files:
            file_path = file if file.is_absolute() else Path.cwd() / file
            file_path = file_path.resolve()
            try:
                relative_path = file_path.relative_to(self.repo_root)
            except ValueError as error:
                raise ValueError(f"File is outside the repository: {file}") from error

            rel_path = relative_path.as_posix()
            if not file_path.exists():
                if rel_path in committed:
                    self.index[rel_path] = None  # staged deletion
                elif rel_path in self.index:
                    del self.index[rel_path]  # staged file removed again: unstage
                else:
                    raise FileNotFoundError(f"File not found: {file}")
                continue

            self.index[rel_path] = store_object(self.repo_root, file_path.read_bytes())

        self.index_path.write_text(
            json.dumps(self.index, sort_keys=True), encoding="utf-8"
        )