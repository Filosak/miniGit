"""Tests for the command line interface"""

import pytest

from minigit.cli import build_parser, main


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An initialized repository; the current directory is its root."""
    monkeypatch.chdir(tmp_path)
    main(["init"])
    return tmp_path


def run(*argv):
    main(list(argv))


def run_fails(capsys, *argv):
    """Run a command that must exit with code 1 and return its stderr."""
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    assert exc.value.code == 1
    return capsys.readouterr().err


# --- parser -----------------------------------------------------------------

def test_commit_message():
    args = build_parser().parse_args(["commit", "-m", "first"])
    assert args.message == "first"


def test_commit_requires_message():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["commit"])


def test_add_requires_files():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["add"])


def test_add_collects_files():
    args = build_parser().parse_args(["add", "a.py", "b.py"])
    assert args.files == ["a.py", "b.py"]


def test_checkout_requires_target():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["checkout"])


def test_unknown_command():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["nonsense"])


# --- init -------------------------------------------------------------------

def test_init(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["init"])
    assert (tmp_path / ".minigit").is_dir()
    assert "Initialized empty MiniGit repository" in capsys.readouterr().out


def test_init_twice_fails(repo, capsys):
    assert "already exists" in run_fails(capsys, "init")


# --- outside a repository ---------------------------------------------------

@pytest.mark.parametrize(
    "argv", [["status"], ["verify"], ["add", "a.txt"], ["commit", "-m", "m"]]
)
def test_commands_outside_repository(tmp_path, monkeypatch, capsys, argv):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.txt").write_text("x")
    assert "Not a MiniGit repository" in run_fails(capsys, *argv)


# --- add --------------------------------------------------------------------

def test_add_stages_file(repo):
    (repo / "a.txt").write_text("hello")
    run("add", "a.txt")
    assert "a.txt" in (repo / ".minigit" / "index.json").read_text()


def test_add_missing_file(repo, capsys):
    assert run_fails(capsys, "add", "nope.txt").startswith("error:")


def test_add_file_outside_repository(repo, tmp_path_factory, capsys):
    outside = tmp_path_factory.mktemp("outside") / "x.txt"
    outside.write_text("x")
    assert "outside the repository" in run_fails(capsys, "add", str(outside))


def test_add_file_in_subdirectory(repo):
    (repo / "pkg").mkdir()
    (repo / "pkg" / "m.py").write_text("x = 1")
    run("add", "pkg/m.py")
    assert "pkg/m.py" in (repo / ".minigit" / "index.json").read_text()


def test_add_empty_file(repo):
    (repo / "empty.txt").write_text("")
    run("add", "empty.txt")
    run("commit", "-m", "empty")


def test_add_binary_file(repo):
    (repo / "b.bin").write_bytes(bytes(range(256)))
    run("add", "b.bin")
    run("commit", "-m", "binary")


# --- commit -----------------------------------------------------------------

def test_commit_prints_short_id_and_message(repo, capsys):
    (repo / "a.txt").write_text("hello")
    run("add", "a.txt")
    capsys.readouterr()
    run("commit", "-m", "first version")
    out = capsys.readouterr().out
    commit_id = next((repo / ".minigit" / "commits").glob("*.json")).stem
    assert f"commit {commit_id[:7]}" in out
    assert "first version" in out


def test_commit_creates_commit_file_and_updates_branch(repo):
    (repo / "a.txt").write_text("hello")
    run("add", "a.txt")
    run("commit", "-m", "first")
    commits = list((repo / ".minigit" / "commits").glob("*.json"))
    assert len(commits) == 1
    assert (repo / ".minigit" / "refs" / "main").read_text() == commits[0].stem


def test_commit_without_staged_files(repo, capsys):
    assert "no staged files" in run_fails(capsys, "commit", "-m", "empty")


def test_commit_with_blank_message(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    assert "message" in run_fails(capsys, "commit", "-m", "   ")


def test_second_commit_has_parent(repo):
    import json

    (repo / "a.txt").write_text("v1")
    run("add", "a.txt")
    run("commit", "-m", "one")
    first = (repo / ".minigit" / "refs" / "main").read_text()
    (repo / "a.txt").write_text("v2")
    run("add", "a.txt")
    run("commit", "-m", "two")
    second = (repo / ".minigit" / "refs" / "main").read_text()
    data = json.loads((repo / ".minigit" / "commits" / f"{second}.json").read_text())
    assert data["parent_id"] == first


def test_identical_content_is_stored_once(repo):
    (repo / "a.txt").write_text("same")
    (repo / "b.txt").write_text("same")
    run("add", "a.txt", "b.txt")
    objects = [p for p in (repo / ".minigit" / "objects").rglob("*") if p.is_file()]
    assert len(objects) == 1


# --- status -----------------------------------------------------------------

def test_status_untracked(repo, capsys):
    (repo / "utils.py").write_text("x")
    capsys.readouterr()
    run("status")
    out = capsys.readouterr().out
    assert "Untracked:" in out
    assert "    utils.py" in out


def test_status_ignores_minigit_directory(repo, capsys):
    capsys.readouterr()
    run("status")
    assert ".minigit" not in capsys.readouterr().out


def test_status_empty_repository(repo, capsys):
    capsys.readouterr()
    run("status")
    assert "Nothing changed" in capsys.readouterr().out


def test_status_clean_after_commit(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    run("commit", "-m", "one")
    capsys.readouterr()
    run("status")
    assert "Nothing changed" in capsys.readouterr().out


def test_status_modified(repo, capsys):
    (repo / "main.py").write_text("v1")
    run("add", "main.py")
    run("commit", "-m", "one")
    (repo / "main.py").write_text("v2")
    capsys.readouterr()
    run("status")
    out = capsys.readouterr().out
    assert "Modified:" in out and "    main.py" in out


def test_status_deleted(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    run("commit", "-m", "one")
    (repo / "a.txt").unlink()
    capsys.readouterr()
    run("status")
    out = capsys.readouterr().out
    assert "Deleted:" in out and "    a.txt" in out


# --- verify -----------------------------------------------------------------

def test_verify_ok(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    run("commit", "-m", "one")
    capsys.readouterr()
    run("verify")
    assert "OK" in capsys.readouterr().out


def test_verify_detects_corrupted_object(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    obj = next(p for p in (repo / ".minigit" / "objects").rglob("*") if p.is_file())
    obj.write_text("tampered")
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(["verify"])
    captured = capsys.readouterr()
    assert exc.value.code == 1
    assert "corrupted object" in captured.out
    assert "damaged" in captured.err


def test_verify_detects_missing_object(repo, capsys):
    (repo / "a.txt").write_text("x")
    run("add", "a.txt")
    obj = next(p for p in (repo / ".minigit" / "objects").rglob("*") if p.is_file())
    obj.unlink()
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(["verify"])
    captured = capsys.readouterr()
    assert exc.value.code == 1
    assert "missing object" in captured.out

# --- log and diff -----------------------------------------------------------

def commit_file(repo, content, message):
    (repo / "a.txt").write_text(content)
    run("add", "a.txt")
    run("commit", "-m", message)


def test_log_latest_first(repo, capsys):
    commit_file(repo, "v1\n", "one")
    commit_file(repo, "v2\n", "two")
    capsys.readouterr()
    run("log")
    out = capsys.readouterr().out
    assert out.index("two") < out.index("one")


def test_log_detached_head(repo, capsys):
    commit_file(repo, "v1\n", "one")
    first = (repo / ".minigit" / "refs" / "main").read_text()
    commit_file(repo, "v2\n", "two")
    run("checkout", first)
    capsys.readouterr()
    run("log")
    out = capsys.readouterr().out
    assert "one" in out and "two" not in out


@pytest.mark.parametrize("argv", [["diff"], ["diff", "a.txt"]])
def test_diff(repo, capsys, argv):
    commit_file(repo, "v1\n", "one")
    commit_file(repo, "v2\n", "two")
    (repo / "a.txt").write_text("v3")
    capsys.readouterr()
    run(*argv)
    out = capsys.readouterr().out
    assert "-v1\n+v3\n\\ No newline at end of file\n" in out


def test_diff_unknown_file(repo, capsys):
    assert "No such file" in run_fails(capsys, "diff", "nope.txt")

def test_commit_after_removing_a_file(repo, capsys):
    (repo / "a.txt").write_text("a")
    (repo / "b.txt").write_text("b")
    run("add", "a.txt", "b.txt")
    run("commit", "-m", "one")
    (repo / "a.txt").unlink()

    capsys.readouterr()
    run("status")
    assert "Deleted:\n    a.txt" in capsys.readouterr().out

    run("add", "a.txt")
    capsys.readouterr()
    run("status")
    out = capsys.readouterr().out
    assert "Staged:\n    a.txt (deleted)" in out
    assert "Deleted:" not in out

    run("commit", "-m", "remove a")
    capsys.readouterr()
    run("status")
    assert "Nothing changed" in capsys.readouterr().out


def test_renamed_file_is_staged_as_deletion_plus_addition(repo, capsys):
    (repo / "old.txt").write_text("same")
    run("add", "old.txt")
    run("commit", "-m", "one")
    (repo / "old.txt").rename(repo / "new.txt")

    run("add", "old.txt", "new.txt")
    capsys.readouterr()
    run("status")
    out = capsys.readouterr().out
    assert "old.txt (deleted)" in out
    assert "new.txt" in out

    run("commit", "-m", "rename")
    capsys.readouterr()
    run("status")
    assert "Nothing changed" in capsys.readouterr().out