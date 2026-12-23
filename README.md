<div align="center">
 
<img src="FocusCatch.ico" alt="FocusCatch icon" width="96">
 
# FocusCatch
 
**A local study journal and focus timer, built with Python and Flet.**
 
No account. No server. Your journal stays on your device.
 
[Quick start](#-quick-start) • [Features](#-features) • [Your data](#-your-data) • [Build](#-build) • [Tests](#-tests)
 
</div>
 
---
 
## ✨ Features
 
| | What you can do |
|---|---|
| ⏱️ **Focus** | Start, pause, resume and stop a timer for a subject |
| 📓 **Journal** | Pick a day, add sessions by hand, review or delete them |
| 📚 **Subjects** | Add, rename and delete subjects, each with one of 30 icons |
| 📊 **Stats** | View Day, Week, Month and Year charts with a per-subject breakdown |
| ⚙️ **Settings** | Gregorian or Shamsi calendar; System, Light or Dark theme; focus sounds |
| 💾 **Backups** | Export and import your journal as CSV |
 
<details>
<summary><b>How the timer, idle time and stats work</b></summary>
 
### Timer
- Pause time is not counted as study time.
- The timer is saved on each change, so it stays running or paused after you close the app.
- **Stop & save** writes one session, dated to the local day it started.
- Start, pause, resume and stop can play a short sound.
 
### Journal
- Manual sessions can be from 1 second to 24 hours long.
- Today's header compares saved study time with yesterday's and shows a cat reaction.
 
### Idle time
- Only paused time counts as idle. Resuming or stopping ends the pause.
- Idle time is split at local midnight and is not included in study totals.
- It appears on Focus, Journal and Stats → Day.
 
### Subjects
- Deleted subjects leave the selectors but keep their history.
- Reusing a deleted name creates a new subject.
- Stop a subject's timer before deleting the subject.
 
### Calendars
- Gregorian weeks run Monday to Sunday.
- Shamsi weeks run Saturday to Friday, and Shamsi years start on 1 Farvardin.
- Changing the calendar affects display and date entry, not stored dates.
 
</details>
 
---
 
## 🚀 Quick start
 
You need **Python 3.11 or newer**. Installing dependencies needs internet access. Run these commands from the repository folder.
 
### Windows (PowerShell)
 
```powershell
# 1. Create a virtual environment
py -3.11 -m venv .venv
 
# 2. Install dependencies
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install flet==1.1.4 flet-audio==1.1.4 jdatetime==6.1.1
 
# 3. Run the app
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\flet.exe run
```
 
You can also start the desktop window with `.\.venv\Scripts\python.exe src\main.py`.
 
### macOS / Linux
 
Create the environment with `python3.11 -m venv .venv`, then use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.
 
<details>
<summary><b>Install with uv instead</b></summary>
 
```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -r pyproject.toml
```
 
</details>
 
Versions are pinned in `pyproject.toml`; there is no lock file.
 
> `src/first_screen.py` is a standalone date-arrow screen for checking Flet itself. It does not open the journal.
 
---
 
## 🗂️ Your data
 
### Where it is stored
 
| Platform | Location |
|---|---|
| Windows | `%LOCALAPPDATA%\FocusCatch\focuscatch.csv`, with `settings.json` beside it |
| Android | Private app storage: `FLET_APP_STORAGE_DATA/FocusCatch`, or `data/FocusCatch` in the application support directory |
| Other | Flet's application documents directory, unless `FLET_APP_STORAGE_DATA` is set |
 
The Android app (`app.focuscatch.mobile`) does not request shared storage permissions.
 
**Coming from StudyCatch?** On Windows, if there is no FocusCatch journal on first launch, the app copies a valid journal and settings from `%LOCALAPPDATA%\StudyCatch\` (when they exist). The originals stay in place.
 
### Export and import
 
- **Export** writes a new CSV of subjects and completed sessions. A live timer is left out. Windows asks for a folder; Android opens the system save dialog.
- **Import** merges an unmodified FocusCatch or StudyCatch export after validating it. A `Backups/before-import-*.csv` file is saved first.
 
<details>
<summary><b>Import rules</b></summary>
 
- New IDs are added and repeated sessions are skipped.
- For a subject you already have, this device's name and icon are kept.
- A file that still contains a live timer is rejected.
- Conflicting session IDs, or duplicate active names under different IDs, reject the whole import.
 
</details>
 
> [!WARNING]
> Don't edit the journal or its checksum in a spreadsheet. The journal is a UTF-8 CSV with `subject`, `session`, optional `timer` / `idle` rows and a final `sha256` row. A damaged, truncated or mismatched file blocks writes.
 
---
 
## 📦 Build
 
<details>
<summary><b>🪟 Windows executable</b></summary>
 
### Steps
1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11.
2. Close any running FocusCatch window.
3. Double-click `build.bat`, or run it from a terminal.
 
### What it does
- Creates `.venv` if needed and installs the runtime and `dev` packages (`flet[all]`, PyInstaller).
- Runs `tools/build_windows.py`, which packs `tools/windows.py` using [Flet pack](https://docs.flet.dev/publish/using-pyinstaller/) with PyInstaller.
- Checks that the result is a GUI executable.
- Installs it to `%LOCALAPPDATA%\Programs\FocusCatch\FocusCatch.exe` and creates a desktop shortcut.
 
The build does not use `flet build windows`, Visual Studio or Flutter. It is unsigned, and it does not delete your journal folder or APK output.
 
</details>
 
<details>
<summary><b>🤖 Android APK</b></summary>
 
### Steps
 
1. Install the dependencies, including the `dev` group:
 
   ```powershell
   uv pip install --python .venv\Scripts\python.exe -r pyproject.toml --group dev
   ```
 
2. Double-click `build_apk.bat`, or run `tools/build_android.py` with the virtual environment's Python.
 
The verified APK is written to `build/apk/FocusCatch.apk`.
 
### First build
- It needs internet access and enough disk space. Flet can download Flutter, JDK 17 and the Android SDK into your user profile.
- Set `FOCUSCATCH_BUILD_HOME` to keep these tools and the Gradle and Pub caches in one folder.
- On Windows, enable Developer Mode if the build reports missing symlink support.
 
### What the script checks
It copies `src` to a temporary folder without journal files, runs `flet build apk`, then verifies the APK signature, package ID `app.focuscatch.mobile`, label `FocusCatch` and the absence of shared storage permissions.
 
### Signing
Without an upload keystore, Flet signs with a debug key for local testing. That APK is not a Play Store release. Keep keystores, passwords and `key.properties` out of the repository.
 
### Install on a phone
Copy the APK to your phone and open it from Files. Allow installs from that file manager only while installing, then turn the permission off. Updates need the same signing key and a higher `build_number` in `pyproject.toml`.
 
### Official docs
[Android guide](https://docs.flet.dev/publish/android/) • [Build configuration](https://docs.flet.dev/publish/) • [Storage paths](https://docs.flet.dev/services/storagepaths/) • [File picker](https://docs.flet.dev/services/filepicker/)
 
</details>
 
<details>
<summary><b>🎨 Regenerate artwork and sounds</b></summary>
 
- `tools/artwork.py` regenerates the illustrations, icon and `FocusCatch.ico` from the two original PNG stickers. It needs Pillow.
- `tools/chimes.py` regenerates the four WAV cues using only the standard library.
 
</details>
 
---
 
## 🧪 Tests
 
From the repository folder:
 
```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\desktop.py flow 375
.\.venv\Scripts\python.exe tests\desktop.py stats 356 Dark
.\.venv\Scripts\python.exe tests\desktop.py solar 356 Light
```
 
Unit tests use temporary folders. Desktop checks open and close native windows with temporary data and write preview images to `build/previews`.
 
<details>
<summary><b>Desktop test options and other tools</b></summary>
 
- `tests/desktop.py flow` invokes Flet callbacks.
- Other preview names: `first`, `empty`, `journal`, `subjects`, `focus`, `paused`, `behind`, `year`, `icons`, `single`, `many`, `no-stats`.
- The number is the requested window width. An optional last word sets the theme.
 
| Script | Purpose |
|---|---|
| `tests/packaged.py` | Checks an installed Windows executable using a temporary Local AppData folder |
| `tools/benchmark.py` | Times journal open, save and totals on temporary journals |
| `tools/check_journal.py` | Validates the Windows journal and prints a summary without writing |
 
</details>
