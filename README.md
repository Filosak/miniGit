# MiniGit

A simplified version control system written in Python. MiniGit tracks changes in a project directory, creates commits, shows history and restores older versions of files. It is controlled from the command line and stores its data in a hidden `.minigit` directory.

File contents are stored by their SHA-256 hash, so identical content is saved only once and corrupted data can be detected.

## Installation

Requires Python 3.13+.

```bash
git clone https://github.com/Filosak/miniGit.git
cd miniGit
uv sync
```

## Usage

```bash
python -m minigit init                      # create a repository
python -m minigit status                    # show changed, new and deleted files
python -m minigit add main.py utils.py      # stage files
python -m minigit commit -m "First version" # create a commit
python -m minigit log                       # show commit history
python -m minigit diff main.py              # show changes in a text file
python -m minigit branch feature            # create a branch
python -m minigit checkout 410af82          # restore an older commit or switch branch
python -m minigit verify                    # check for corrupted or missing objects
```

## Example

```text
$ python -m minigit init
Initialized empty MiniGit repository in /home/user/project/.minigit

$ python -m minigit verify
OK: all objects are valid
```

## Repository structure

```text
.minigit/
  HEAD            # current branch, e.g. "ref: refs/main"
  index.json      # staging area: file path -> object hash
  refs/main       # ID of the last commit on the branch
  commits/        # commit metadata as JSON
  objects/        # file contents stored by hash (objects/2c/f24d...)
```

## Tests

```bash
python -m pytest
```

## Documentation

- [CONTRIBUTING.md](CONTRIBUTING.md): team rules for branches, commits and code style
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used in the project