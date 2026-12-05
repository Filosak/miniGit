"""Tests for the repository module"""

import json
import pytest

from minigit.exceptions import (
    DirtyWorkingTreeError,
    NotARepositoryError,
    RepositoryExistsError,
)
from minigit.objects import store_object
from minigit.repository import checkout, create_commit, find_repo_root, init_repo

#creating correct structure
def test_init_creates_structure(tmp_path):
    #if init_repo fails, it will raise an exception 
    minigit_dir = init_repo(tmp_path)
    assert (minigit_dir / "objects").is_dir()
    assert (minigit_dir / "commits").is_dir()
    assert (minigit_dir / "refs" / "main").is_file()
    assert (minigit_dir / "HEAD").read_text(encoding="utf-8") == "ref: refs/main"
    assert json.loads((minigit_dir / "index.json").read_text(encoding="utf-8")) == {}

#without this control the second init_repo call would overwrite the existing repository, which is not allowed
def test_init_twice_raises(tmp_path):
    #it creates a repository
    init_repo(tmp_path)
    with pytest.raises(RepositoryExistsError):
        #it tries to create a repository again in the same directory, which should raise a RepositoryExistsError
        init_repo(tmp_path)

#find root from the root directory of the repository
def test_find_root_from_root(tmp_path):
    init_repo(tmp_path)
    assert find_repo_root(tmp_path) == tmp_path.resolve()


def test_find_root_from_subdirectory(tmp_path):
    #creates repo with subdirectory
    init_repo(tmp_path)
    subdir = tmp_path / "src" / "deep"
    subdir.mkdir(parents=True)
    assert find_repo_root(subdir) == tmp_path.resolve()

#outside the repository, it should raise a NotARepositoryError
def test_find_root_outside_repository(tmp_path):
    with pytest.raises(NotARepositoryError):
        find_repo_root(tmp_path)


def test_checkout_commit_restores_files_and_detaches_head(tmp_path):
    minigit_dir = init_repo(tmp_path)
    file_path = tmp_path / "hello.txt"
    index_path = minigit_dir / "index.json"

    file_path.write_bytes(b"first")
    first_hash = store_object(tmp_path, b"first")
    index_path.write_text(json.dumps({"hello.txt": first_hash}), encoding="utf-8")
    first_commit = create_commit("First", tmp_path)

    file_path.write_bytes(b"second")
    second_hash = store_object(tmp_path, b"second")
    index_path.write_text(json.dumps({"hello.txt": second_hash}), encoding="utf-8")
    create_commit("Second", tmp_path)

    checkout(first_commit.id, tmp_path)

    assert file_path.read_bytes() == b"first"
    assert (minigit_dir / "HEAD").read_text(encoding="utf-8") == first_commit.id
    assert json.loads(index_path.read_text(encoding="utf-8")) == {}

    next_hash = store_object(tmp_path, b"detached commit")
    file_path.write_bytes(b"detached commit")
    index_path.write_text(
        json.dumps({"hello.txt": next_hash}), encoding="utf-8"
    )
    next_commit = create_commit("Commit from detached HEAD", tmp_path)

    assert next_commit.parent_id == first_commit.id
    assert (minigit_dir / "HEAD").read_text(encoding="utf-8") == next_commit.id


def test_checkout_refuses_to_overwrite_uncommitted_changes(tmp_path):
    minigit_dir = init_repo(tmp_path)
    file_path = tmp_path / "hello.txt"
    file_path.write_bytes(b"committed")
    obj_hash = store_object(tmp_path, b"committed")
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": obj_hash}), encoding="utf-8"
    )
    commit = create_commit("First", tmp_path)
    file_path.write_bytes(b"uncommitted")

    with pytest.raises(DirtyWorkingTreeError, match="uncommitted changes"):
        checkout(commit.id, tmp_path)

    assert file_path.read_bytes() == b"uncommitted"
    assert (minigit_dir / "HEAD").read_text(encoding="utf-8") == "ref: refs/main"