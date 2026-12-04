"""Tests for creating and persisting commits."""

import json
from pathlib import Path

import pytest

from minigit.exceptions import NothingToCommitError
from minigit.repository import create_commit, init_repo


def test_create_commit_persists_commit_and_advances_branch(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    minigit_dir = init_repo(Path.cwd())
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": "object-hash"}), encoding="utf-8"
    )

    commit = create_commit("Add hello")

    persisted = json.loads(
        (minigit_dir / "commits" / f"{commit.id}.json").read_text(encoding="utf-8")
    )
    assert persisted["id"] == commit.id
    assert persisted["message"] == "Add hello"
    assert persisted["parent_id"] is None
    assert persisted["files"] == {"hello.txt": "object-hash"}
    assert (minigit_dir / "refs" / "main").read_text(encoding="utf-8") == commit.id
    assert json.loads((minigit_dir / "index.json").read_text(encoding="utf-8")) == {}


def test_create_commit_uses_current_commit_as_parent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    minigit_dir = init_repo(Path.cwd())
    index_path = minigit_dir / "index.json"
    index_path.write_text(json.dumps({"first.txt": "first-hash"}), encoding="utf-8")
    first_commit = create_commit("First commit")
    index_path.write_text(json.dumps({"second.txt": "second-hash"}), encoding="utf-8")

    second_commit = create_commit("Second commit")

    assert second_commit.parent_id == first_commit.id
    assert second_commit.id != first_commit.id


def test_create_commit_requires_staged_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    minigit_dir = init_repo(Path.cwd())

    with pytest.raises(NothingToCommitError):
        create_commit("Empty commit")

