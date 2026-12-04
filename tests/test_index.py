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
