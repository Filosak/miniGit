"""Tests for the command line interface"""

import pytest

from minigit.cli import build_parser, main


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