"""Desktop app for galbum: pick a Takeout folder, press Start.

Runs the same :func:`galbum.cli.sync` as the CLI on a worker thread and streams
the log into a text pane. Packaged for Windows with PyInstaller (see
``packaging/``), with ExifTool bundled so nothing else needs installing.
"""

import argparse
import logging
import queue
import threading
from pathlib import Path

from . import __version__
from .cli import SyncError, sync

LOG_NAME = "galbum.log"


def build_args(root: Path, *, dry_run: bool, backup: bool, force: bool,
               set_file_dates: bool) -> argparse.Namespace:
    """Build the namespace ``sync()`` expects, mirroring ``galbum sync`` defaults."""
    return argparse.Namespace(
        command="sync",
        path=root,
        folders=None,
        test_only=False,
        dry_run=dry_run,
        force=force,
        backup=backup,
        no_file_dates=not set_file_dates,
        excludes=None,
        retry_failures=False,
        log=root / LOG_NAME,
    )


class _QueueHandler(logging.Handler):
    def __init__(self, q: "queue.Queue[str]"):
        super().__init__(level=logging.INFO)
        self.q = q

    def emit(self, record):
        self.q.put(self.format(record))


def run_sync_logged(args: argparse.Namespace, q: "queue.Queue[str]") -> dict:
    """Run ``sync`` with log lines sent to ``q`` and to ``<root>/galbum.log``.

    Returns the sync result plus an ``"error"`` key (None on success).
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    file_h = logging.FileHandler(args.log, encoding="utf-8")
    file_h.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    queue_h = _QueueHandler(q)
    queue_h.setFormatter(logging.Formatter("%(message)s"))
    root_logger.addHandler(file_h)
    root_logger.addHandler(queue_h)
    try:
        result = sync(args, args.path)
        result["error"] = None
        return result
    except SyncError as e:
        return {"orphans": [], "failures": [], "error": str(e)}
    except Exception as e:  # surface anything unexpected in the window, not a silent crash
        logging.exception("Unexpected error")
        return {"orphans": [], "failures": [], "error": repr(e)}
    finally:
        root_logger.removeHandler(file_h)
        root_logger.removeHandler(queue_h)
        file_h.close()


def main():  # pragma: no cover - interactive
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter.scrolledtext import ScrolledText

    win = tk.Tk()
    win.title(f"galbum {__version__} — Google Takeout metadata fixer")
    win.geometry("820x560")
    win.minsize(600, 400)

    folder = tk.StringVar()
    dry_run = tk.BooleanVar(value=False)
    backup = tk.BooleanVar(value=True)
    force = tk.BooleanVar(value=False)
    file_dates = tk.BooleanVar(value=True)
    status = tk.StringVar(value="Choose the folder you extracted your Google Takeout into.")
    q: "queue.Queue[str]" = queue.Queue()

    frm = ttk.Frame(win, padding=12)
    frm.pack(fill="both", expand=True)

    row = ttk.Frame(frm)
    row.pack(fill="x")
    ttk.Label(row, text="Takeout folder:").pack(side="left")
    ttk.Entry(row, textvariable=folder).pack(side="left", fill="x", expand=True, padx=6)

    def browse():
        d = filedialog.askdirectory(title="Choose your extracted Google Photos folder")
        if d:
            folder.set(d)

    ttk.Button(row, text="Browse…", command=browse).pack(side="left")

    opts = ttk.Frame(frm)
    opts.pack(fill="x", pady=8)
    ttk.Checkbutton(opts, text="Preview only (don't change files)",
                    variable=dry_run).pack(side="left")
    ttk.Checkbutton(opts, text="Keep backup copies (_original)",
                    variable=backup).pack(side="left", padx=12)
    ttk.Checkbutton(opts, text="Set Windows file dates",
                    variable=file_dates).pack(side="left")
    ttk.Checkbutton(opts, text="Re-process already fixed files",
                    variable=force).pack(side="left", padx=12)

    log = ScrolledText(frm, height=20, state="disabled", font=("Consolas", 9))
    log.pack(fill="both", expand=True)

    bottom = ttk.Frame(frm)
    bottom.pack(fill="x", pady=(8, 0))
    ttk.Label(bottom, textvariable=status).pack(side="left", fill="x", expand=True)
    start_btn = ttk.Button(bottom, text="Start")
    start_btn.pack(side="right")

    def append(line: str):
        log.configure(state="normal")
        log.insert("end", line + "\n")
        log.see("end")
        log.configure(state="disabled")

    def pump():
        try:
            while True:
                append(q.get_nowait())
        except queue.Empty:
            pass
        win.after(100, pump)

    def finished(result: dict):
        start_btn.configure(state="normal")
        if result["error"]:
            status.set("Stopped with an error — see the log above.")
            messagebox.showerror("galbum", f"Stopped: {result['error']}")
            return
        msg = "Done."
        if result["orphans"]:
            msg += f" {len(result['orphans'])} file(s) had no metadata (orphans.txt)."
        if result["failures"]:
            msg += f" {len(result['failures'])} file(s) failed (failures.txt)."
        status.set(msg)

    def start():
        root = Path(folder.get().strip())
        if not folder.get().strip() or not root.is_dir():
            messagebox.showwarning("galbum", "Choose an existing folder first.")
            return
        if not dry_run.get() and not backup.get():
            if not messagebox.askokcancel(
                    "galbum",
                    "Files will be modified in place with no backup copy. Continue?"):
                return
        args = build_args(root, dry_run=dry_run.get(), backup=backup.get(),
                          force=force.get(), set_file_dates=file_dates.get())
        start_btn.configure(state="disabled")
        status.set("Working… this can take a while for large libraries.")

        def work():
            result = run_sync_logged(args, q)
            win.after(0, finished, result)

        threading.Thread(target=work, daemon=True).start()

    start_btn.configure(command=start)
    pump()
    win.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
