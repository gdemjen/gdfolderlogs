from scanner import Entry


def diff(
    entries_a: list[Entry],
    entries_b: list[Entry],
) -> tuple[list[Entry], list[Entry], list[tuple[Entry, Entry]]]:
    map_a = {e.path: e for e in entries_a}
    map_b = {e.path: e for e in entries_b}

    added = [e for path, e in map_b.items() if path not in map_a]
    removed = [e for path, e in map_a.items() if path not in map_b]
    modified = [
        (map_a[path], e)
        for path, e in map_b.items()
        if path in map_a and (map_a[path].size != e.size or map_a[path].mtime != e.mtime)
    ]

    return added, removed, modified
