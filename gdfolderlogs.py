import argparse
import os
import sys
import tomllib

import repo as repo_mod
from differ import diff
from scanner import scan
from snapshot import deserialize, serialize

DEFAULT_CONFIG = 'config.toml'


def load_config(path: str) -> dict:
    with open(path, 'rb') as f:
        return tomllib.load(f)


def cmd_scan(cfg: dict) -> None:
    root = cfg['scan']['root']
    snap_dir = cfg['scan']['snapshot_dir']
    snap_file = cfg['scan']['snapshot_filename']
    excl_paths = cfg.get('exclusions', {}).get('paths', [])
    excl_patterns = cfg.get('exclusions', {}).get('patterns', [])

    print(f"Scanning: {root}")
    entries = scan(root, excl_paths, excl_patterns)
    print(f"  {len(entries):,} entries found.")

    sha = repo_mod.commit(snap_dir, snap_file, serialize(entries))
    if sha:
        print(f"Snapshot committed: {sha[:8]}")
    else:
        print("No changes since last snapshot — nothing committed.")


def cmd_log(cfg: dict) -> None:
    snap_dir = cfg['scan']['snapshot_dir']
    commits = repo_mod.log(snap_dir)
    if not commits:
        print("No snapshots yet. Run 'scan' first.")
        return
    for c in commits:
        print(f"{c['sha']}  {c['date']}  {c['message']}")


def cmd_diff(cfg: dict, ref1: str, ref2: str) -> None:
    snap_dir = cfg['scan']['snapshot_dir']
    snap_file = cfg['scan']['snapshot_filename']

    try:
        text_a = repo_mod.get_snapshot_text(snap_dir, ref1, snap_file)
        text_b = repo_mod.get_snapshot_text(snap_dir, ref2, snap_file)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    entries_a = deserialize(text_a)
    entries_b = deserialize(text_b)
    added, removed, modified = diff(entries_a, entries_b)

    if not added and not removed and not modified:
        print("No changes between the two snapshots.")
        return

    if removed:
        print(f"\n--- REMOVED ({len(removed)}) ---")
        for e in sorted(removed, key=lambda x: x.path):
            label = 'dir' if e.kind == 'D' else 'file'
            print(f"  [{label}] {e.path}")

    if added:
        print(f"\n+++ ADDED ({len(added)}) +++")
        for e in sorted(added, key=lambda x: x.path):
            label = 'dir' if e.kind == 'D' else 'file'
            print(f"  [{label}] {e.path}  ({e.size:,} bytes, {e.mtime})")

    if modified:
        print(f"\n~~~ MODIFIED ({len(modified)}) ~~~")
        for a, b in sorted(modified, key=lambda x: x[0].path):
            label = 'dir' if b.kind == 'D' else 'file'
            print(f"  [{label}] {b.path}")
            if a.size != b.size:
                print(f"         size:  {a.size:,} → {b.size:,} bytes")
            if a.mtime != b.mtime:
                print(f"         mtime: {a.mtime} → {b.mtime}")

    print(
        f"\nSummary: {len(added)} added, {len(removed)} removed, {len(modified)} modified"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description='gdfolderlogs — drive snapshot & diff tool'
    )
    parser.add_argument('--config', default=DEFAULT_CONFIG, help='Path to config.toml')
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('scan', help='Scan drive and commit a snapshot')
    sub.add_parser('log', help='List all snapshots')

    diff_p = sub.add_parser('diff', help='Compare two snapshots')
    diff_p.add_argument('ref1', help='Older commit hash (or HEAD~N)')
    diff_p.add_argument('ref2', help='Newer commit hash (or HEAD)')

    args = parser.parse_args()

    if not os.path.exists(args.config):
        print(f"Config file not found: {args.config}", file=sys.stderr)
        print("Copy config.toml.example to config.toml and edit it.", file=sys.stderr)
        sys.exit(1)

    cfg = load_config(args.config)

    if args.command == 'scan':
        cmd_scan(cfg)
    elif args.command == 'log':
        cmd_log(cfg)
    elif args.command == 'diff':
        cmd_diff(cfg, args.ref1, args.ref2)


if __name__ == '__main__':
    main()
