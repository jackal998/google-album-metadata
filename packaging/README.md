# Windows desktop build

`.github/workflows/windows-app.yml` builds `galbum-app-windows.zip` on a
Windows runner:

1. PyInstaller bundles `galbum.gui` (Python + tkinter + timezonefinder) as a
   windowed app (`--onedir`, so start-up is fast and antivirus false positives
   are rarer than with `--onefile`).
2. The latest 64-bit ExifTool for Windows is downloaded and placed in
   `galbum/exiftool/` beside the app; `galbum.exiftool.exiftool_cmd()` finds it
   there, so users don't install anything.
3. The folder is zipped with `LICENSE`, `THIRD_PARTY_NOTICES.txt` and a
   short `READ ME FIRST.txt`.

Run it from the Actions tab (manual dispatch) or push a tag `app-v*`; the zip
is uploaded as a workflow artifact (kept 30 days). It is deliberately **not**
attached to a public GitHub Release: the packaged app is sold as a convenience
build, while the source stays MIT and free to build yourself.

Build locally on Windows:

```
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --onedir --name galbum --collect-all timezonefinder packaging/galbum_app.py
```

then copy `exiftool.exe` + `exiftool_files\` into `dist\galbum\exiftool\`.
