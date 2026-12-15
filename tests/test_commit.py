"""Tests for creating and persisting commits."""

import json

import pytest

from minigit.commit import Commit
from minigit.exceptions import NothingToCommitError
from minigit.repository import (
    create_commit,
    get_commit_history,
    init_repo,
    print_commit_history,
    save_commit,
)


def test_create_commit_persists_commit_and_advances_branch(tmp_path):
    minigit_dir = init_repo(tmp_path)
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": "object-hash"}), encoding="utf-8"
    )

    commit = create_commit("Add hello", tmp_path)

    persisted = json.loads(
        (minigit_dir / "commits" / f"{commit.id}.json").read_text(encoding="utf-8")
    )
    assert persisted["id"] == commit.id
    assert persisted["message"] == "Add hello"
    assert persisted["parent_id"] is None
    assert persisted["files"] == {"hello.txt": "object-hash"}
    assert (minigit_dir / "refs" / "main").read_text(encoding="utf-8") == commit.id
    assert json.loads((minigit_dir / "index.json").read_text(encoding="utf-8")) == {}


def test_create_commit_uses_current_commit_as_parent(tmp_path):
    minigit_dir = init_repo(tmp_path)
    index_path = minigit_dir / "index.json"
    index_path.write_text(json.dumps({"first.txt": "first-hash"}), encoding="utf-8")
    first_commit = create_commit("First commit", tmp_path)
    index_path.write_text(json.dumps({"second.txt": "second-hash"}), encoding="utf-8")

    second_commit = create_commit("Second commit", tmp_path)

    assert second_commit.parent_id == first_commit.id
    assert second_commit.id != first_commit.id


def test_create_commit_requires_staged_files(tmp_path):
    minigit_dir = init_repo(tmp_path)

    with pytest.raises(NothingToCommitError):
        create_commit("Empty commit", tmp_path)


def test_create_commit_defaults_to_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    minigit_dir = init_repo(tmp_path)
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": "object-hash"}), encoding="utf-8"
    )

    commit = create_commit("Add hello")

    assert (minigit_dir / "commits" / f"{commit.id}.json").is_file()


def test_save_commit_accepts_repository_path(tmp_path):
    minigit_dir = init_repo(tmp_path)
    commit = Commit.create("Add hello", None, {"hello.txt": "object-hash"})

    save_commit(commit, tmp_path)

    assert (minigit_dir / "commits" / f"{commit.id}.json").is_file()


def test_save_commit_defaults_to_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    minigit_dir = init_repo(tmp_path)
    commit = Commit.create("Add hello", None, {"hello.txt": "object-hash"})

    save_commit(commit)

    assert (minigit_dir / "commits" / f"{commit.id}.json").is_file()


def test_print_commit_history_shows_latest_first(tmp_path, capsys):
    minigit_dir = init_repo(tmp_path)
    index_path = minigit_dir / "index.json"
    index_path.write_text(json.dumps({"first.txt": "first-hash"}), encoding="utf-8")
    first_commit = create_commit("First commit", tmp_path)
    index_path.write_text(json.dumps({"second.txt": "second-hash"}), encoding="utf-8")
    second_commit = create_commit("Second commit", tmp_path)

    print_commit_history(tmp_path)

    output = capsys.readouterr().out
    assert output.index(second_commit.id) < output.index(first_commit.id)
    assert "Second commit" in output
    assert "First commit" in output


def test_print_commit_history_reports_empty_branch(tmp_path, capsys):
    init_repo(tmp_path)

    print_commit_history(tmp_path)

    assert capsys.readouterr().out == "No commits yet.\n"


def test_get_commit_history_returns_commits_latest_first(tmp_path):
    minigit_dir = init_repo(tmp_path)
    index_path = minigit_dir / "index.json"
    index_path.write_text(json.dumps({"first.txt": "first-hash"}), encoding="utf-8")
    first_commit = create_commit("First commit", tmp_path)
    index_path.write_text(json.dumps({"second.txt": "second-hash"}), encoding="utf-8")
    second_commit = create_commit("Second commit", tmp_path)

    history = get_commit_history(tmp_path)

    assert history == [second_commit, first_commit]

def test_create_commit_applies_staged_deletion(tmp_path):
    minigit_dir = init_repo(tmp_path)
    index_path = minigit_dir / "index.json"
    index_path.write_text(json.dumps({"a.txt": "ha", "b.txt": "hb"}), encoding="utf-8")
    create_commit("two files", tmp_path)
    index_path.write_text(json.dumps({"a.txt": None}), encoding="utf-8")
    create_commit("remove a", tmp_path)
    index_path.write_text(json.dumps({"c.txt": "hc"}), encoding="utf-8")

    third = create_commit("add c", tmp_path)

    # the deleted file must not come back from older commits
    assert third.files == {"b.txt": "hb", "c.txt": "hc"}