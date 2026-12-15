import json

from minigit.objects import object_path, store_object
from minigit.repository import init_repo
from minigit.verify import (
    find_corrupted_objects,
    find_missing_objects,
    referenced_hashes,
    verify_repo,
)


# Creates a commit file with the given id and files (path -> hash) without using commit.py
def write_commit(repo_root, commit_id, files):
    path = repo_root / ".minigit" / "commits" / f"{commit_id}.json"
    path.write_text(json.dumps({"id": commit_id, "files": files}), encoding="utf-8")


# A valid repository reports no corrupted or missing objects
def test_clean_repository_has_no_errors(tmp_path):
    init_repo(tmp_path)
    obj_hash = store_object(tmp_path, b"hello")
    assert find_corrupted_objects(tmp_path) == []
    assert find_missing_objects(tmp_path, [obj_hash]) == []


# A new repository without objects does not crash
def test_empty_repository(tmp_path):
    init_repo(tmp_path)
    assert find_corrupted_objects(tmp_path) == []


# A manually changed object is detected, a valid one is not reported
def test_detects_corrupted_object(tmp_path):
    init_repo(tmp_path)
    good = store_object(tmp_path, b"good")
    bad = store_object(tmp_path, b"original")
    object_path(tmp_path, bad).write_bytes(b"changed")
    assert find_corrupted_objects(tmp_path) == [bad]
    assert good not in find_corrupted_objects(tmp_path)


# A deleted object is reported as missing
def test_detects_missing_object(tmp_path):
    init_repo(tmp_path)
    obj_hash = store_object(tmp_path, b"hello")
    object_path(tmp_path, obj_hash).unlink()
    assert find_missing_objects(tmp_path, [obj_hash]) == [obj_hash]


# The same missing hash referenced twice is reported only once
def test_missing_hash_reported_once(tmp_path):
    init_repo(tmp_path)
    missing = "0" * 64
    assert find_missing_objects(tmp_path, [missing, missing]) == [missing]


# Hashes are collected from both the index and commits, without duplicates
def test_referenced_hashes_from_index_and_commits(tmp_path):
    init_repo(tmp_path)
    (tmp_path / ".minigit" / "index.json").write_text(json.dumps({"a.txt": "aa11"}), encoding="utf-8")
    write_commit(tmp_path, "c1", {"b.txt": "bb22", "c.txt": "aa11"})
    assert referenced_hashes(tmp_path) == {"aa11", "bb22"}


# Full check passes when every referenced object exists
def test_verify_repo_ok(tmp_path):
    init_repo(tmp_path)
    obj_hash = store_object(tmp_path, b"hello")
    write_commit(tmp_path, "c1", {"hello.txt": obj_hash})
    assert verify_repo(tmp_path).ok


# Full check finds an object that a commit references but that was deleted
def test_verify_repo_finds_missing_from_commit(tmp_path):
    init_repo(tmp_path)
    obj_hash = store_object(tmp_path, b"hello")
    write_commit(tmp_path, "c1", {"hello.txt": obj_hash})
    object_path(tmp_path, obj_hash).unlink()
    report = verify_repo(tmp_path)
    assert report.missing == [obj_hash]
    assert not report.ok

def test_referenced_hashes_ignores_staged_deletion(tmp_path):
    from minigit.verify import referenced_hashes

    minigit_dir = init_repo(tmp_path)
    (minigit_dir / "index.json").write_text(
        json.dumps({"gone.txt": None, "a.txt": "h1"}), encoding="utf-8"
    )

    assert referenced_hashes(tmp_path) == {"h1"}