from scanner import Entry


def serialize(entries: list[Entry]) -> str:
    lines = [f"{e.kind}\t{e.path}\t{e.size}\t{e.mtime}" for e in entries]
    return '\n'.join(lines) + '\n'


def deserialize(text: str) -> list[Entry]:
    entries: list[Entry] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split('\t', 3)
        if len(parts) != 4:
            continue
        kind, path, size, mtime = parts
        entries.append(Entry(kind, path, int(size), mtime))
    return entries
