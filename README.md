# FocusCatch

FocusCatch is a local study journal and focus timer built with Python and Flet.
Journals stay on the device. No account or server is required. Installing
dependencies and building an Android APK do need internet access.

## Features

- **Subjects:** Add, rename or delete a subject and choose one of 30 icons.
  Deleted subjects leave the selectors and keep their history. Reusing a name
  creates a new subject. Stop a subject's timer before deleting it.
- **Journal:** Pick a calendar day, log a manual session from 1 second to
  24 hours, and review or delete that day's sessions. Today's header compares
  saved study time with yesterday and shows a cat reaction. Idle time is listed
  separately and is not included in study totals.
- **Focus:** Start, pause, resume and stop a timer for one subject. Pause time
  is excluded from the study clock. The timer is stored on each change, so a
  running session stays running and a paused session stays paused after the
  app is closed. **Stop & save** writes one session on the start day's local
  date. Start, pause, resume and stop can play a short sound.
- **Idle:** Only paused time counts as idle. Resume or stop ends the pause.
  Idle is split across local midnights and shown on Focus, Journal and
  Stats → Day.
- **Stats:** Day, Week, Month and Year views with a bar chart, session count
  and a per-subject breakdown. Gregorian weeks run Monday–Sunday. Shamsi weeks
  run Saturday–Friday, and Shamsi years start on 1 Farvardin.
- **Settings:** Gregorian or Shamsi calendar, System / Light / Dark appearance,
  and a Focus sounds switch. Calendar changes affect display and date entry,
  not the stored dates.
- **Backups:** Export a CSV of subjects and completed sessions. Import merges
  a FocusCatch or StudyCatch export after validation. A live timer is omitted
  from exports.

## Requirements

- Python 3.11 or newer
- The packages pinned in `pyproject.toml`: Flet 1.1.4, flet-audio 1.1.4 and
  jdatetime 6.1.1
- Windows desktop builds also need the `dev` dependency group (`flet[all]` and
  PyInstaller) and [uv](https://docs.astral.sh/uv/getting-started/installation/)
  if you use `build.bat`
- Android APK builds need `flet[all]`. The first `flet build apk` can download
  Flutter, JDK 17 and the Android SDK
- Optional: Pillow, to regenerate artwork with `tools/artwork.py`

There is no lock file in this repository. Versions are pinned in
`pyproject.toml`.

## Setup

From the repository folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install flet==1.1.4 flet-audio==1.1.4 jdatetime==6.1.1
```

On macOS or Linux, create the virtual environment with `python3.11 -m venv .venv`
and use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

To install the same pins with uv:

```powershell
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe -r pyproject.toml
```

## Run

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\flet.exe run
```

You can also start the desktop window with:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe src\main.py
```

`src/first_screen.py` is a small standalone date-arrow screen used to check
Flet itself. It does not open the journal.

## Where data is stored

- **Windows:** `%LOCALAPPDATA%\FocusCatch\focuscatch.csv`, with display
  settings in `settings.json` beside it. On first launch, if there is no
  FocusCatch journal, the app copies a valid
  `%LOCALAPPDATA%\StudyCatch\studycatch.csv` and settings when those files
  exist, and leaves the originals in place.
- **Android** (`app.focuscatch.mobile`): private app storage under
  `FLET_APP_STORAGE_DATA/FocusCatch`, or `data/FocusCatch` in the application
  support directory. Shared storage permissions are not requested.
- **Other platforms:** Flet's application documents directory, unless
  `FLET_APP_STORAGE_DATA` is set.

Export writes a new CSV. On Windows the app asks for a folder. On Android it
uses the system save dialog. Import accepts an unmodified FocusCatch or
StudyCatch export, rejects a file that still contains a live timer, and saves
`Backups/before-import-*.csv` before merging. Import adds new IDs, skips
repeated sessions, and keeps this device's name and icon for a subject it
already has. Conflicting session IDs or duplicate active names under different
IDs reject the whole import.

The journal is a UTF-8 CSV with `subject`, `session`, optional `timer` /
`idle` and a final `sha256` row. A damaged, truncated or checksum-mismatched
file blocks writes. Do not edit the checksum in a spreadsheet.

## Windows build

`build.bat` creates `.venv` with uv if needed, installs the pinned runtime and
dev packages, then runs `tools/build_windows.py`.

1. Install uv and Python 3.11 if they are not already available.
2. Close any running FocusCatch window.
3. Double-click `build.bat`, or run it from a terminal.

The Windows build uses [Flet pack](https://docs.flet.dev/publish/using-pyinstaller/)
with PyInstaller. It does not use `flet build windows`, Visual Studio or
Flutter. The script packs `tools/windows.py`, checks that the result is a GUI
executable, installs it to `%LOCALAPPDATA%\Programs\FocusCatch\FocusCatch.exe`
and creates a desktop shortcut. The build is unsigned. It does not delete the
journal folder or APK output.

`tools/artwork.py` regenerates the included illustrations, icon and
`FocusCatch.ico` from the two original PNG stickers. `tools/chimes.py`
regenerates the four WAV cues with the Python standard library.

## Android APK build

1. Install the Windows or other desktop dependencies, including the `dev`
   group so `flet` is available:

```powershell
uv pip install --python .venv\Scripts\python.exe -r pyproject.toml --group dev
```

2. Double-click `build_apk.bat`, or run `tools/build_android.py` with the
   virtual environment's Python.

The script copies `src` into a temporary folder without journal files, runs
`flet build apk`, then checks the APK signature, package ID
`app.focuscatch.mobile`, label `FocusCatch` and the absence of shared storage
permissions. A verified APK is written to `build/apk/FocusCatch.apk`.

By default, Flet downloads Flutter, JDK 17 and the Android SDK into its usual
locations under the user profile. Set `FOCUSCATCH_BUILD_HOME` to another folder
to keep those tools, Gradle and Pub caches together. The first build needs
internet access and enough disk space. On Windows, enable Developer Mode if
the build reports missing symlink support.

Without an upload keystore, Flet signs with a debug key for local testing.
That APK is not a Play Store release. Keep any keystore, passwords and
`key.properties` out of the repository.

Copy the APK to a phone and install it from Files. Allow installs from that
file manager only while installing, then turn the permission off. Future
updates need the same signing key and a higher `build_number` in
`pyproject.toml`.

See the official [Android guide](https://docs.flet.dev/publish/android/),
[build configuration](https://docs.flet.dev/publish/),
[storage paths](https://docs.flet.dev/services/storagepaths/) and
[file picker](https://docs.flet.dev/services/filepicker/) documentation.

## Tests

From the repository folder, with `PYTHONPATH` pointing at `src`:

```powershell
$env:PYTHONPATH = "$PWD\src"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests\desktop.py flow 375
.\.venv\Scripts\python.exe tests\desktop.py stats 356 Dark
.\.venv\Scripts\python.exe tests\desktop.py solar 356 Light
```

The unit tests use temporary folders. The desktop checks open and close native
windows with temporary data and write preview images to `build/previews`.
`tests/desktop.py flow` invokes Flet callbacks. Other preview names include
`first`, `empty`, `journal`, `subjects`, `focus`, `paused`, `behind`, `year`,
`icons`, `single`, `many` and `no-stats`. The number is the requested window
width. An optional last word sets the theme.

`tests/packaged.py` checks an installed Windows executable with a temporary
Local AppData folder. `tools/benchmark.py` times journal open, save and totals
on temporary journals. `tools/check_journal.py` validates the Windows journal
at `%LOCALAPPDATA%\FocusCatch\focuscatch.csv` and prints a summary without
writing.
