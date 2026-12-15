"""Tests for staging files in the index."""

import json

import pytest

from minigit.constants import INDEX_FILE, MINIGIT_DIR
from minigit.index import Index
from minigit.objects import hash_bytes, read_object
from minigit.repository import init_repo


def test_add_stores_file_and_updates_index(tmp_path, monkeypatch):
    init_repo(tmp_path)
    source = tmp_path / "nested" / "hello.txt"
    source.parent.mkdir()
    source.write_bytes(b"hello")
    monkeypatch.chdir(tmp_path)

    Index().add([source])

    index = json.loads(
        (tmp_path / MINIGIT_DIR / INDEX_FILE).read_text(encoding="utf-8")
    )
    obj_hash = index["nested/hello.txt"]
    assert obj_hash == hash_bytes(b"hello")
    assert read_object(tmp_path, obj_hash) == b"hello"


def test_add_preserves_previously_staged_files(tmp_path, monkeypatch):
    minigit_dir = init_repo(tmp_path)
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"
    first.write_text("first", encoding="utf-8")
    second.write_text("second", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    Index().add([first])
    Index().add([second])

    index = json.loads((minigit_dir / INDEX_FILE).read_text(encoding="utf-8"))
    assert set(index) == {"first.txt", "second.txt"}


def test_add_rejects_files_outside_repository(tmp_path, monkeypatch):
    init_repo(tmp_path)
    outside_file = tmp_path.parent / "outside.txt"
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValueError, match="outside the repository"):
        Index().add([outside_file])

def _commit(tmp_path, monkeypatch, name, content):
    from minigit.repository import create_commit

    (tmp_path / name).write_text(content, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    Index().add([tmp_path / name])
    create_commit("add " + name)


def test_add_deleted_tracked_file_stages_deletion(tmp_path, monkeypatch):
    init_repo(tmp_path)
    _commit(tmp_path, monkeypatch, "a.txt", "a")
    (tmp_path / "a.txt").unlink()

    Index().add([tmp_path / "a.txt"])

    index = json.loads((tmp_path / MINIGIT_DIR / INDEX_FILE).read_text(encoding="utf-8"))
    assert index == {"a.txt": None}


def test_add_deleted_staged_file_unstages_it(tmp_path, monkeypatch):
    init_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "new.txt").write_text("x", encoding="utf-8")
    Index().add([tmp_path / "new.txt"])
    (tmp_path / "new.txt").unlink()

    Index().add([tmp_path / "new.txt"])

    index = json.loads((tmp_path / MINIGIT_DIR / INDEX_FILE).read_text(encoding="utf-8"))
    assert index == {}


def test_add_unknown_missing_file_fails(tmp_path, monkeypatch):
    init_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(FileNotFoundError, match="File not found"):
        Index().add([tmp_path / "ghost.txt"])