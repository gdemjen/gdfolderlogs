import os
import fnmatch
from datetime import datetime, timezone
from dataclasses import dataclass

# Windows reparse point flag (junctions, symlinks) — value is platform-stable
_REPARSE_POINT = 0x400


@dataclass
class Entry:
    kind: str   # 'F' or 'D'
    path: str
    size: int
    mtime: str  # ISO 8601 UTC


def _mtime_iso(stat_result) -> str:
    return datetime.fromtimestamp(stat_result.st_mtime, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')


def _is_excluded(path: str, excl_paths: list[str], excl_patterns: list[str]) -> bool:
    norm = os.path.normcase(path)
    for ep in excl_paths:
        if norm.startswith(os.path.normcase(ep)):
            return True
    name = os.path.basename(path)
    for pat in excl_patterns:
        if fnmatch.fnmatch(name, pat):
            return True
    return False


def _is_reparse_point(path: str) -> bool:
    # Junction points and symlinks on Windows report WinError 6 when stat'd through
    try:
        attrs = getattr(os.lstat(path), 'st_file_attributes', 0)
        return bool(attrs & _REPARSE_POINT)
    except OSError:
        return True  # can't stat → treat as inaccessible, skip it


def scan(root: str, excl_paths: list[str], excl_patterns: list[str]) -> list[Entry]:
    entries: list[Entry] = []

    for dirpath, dirnames, filenames in os.walk(root, onerror=lambda _: None):
        if _is_excluded(dirpath, excl_paths, excl_patterns):
            dirnames.clear()
            continue

        try:
            st = os.lstat(dirpath)  # lstat: don't follow junctions
            entries.append(Entry('D', dirpath, 0, _mtime_iso(st)))
        except OSError:
            dirnames.clear()  # can't access dir → don't descend either
            continue

        # Remove excluded and reparse-point subdirs so os.walk won't descend into them
        dirnames[:] = [
            d for d in dirnames
            if not _is_excluded(os.path.join(dirpath, d), excl_paths, excl_patterns)
            and not _is_reparse_point(os.path.join(dirpath, d))
        ]

        for fname in filenames:
            fpath = os.path.join(dirpath, fname)
            if _is_excluded(fpath, excl_paths, excl_patterns):
                continue
            try:
                st = os.stat(fpath)
                entries.append(Entry('F', fpath, st.st_size, _mtime_iso(st)))
            except OSError:
                pass

    entries.sort(key=lambda e: os.path.normcase(e.path))
    return entries
