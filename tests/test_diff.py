"""Tests for comparing working-tree files with their previous commit versions."""

import pytest

from minigit.diff import diff_file
from minigit.index import Index
from minigit.repository import create_commit, init_repo


def _commit_file(repo_root, monkeypatch, path, content, message):
    file_path = repo_root / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    monkeypatch.chdir(repo_root)
    Index().add([file_path])
    return create_commit(message, repo_root)


def test_diff_file_compares_working_file_with_parent_commit(tmp_path, monkeypatch):
    init_repo(tmp_path)
    _commit_file(tmp_path, monkeypatch, "note.txt", "before\n", "first")
    _commit_file(tmp_path, monkeypatch, "note.txt", "committed head\n", "second")
    (tmp_path / "note.txt").write_text("working copy\n", encoding="utf-8")

    result = diff_file(tmp_path, "note.txt")

    assert result == (
        "--- a/note.txt\n"
        "+++ b/note.txt\n"
        "@@ -1 +1 @@\n"
        "-before\n"
        "+working copy\n"
    )


def test_diff_file_returns_empty_string_when_contents_match_previous_commit(
    tmp_path, monkeypatch
):
    init_repo(tmp_path)
    _commit_file(tmp_path, monkeypatch, "note.txt", "same\n", "first")
    _commit_file(tmp_path, monkeypatch, "note.txt", "same\n", "second")

    assert diff_file(tmp_path, "note.txt") == ""


def test_diff_file_shows_added_file_before_first_commit(tmp_path):
    init_repo(tmp_path)
    (tmp_path / "new.txt").write_text("new\n", encoding="utf-8")

    result = diff_file(tmp_path, "new.txt")

    assert "+new\n" in result
    assert "--- a/new.txt\n" in result


def test_diff_file_shows_deleted_file(tmp_path, monkeypatch):
    init_repo(tmp_path)
    _commit_file(tmp_path, monkeypatch, "note.txt", "before\n", "first")
    _commit_file(tmp_path, monkeypatch, "note.txt", "head\n", "second")
    (tmp_path / "note.txt").unlink()

    result = diff_file(tmp_path, "note.txt")

    assert "-before\n" in result
    assert "+++ b/note.txt\n" in result


def test_diff_file_rejects_non_utf8_content(tmp_path, monkeypatch):
    init_repo(tmp_path)
    _commit_file(tmp_path, monkeypatch, "binary.bin", "text", "first")
    _commit_file(tmp_path, monkeypatch, "binary.bin", "other", "second")
    (tmp_path / "binary.bin").write_bytes(b"\xff")

    with pytest.raises(ValueError, match="non-UTF-8"):
        diff_file(tmp_path, "binary.bin")
