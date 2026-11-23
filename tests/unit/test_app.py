"""Tests for the desktop-app plumbing: exiftool resolution, sync() and gui helpers."""

import queue
import sys
from pathlib import Path

import pytest

from galbum.cli import SyncError, _build_parser, sync
from galbum.exiftool import exiftool_cmd
from galbum.gui import build_args, run_sync_logged


class TestExiftoolCmd:
    def test_defaults_to_path_lookup(self, monkeypatch):
        monkeypatch.delenv("GALBUM_EXIFTOOL", raising=False)
        monkeypatch.delattr(sys, "frozen", raising=False)
        assert exiftool_cmd() == "exiftool"

    def test_env_override_wins(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GALBUM_EXIFTOOL", str(tmp_path / "custom.exe"))
        assert exiftool_cmd() == str(tmp_path / "custom.exe")

    @pytest.mark.parametrize("name", ["exiftool.exe", "exiftool"])
    def test_frozen_app_uses_bundled_copy_beside_executable(self, monkeypatch, tmp_path, name):
        monkeypatch.delenv("GALBUM_EXIFTOOL", raising=False)
        bundled = tmp_path / "exiftool" / name
        bundled.parent.mkdir()
        bundled.write_text("")
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
        monkeypatch.setattr(sys, "executable", str(tmp_path / "galbum.exe"))
        assert exiftool_cmd() == str(bundled)

    def test_frozen_app_without_bundle_falls_back_to_path(self, monkeypatch, tmp_path):
        monkeypatch.delenv("GALBUM_EXIFTOOL", raising=False)
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
        monkeypatch.setattr(sys, "executable", str(tmp_path / "galbum.exe"))
        assert exiftool_cmd() == "exiftool"


class TestBuildArgs:
    def test_matches_cli_defaults_for_same_options(self, tmp_path):
        cli = _build_parser().parse_args(["sync", str(tmp_path), "--dry-run", "--backup"])
        gui = build_args(tmp_path, dry_run=True, backup=True, force=False, set_file_dates=True)
        for key in vars(cli):
            if key == "log":
                continue
            assert getattr(gui, key) == getattr(cli, key), key
        assert gui.log == tmp_path / "galbum.log"

    def test_file_dates_off_maps_to_no_file_dates(self, tmp_path):
        args = build_args(tmp_path, dry_run=False, backup=False, force=True, set_file_dates=False)
        assert args.no_file_dates is True
        assert args.force is True


class TestSyncErrors:
    def test_missing_exiftool_raises(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GALBUM_EXIFTOOL", str(tmp_path / "does-not-exist"))
        args = build_args(tmp_path, dry_run=True, backup=True, force=False, set_file_dates=True)
        with pytest.raises(SyncError):
            sync(args, tmp_path)

    def test_gui_runner_reports_error_and_logs_to_queue_and_file(self, monkeypatch, tmp_path):
        monkeypatch.setenv("GALBUM_EXIFTOOL", str(tmp_path / "does-not-exist"))
        args = build_args(tmp_path, dry_run=True, backup=True, force=False, set_file_dates=True)
        q = queue.Queue()
        result = run_sync_logged(args, q)
        assert result["error"] == "exiftool not found"
        lines = []
        while not q.empty():
            lines.append(q.get())
        assert any("exiftool not found" in line for line in lines)
        assert "galbum starting" in (tmp_path / "galbum.log").read_text(encoding="utf-8")
