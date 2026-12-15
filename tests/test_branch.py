"""Tests for branches and checkout (through the CLI)"""

import json

import pytest

from minigit.cli import main


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    main(["init"])
    return tmp_path


def commit_file(repo, name, content, message):
    (repo / name).write_text(content)
    main(["add", name])
    main(["commit", "-m", message])


def head_id(repo):
    return (repo / ".minigit" / "refs" / "main").read_text().strip()


def fails(capsys, *argv):
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    assert exc.value.code == 1
    return capsys.readouterr().err


def test_branch_lists_main_marked_as_current(repo, capsys):
    capsys.readouterr()
    main(["branch"])
    assert capsys.readouterr().out == "* main\n"


def test_branch_create_and_list(repo, capsys):
    commit_file(repo, "a.txt", "1", "one")
    main(["branch", "dev"])
    capsys.readouterr()
    main(["branch"])
    assert capsys.readouterr().out == "  dev\n* main\n"
    assert (repo / ".minigit" / "refs" / "dev").read_text() == head_id(repo)


def test_branch_before_first_commit(repo, capsys):
    main(["branch", "dev"])
    capsys.readouterr()
    main(["branch"])
    assert "dev" in capsys.readouterr().out


def test_branch_already_exists(repo, capsys):
    assert "already exists" in fails(capsys, "branch", "main")


@pytest.mark.parametrize("name", ["../x", "a/b", ".hidden", "a..b", "x.lock", "a b"])
def test_branch_invalid_name(repo, capsys, name):
    assert "Invalid branch name" in fails(capsys, "branch", name)


def test_checkout_branch_switches_head_and_files(repo, capsys):
    commit_file(repo, "a.txt", "1", "one")
    main(["branch", "dev"])
    main(["checkout", "dev"])
    commit_file(repo, "b.txt", "2", "two on dev")
    capsys.readouterr()
    main(["checkout", "main"])
    assert "Switched to branch 'main'" in capsys.readouterr().out
    assert (repo / "a.txt").exists()
    assert not (repo / "b.txt").exists()
    main(["checkout", "dev"])
    assert (repo / "b.txt").read_text() == "2"
    capsys.readouterr()
    main(["branch"])
    assert "* dev" in capsys.readouterr().out


def test_commit_goes_to_current_branch(repo):
    commit_file(repo, "a.txt", "1", "one")
    main_before = head_id(repo)
    main(["branch", "dev"])
    main(["checkout", "dev"])
    commit_file(repo, "a.txt", "2", "two")
    assert head_id(repo) == main_before
    assert (repo / ".minigit" / "refs" / "dev").read_text() != main_before


def test_checkout_old_commit_restores_state(repo, capsys):
    commit_file(repo, "a.txt", "v1", "one")
    first = head_id(repo)
    commit_file(repo, "a.txt", "v2", "two")
    commit_file(repo, "new.txt", "n", "three")
    capsys.readouterr()
    main(["checkout", first[:7]])
    assert "detached" in capsys.readouterr().out
    assert (repo / "a.txt").read_text() == "v1"
    assert not (repo / "new.txt").exists()
    assert (repo / ".minigit" / "HEAD").read_text() == first


def test_checkout_restores_unchanged_files_from_commit_tree(repo):
    commit_file(repo, "a.txt", "v1", "one")
    commit_file(repo, "b.txt", "v2", "two")
    second = head_id(repo)

    commit_file(repo, "a.txt", "v3", "three")

    main(["checkout", second])

    assert (repo / "a.txt").read_text() == "v1"
    assert (repo / "b.txt").read_text() == "v2"

def test_checkout_removes_file_deleted_in_commit(repo):
    commit_file(repo, "a.txt", "v1", "one")
    commit_file(repo, "b.txt", "v2", "two")
    both = head_id(repo)
    (repo / "a.txt").unlink()
    main(["add", "a.txt"])
    main(["commit", "-m", "remove a"])

    main(["checkout", both])
    assert (repo / "a.txt").read_text() == "v1"

    main(["checkout", "main"])
    assert not (repo / "a.txt").exists()
    assert (repo / "b.txt").read_text() == "v2"

def test_checkout_refuses_staged_changes(repo, capsys):
    commit_file(repo, "a.txt", "v1", "one")
    first = head_id(repo)
    (repo / "a.txt").write_text("staged")
    main(["add", "a.txt"])

    assert "Staged changes would be lost" in fails(capsys, "checkout", first)
    assert (repo / "a.txt").read_text() == "staged"
    assert head_id(repo) == first


def test_checkout_branch_after_detached(repo):
    commit_file(repo, "a.txt", "v1", "one")
    first = head_id(repo)
    commit_file(repo, "a.txt", "v2", "two")
    main(["checkout", first])
    main(["checkout", "main"])
    assert (repo / "a.txt").read_text() == "v2"


def test_commit_on_detached_head_fails(repo, capsys):
    commit_file(repo, "a.txt", "v1", "one")
    main(["checkout", head_id(repo)])
    (repo / "a.txt").write_text("v2")
    main(["add", "a.txt"])
    assert fails(capsys, "commit", "-m", "x").startswith("error:")


def test_checkout_removes_empty_directories(repo):
    commit_file(repo, "a.txt", "1", "one")
    first = head_id(repo)
    (repo / "pkg").mkdir()
    commit_file(repo, "pkg/m.py", "x", "two")
    main(["checkout", first])
    assert not (repo / "pkg").exists()


def test_checkout_unknown_target(repo, capsys):
    commit_file(repo, "a.txt", "1", "one")
    assert "Unknown branch or commit" in fails(capsys, "checkout", "deadbeef")


def test_checkout_refuses_to_lose_modified_file(repo, capsys):
    commit_file(repo, "a.txt", "1", "one")
    main(["branch", "dev"])
    (repo / "a.txt").write_text("changed")
    assert "Uncommitted changes" in fails(capsys, "checkout", "dev")
    assert (repo / "a.txt").read_text() == "changed"


def test_checkout_keeps_untracked_files(repo):
    commit_file(repo, "a.txt", "1", "one")
    main(["branch", "dev"])
    (repo / "scratch.txt").write_text("mine")
    main(["checkout", "dev"])
    assert (repo / "scratch.txt").read_text() == "mine"


def test_checkout_preserves_binary_and_empty_files(repo):
    (repo / "b.bin").write_bytes(bytes(range(256)))
    (repo / "e.txt").write_text("")
    main(["add", "b.bin", "e.txt"])
    main(["commit", "-m", "one"])
    first = head_id(repo)
    commit_file(repo, "x.txt", "x", "two")
    (repo / "b.bin").unlink()
    main(["checkout", first])
    assert (repo / "b.bin").read_bytes() == bytes(range(256))
    assert (repo / "e.txt").read_text() == ""


def test_status_is_clean_at_detached_commit(repo, capsys):
    commit_file(repo, "a.txt", "v1", "one")
    commit_file(repo, "a.txt", "v2", "two")

    main(["checkout", head_id(repo)[:7]])
    main(["status"])

    assert "Nothing changed" in capsys.readouterr().out


def test_checkout_detects_corrupted_object(repo, capsys):
    commit_file(repo, "a.txt", "1", "one")
    first = head_id(repo)
    commit_file(repo, "a.txt", "2", "two")
    obj = [p for p in (repo / ".minigit" / "objects").rglob("*") if p.is_file()]
    for p in obj:
        p.write_text("tampered")
    assert "corrupted" in fails(capsys, "checkout", first)


def test_branch_and_checkout_outside_repository(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert "Not a MiniGit repository" in fails(capsys, "branch")
    assert "Not a MiniGit repository" in fails(capsys, "checkout", "main")