import os
from datetime import datetime, timezone

from git import InvalidGitRepositoryError, Repo


def _open(snapshot_dir: str) -> Repo:
    os.makedirs(snapshot_dir, exist_ok=True)
    try:
        return Repo(snapshot_dir)
    except InvalidGitRepositoryError:
        return Repo.init(snapshot_dir)


def commit(snapshot_dir: str, filename: str, content: str) -> str | None:
    repo = _open(snapshot_dir)
    fpath = os.path.join(snapshot_dir, filename)
    with open(fpath, 'w', encoding='utf-8') as f:
        f.write(content)

    repo.index.add([filename])

    # Nothing to commit if HEAD exists and index matches it
    has_changes = not repo.head.is_valid() or bool(repo.index.diff('HEAD'))
    if not has_changes:
        return None

    now = datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    c = repo.index.commit(f"snapshot {now}")
    return c.hexsha


def log(snapshot_dir: str) -> list[dict]:
    repo = _open(snapshot_dir)
    if not repo.head.is_valid():
        return []
    return [
        {
            'sha': c.hexsha[:8],
            'full_sha': c.hexsha,
            'message': c.message.strip(),
            'date': datetime.fromtimestamp(c.committed_date, tz=timezone.utc).strftime(
                '%Y-%m-%d %H:%M:%S UTC'
            ),
        }
        for c in repo.iter_commits()
    ]


def get_snapshot_text(snapshot_dir: str, ref: str, filename: str) -> str:
    repo = _open(snapshot_dir)
    try:
        blob = repo.commit(ref).tree[filename]
    except KeyError:
        raise FileNotFoundError(
            f"'{filename}' not found in commit '{ref}'. "
            "Run 'scan' at least once before using 'diff'."
        )
    return blob.data_stream.read().decode('utf-8')
