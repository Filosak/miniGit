"""Tests for the repository module"""

import json
import pytest

from minigit.exceptions import NotARepositoryError, RepositoryExistsError
from minigit.repository import find_repo_root, init_repo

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