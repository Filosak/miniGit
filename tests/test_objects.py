"""Automatically checks if objects.py is working correctly"""

import pytest

from minigit.exceptions import CorruptedObjectError, MissingObjectError
from minigit.objects import object_path, read_object, store_object


def test_store_and_read(tmp_path):
    obj_hash = store_object(tmp_path, b"hello")
    assert read_object(tmp_path, obj_hash) == b"hello"


def test_same_content_stored_once(tmp_path):
    assert store_object(tmp_path, b"same") == store_object(tmp_path, b"same")
    objects = [p for p in (tmp_path / ".minigit" / "objects").rglob("*") if p.is_file()]
    assert len(objects) == 1


def test_empty_content(tmp_path):
    obj_hash = store_object(tmp_path, b"")
    assert read_object(tmp_path, obj_hash) == b""


def test_binary_content(tmp_path):
    data = bytes(range(256))
    assert read_object(tmp_path, store_object(tmp_path, data)) == data


def test_missing_object(tmp_path):
    with pytest.raises(MissingObjectError):
        read_object(tmp_path, "0" * 64)


def test_corrupted_object(tmp_path):
    obj_hash = store_object(tmp_path, b"original")
    object_path(tmp_path, obj_hash).write_bytes(b"changed")
    with pytest.raises(CorruptedObjectError):
        read_object(tmp_path, obj_hash)