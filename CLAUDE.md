# gdfolderlogs

## Project Overview

A Python CLI tool that scans a drive or directory, snapshots its file system state (names, sizes, dates) into a versioned text file, and lets you compare any two snapshots to see exactly what changed.

## Core Features

1. **Drive scan** — walks a root directory recursively, recording every file and subdirectory.
2. **Snapshot file** — writes results to a plain-text file (one entry per line) with name, size, and last-modified date.
3. **Exclusion list** — a configurable list of paths/patterns to skip (system directories, hidden folders, etc.).
4. **Git versioning** — each snapshot is committed automatically to a local git repository so history is preserved.
5. **Diff / comparison** — given two git commits (or dates), shows which entries were added, removed, or modified.

## Technology

- **Language:** Python 3.11+
- **Version control:** `gitpython` library (wraps a local git repo)
- **CLI:** `argparse` (standard library)
- **Config:** `config.toml` (TOML via `tomllib` standard library, Python 3.11+)
- **No external dependencies** beyond `gitpython`

## Repository Layout

```
gdfolderlogs/
├── CLAUDE.md
├── config.toml          # user configuration (root path, exclusions, snapshot repo path)
├── gdfolderlogs.py      # main entry point
├── scanner.py           # drive/directory walker
├── snapshot.py          # snapshot file writer/reader
├── differ.py            # diff logic between two snapshots
├── repo.py              # git operations (init, commit, log)
└── snapshots/           # local git repo that stores snapshot .txt files
```

## Configuration (`config.toml`)

```toml
[scan]
root = "D:\\"                        # drive or directory to scan
snapshot_dir = "snapshots"           # relative path to the git-versioned snapshot folder
snapshot_filename = "snapshot.txt"   # filename inside snapshot_dir

[exclusions]
paths = [
    "C:\\Windows",
    "C:\\Program Files",
]
patterns = [
    "*.tmp",
    "pagefile.sys",
    "hiberfil.sys",
]
```

## Snapshot File Format

One line per file system entry, tab-separated:

```
<type>\t<absolute_path>\t<size_bytes>\t<mtime_iso8601>
```

- `type` is `F` (file) or `D` (directory)
- Directories have size `0`
- Lines are sorted by path for stable diffs

Example:

```
D	D:\Projects\foo	0	2026-04-01T10:00:00
F	D:\Projects\foo\main.py	1420	2026-04-01T09:55:12
```

## CLI Usage

```
# Take a snapshot (scan + commit)
python gdfolderlogs.py scan

# List all snapshots (git log)
python gdfolderlogs.py log

# Compare two snapshots by commit hash
python gdfolderlogs.py diff <commit1> <commit2>

# Compare latest snapshot with a specific one
python gdfolderlogs.py diff HEAD <commit>
```

## Module Responsibilities

| Module | Responsibility |
|---|---|
| `gdfolderlogs.py` | Argument parsing, wires modules together |
| `scanner.py` | `os.walk`-based recursive scan, applies exclusion rules |
| `snapshot.py` | Serialize/deserialize scan results to/from the snapshot text format |
| `differ.py` | Parse two snapshot texts, produce added/removed/modified lists |
| `repo.py` | `gitpython` wrapper: init repo if missing, stage file, commit with timestamp message |

## Key Design Decisions

- Snapshot text is sorted and deterministic so git diffs are meaningful.
- The `snapshots/` subdirectory is its own git repo (not a submodule) to keep snapshot history independent of source code history.
- Exclusions are applied during the walk, not as a post-filter, to avoid traversing excluded subtrees.
- `mtime` is stored as ISO 8601 UTC to be portable across timezones.
