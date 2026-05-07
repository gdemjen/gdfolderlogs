import argparse
import os
import threading
import tkinter as tk
import tomllib
from tkinter import messagebox, ttk

import repo as repo_mod
from differ import diff
from scanner import scan
from snapshot import deserialize, serialize

DEFAULT_CONFIG = 'config.toml'


def _fmt_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    size_f = size / 1024
    if size_f < 1024:
        return f"{size_f:.1f} KB"
    size_f /= 1024
    if size_f < 1024:
        return f"{size_f:.1f} MB"
    size_f /= 1024
    return f"{size_f:.1f} GB"


class App(tk.Tk):
    def __init__(self, config_path: str) -> None:
        super().__init__()
        self.title("gdfolderlogs")
        self.geometry("1280x720")
        self.minsize(800, 500)

        self.config_path = config_path
        self.cfg: dict | None = None
        self._load_config()
        self._build_ui()
        self._refresh_log()

    # ── config ────────────────────────────────────────────────────────────────

    def _load_config(self) -> None:
        try:
            with open(self.config_path, 'rb') as f:
                self.cfg = tomllib.load(f)
        except FileNotFoundError:
            self.cfg = None

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._build_toolbar()
        self._build_panes()
        self._build_statusbar()

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self, padding=(4, 4))
        bar.pack(side=tk.TOP, fill=tk.X)

        ttk.Button(bar, text="Scan",    command=self._cmd_scan,    width=10).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="Compare", command=self._cmd_compare, width=10).pack(side=tk.LEFT, padx=2)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(bar, text="Refresh", command=self._refresh_log, width=8).pack(side=tk.LEFT, padx=2)

        cfg_label = self.config_path if self.cfg else f"{self.config_path}  [NOT FOUND]"
        ttk.Label(bar, text=f"Config: {cfg_label}", foreground='gray').pack(side=tk.RIGHT, padx=8)

    def _build_panes(self) -> None:
        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 2))

        # ── Left: snapshot log ────────────────────────────────────────────────
        left = ttk.LabelFrame(paned, text="Snapshots", padding=4)
        paned.add(left, weight=1)

        self.log_tree = ttk.Treeview(left, columns=('date', 'sha'),
                                     show='headings', selectmode='extended')
        self.log_tree.heading('date', text='Date (UTC)')
        self.log_tree.heading('sha',  text='Hash')
        self.log_tree.column('date', width=175, stretch=True)
        self.log_tree.column('sha',  width=70,  stretch=False)

        vsb = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.log_tree.yview)
        self.log_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_tree.pack(fill=tk.BOTH, expand=True)

        self.log_tree.bind('<<TreeviewSelect>>', self._on_log_select)

        # ── Right: file / diff view ───────────────────────────────────────────
        right = ttk.LabelFrame(paned, text="Contents", padding=4)
        paned.add(right, weight=4)

        self.panel_label = ttk.Label(
            right, text="Select a snapshot from the list.", foreground='gray')
        self.panel_label.pack(anchor='w', pady=(0, 4))

        self.file_tree = ttk.Treeview(
            right,
            columns=('type', 'size', 'mtime'),
            show='tree headings',
        )
        self.file_tree.heading('#0',    text='Name',           anchor='w')
        self.file_tree.heading('type',  text='T',              anchor='center')
        self.file_tree.heading('size',  text='Size',           anchor='e')
        self.file_tree.heading('mtime', text='Modified (UTC)', anchor='w')
        self.file_tree.column('#0',    width=440, stretch=True)
        self.file_tree.column('type',  width=30,  stretch=False, anchor='center')
        self.file_tree.column('size',  width=90,  stretch=False, anchor='e')
        self.file_tree.column('mtime', width=160, stretch=False)

        self.file_tree.tag_configure('added',    background='#d4edda')          # green
        self.file_tree.tag_configure('removed',  background='#f8d7da')          # red
        self.file_tree.tag_configure('modified', background='#fff3cd')          # yellow
        self.file_tree.tag_configure('dir',      foreground='#0055aa')          # blue
        self.file_tree.tag_configure('section',  font=('TkDefaultFont', 9, 'bold'))

        xsb = ttk.Scrollbar(right, orient=tk.HORIZONTAL, command=self.file_tree.xview)
        ysb = ttk.Scrollbar(right, orient=tk.VERTICAL,   command=self.file_tree.yview)
        self.file_tree.configure(xscrollcommand=xsb.set, yscrollcommand=ysb.set)
        ysb.pack(side=tk.RIGHT,  fill=tk.Y)
        xsb.pack(side=tk.BOTTOM, fill=tk.X)
        self.file_tree.pack(fill=tk.BOTH, expand=True)

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self, relief='sunken')
        bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(bar, textvariable=self.status_var, anchor='w',
                  padding=(6, 2)).pack(fill=tk.X)

    # ── Snapshot log ──────────────────────────────────────────────────────────

    def _refresh_log(self) -> None:
        if not self.cfg:
            self._set_status("Config file not found — cannot load snapshots.")
            return
        self.log_tree.delete(*self.log_tree.get_children())
        commits = repo_mod.log(self.cfg['scan']['snapshot_dir'])
        for c in commits:
            self.log_tree.insert('', 'end', iid=c['full_sha'],
                                 values=(c['date'], c['sha']))
        n = len(commits)
        self._set_status(f"{n} snapshot{'s' if n != 1 else ''} available.")

    # ── Scan ──────────────────────────────────────────────────────────────────

    def _cmd_scan(self) -> None:
        if not self.cfg:
            messagebox.showerror("Error", f"Config file not found: {self.config_path}")
            return
        self._set_status("Scanning…")
        self.configure(cursor='wait')
        threading.Thread(target=self._do_scan, daemon=True).start()

    def _do_scan(self) -> None:
        try:
            cfg = self.cfg
            entries = scan(
                cfg['scan']['root'],
                cfg.get('exclusions', {}).get('paths', []),
                cfg.get('exclusions', {}).get('patterns', []),
            )
            sha = repo_mod.commit(
                cfg['scan']['snapshot_dir'],
                cfg['scan']['snapshot_filename'],
                serialize(entries),
            )
            if sha:
                msg = f"Scan complete: {len(entries):,} entries. Committed {sha[:8]}."
            else:
                msg = f"Scan complete: {len(entries):,} entries. No changes since last snapshot."
            self.after(0, lambda: self._scan_done(msg))
        except Exception as exc:
            self.after(0, lambda: self._scan_failed(str(exc)))

    def _scan_done(self, msg: str) -> None:
        self.configure(cursor='')
        self._set_status(msg)
        self._refresh_log()

    def _scan_failed(self, err: str) -> None:
        self.configure(cursor='')
        self._set_status("Scan failed.")
        messagebox.showerror("Scan error", err)

    # ── Snapshot view ─────────────────────────────────────────────────────────

    def _on_log_select(self, _event) -> None:
        selected = self.log_tree.selection()
        if len(selected) == 1:
            self._show_snapshot(selected[0])

    def _show_snapshot(self, sha: str) -> None:
        try:
            text = repo_mod.get_snapshot_text(
                self.cfg['scan']['snapshot_dir'],
                sha,
                self.cfg['scan']['snapshot_filename'],
            )
            entries = deserialize(text)
            self.panel_label.config(
                text=f"Snapshot  {sha[:8]}  ·  {len(entries):,} entries",
                foreground='black',
            )
            self._populate_tree(entries)
            self._set_status(f"{len(entries):,} entries in snapshot {sha[:8]}.")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _populate_tree(self, entries) -> None:
        self.file_tree.delete(*self.file_tree.get_children())
        inserted: dict[str, str] = {}  # normcase(path) -> treeview iid

        # Entries are pre-sorted by path, so parents always appear before children.
        for e in entries:
            norm_parent = os.path.normcase(os.path.dirname(e.path))
            parent_iid = inserted.get(norm_parent, '')
            size_str = _fmt_size(e.size) if e.kind == 'F' else ''
            tags = ('dir',) if e.kind == 'D' else ()
            iid = self.file_tree.insert(
                parent_iid, 'end',
                text=os.path.basename(e.path) or e.path,
                values=(e.kind, size_str, e.mtime),
                tags=tags,
            )
            inserted[os.path.normcase(e.path)] = iid

    # ── Diff view ─────────────────────────────────────────────────────────────

    def _cmd_compare(self) -> None:
        selected = self.log_tree.selection()
        if len(selected) != 2:
            messagebox.showinfo(
                "Compare",
                "Select exactly 2 snapshots to compare.\n(Hold Ctrl and click two rows.)",
            )
            return
        # Log shows newest-first; lower index = newer snapshot
        all_items = list(self.log_tree.get_children())
        s0, s1 = sorted(selected, key=lambda x: all_items.index(x))
        self._show_diff(ref_old=s1, ref_new=s0)

    def _show_diff(self, ref_old: str, ref_new: str) -> None:
        try:
            snap_dir  = self.cfg['scan']['snapshot_dir']
            snap_file = self.cfg['scan']['snapshot_filename']
            text_a = repo_mod.get_snapshot_text(snap_dir, ref_old, snap_file)
            text_b = repo_mod.get_snapshot_text(snap_dir, ref_new, snap_file)
            added, removed, modified = diff(deserialize(text_a), deserialize(text_b))

            self.panel_label.config(
                text=(f"Diff  {ref_old[:8]} -> {ref_new[:8]}  ·  "
                      f"+{len(added)} added  -{len(removed)} removed  ~{len(modified)} modified"),
                foreground='black',
            )
            self._populate_diff(added, removed, modified)
            self._set_status(
                f"Diff {ref_old[:8]} -> {ref_new[:8]}: "
                f"{len(added)} added, {len(removed)} removed, {len(modified)} modified."
            )
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _populate_diff(self, added, removed, modified) -> None:
        self.file_tree.delete(*self.file_tree.get_children())

        if not added and not removed and not modified:
            self.file_tree.insert('', 'end', text="No changes between the two snapshots.")
            return

        if removed:
            sec = self.file_tree.insert('', 'end', text=f"REMOVED  ({len(removed)})",
                                        tags=('section',), open=True)
            for e in sorted(removed, key=lambda x: x.path):
                self.file_tree.insert(sec, 'end',
                    text=e.path,
                    values=(e.kind, _fmt_size(e.size) if e.kind == 'F' else '', e.mtime),
                    tags=('removed',))

        if added:
            sec = self.file_tree.insert('', 'end', text=f"ADDED  ({len(added)})",
                                        tags=('section',), open=True)
            for e in sorted(added, key=lambda x: x.path):
                self.file_tree.insert(sec, 'end',
                    text=e.path,
                    values=(e.kind, _fmt_size(e.size) if e.kind == 'F' else '', e.mtime),
                    tags=('added',))

        if modified:
            sec = self.file_tree.insert('', 'end', text=f"MODIFIED  ({len(modified)})",
                                        tags=('section',), open=True)
            for a, b in sorted(modified, key=lambda x: x[0].path):
                row = self.file_tree.insert(sec, 'end',
                    text=b.path,
                    values=(b.kind, _fmt_size(b.size), b.mtime),
                    tags=('modified',))
                if a.size != b.size:
                    self.file_tree.insert(row, 'end',
                        text=f"size:   {_fmt_size(a.size)}  ->  {_fmt_size(b.size)}")
                if a.mtime != b.mtime:
                    self.file_tree.insert(row, 'end',
                        text=f"mtime:  {a.mtime}  ->  {b.mtime}")

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _set_status(self, msg: str) -> None:
        self.status_var.set(msg)


def main() -> None:
    parser = argparse.ArgumentParser(description='gdfolderlogs — tkinter GUI')
    parser.add_argument('--config', default=DEFAULT_CONFIG,
                        help='Path to config.toml')
    args = parser.parse_args()
    App(args.config).mainloop()


if __name__ == '__main__':
    main()
