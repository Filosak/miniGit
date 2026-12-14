"""Compare working-tree files with their previous committed versions."""

import difflib
from pathlib import Path

from minigit.branch import _working_path
from minigit.objects import read_object
from minigit.repository import get_commit_history


def _text_lines(content: bytes) -> list[str]:
    text = content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return text.splitlines(keepends=True)


def diff_file(repo_root: Path, rel_path: str) -> str:
    """Return a unified diff of a working-tree file and its previous commit version."""
    history = get_commit_history(repo_root)
    previous_files = history[1].files if len(history) > 1 else {}
    previous_hash = previous_files.get(rel_path)
    previous_content = (
        read_object(repo_root, previous_hash) if previous_hash is not None else b""
    )

    working_path = _working_path(repo_root, rel_path)
    if working_path.is_file():
        current_content = working_path.read_bytes()
    elif working_path.exists():
        raise IsADirectoryError(working_path)
    else:
        current_content = b""

    try:
        previous_lines = _text_lines(previous_content)
        current_lines = _text_lines(current_content)
    except UnicodeDecodeError as error:
        raise ValueError(f"Cannot diff non-UTF-8 file: {rel_path}") from error

    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n"
        for line in difflib.unified_diff(
            previous_lines,
            current_lines,
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )