# AI Usage

All team members used AI tools during the project. This document lists the tools, what they helped us with, and a case where an AI suggestion was wrong and we had to change it. The team is responsible for the correctness of the whole code and every member can explain the parts they wrote.

## AI tools we used

| Model | What it was used for |
|---|---|
| GPT-6 Luna | questions about the project structure, recommendations for writing code, generating parts of the code, fixing shortcomings and bugs in existing code |
| Claude Sonnet 5.5 | explaining existing code, checking the repository against the assignment |
| Claude Sonnet 5.5 | questions while working on the project |
| Claude Opus 5.5, Claude Sonnet 5.5 | Opus 5.5 for architecture (design of the object storage, repository initialisation and root detection, integrity check), documentation; Sonnet 5.5 for writing and reviewing code and tests |

### Example of AI-assisted code

part of `cmd_status` in `cli.py`, which shows staged files in their own section and removes them from the other sections:

```python
staged = sorted(Index().index)
modified = [path for path in status.modified if path not in staged]
untracked = [path for path in status.new if path not in staged]
sections = (
    ("Staged", staged),
    ("Modified", modified),
    ("Untracked", untracked),
    ("Deleted", status.deleted),
)
```

## What AI helped us with

- **Project structure and design** – splitting the program into modules and discussing design decisions, e.g. choosing hashing algorithm
- **Writing code** – suggestions and generated parts of code, which we then adapted to our project and covered with tests
- **Finding and fixing bugs** – reviewing existing code and suggesting fixes
- **Checking the project against the assignment** – finding required features and error cases that were still missing
- **Understanding the code of others** – explanations of parts written by other members, so that everyone understands the whole solution
- **Documentation and presentation** – drafts of the README and of the slides, which we checked against the real program

## Where AI was not AIing

### A commit stored only the changes, not the whole project
- **AI suggestion:** `create_commit` saved into the new commit only the files from the staging area (`index.json`), i.e. only what had changed since the previous commit.
- **Problem:** this worked for creating commits, but not for going back to an older version. A commit did not describe the whole project, so `checkout` of such a commit did not know about files that had been committed earlier and had not changed. It treated them as files that do not belong to the commit and deleted them from the working directory. To restore a version, we would have had to go back through the whole history and put the changes together.
- **What we did:** we changed the design so that every commit is a full snapshot. A new commit loads the file map of its parent commit and updates it with the staged files:

  ```python
  snapshot = load_commit_files(repo_root, parent_id)
  snapshot.update(files)
  ```

  Thanks to content-addressed storage this does not duplicate any data: unchanged files only point to objects that already exist. `checkout` now needs to read a single commit to restore the whole project. We added tests for a second commit and for checking out an older commit.

## How we worked with AI

- AI was a helper, not a replacement: the core logic (object storage, commits, staging area, branches, checkout) was designed by us.
- AI suggestions were reviewed by the person who used them.
- Code had to pass all tests, and new behaviour got new tests.
- We always checked AI output against the real program and the assignment.
