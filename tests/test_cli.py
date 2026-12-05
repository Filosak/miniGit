"""Tests for the command line interface"""

import json

import pytest

from minigit.cli import build_parser, main
from minigit.objects import store_object
from minigit.repository import create_commit, init_repo


def test_init(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["init"])
    assert (tmp_path / ".minigit").is_dir()


def test_commit_message():
    args = build_parser().parse_args(["commit", "-m", "first"])
    assert args.message == "first"


def test_commit_requires_message():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["commit"])


def test_checkout_command_restores_commit(tmp_path, monkeypatch):
    minigit_dir = init_repo(tmp_path)
    file_path = tmp_path / "hello.txt"
    file_path.write_bytes(b"first")
    first_hash = store_object(tmp_path, b"first")
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": first_hash}), encoding="utf-8"
    )
    first_commit = create_commit("First", tmp_path)
    file_path.write_bytes(b"later")
    later_hash = store_object(tmp_path, b"later")
    (minigit_dir / "index.json").write_text(
        json.dumps({"hello.txt": later_hash}), encoding="utf-8"
    )
    create_commit("Later", tmp_path)
    monkeypatch.chdir(tmp_path)

    main(["checkout", first_commit.id])

    assert file_path.read_bytes() == b"first"