"""Build on the SDK volume and publish only a verified, signed APK."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

from flet.version import flutter_version


def build_home():
    """Optional cache root. Unset uses Flet's normal Flutter, JDK and SDK locations."""
    configured = os.environ.get("FOCUSCATCH_BUILD_HOME")
    return Path(configured).expanduser() if configured else None


def find_android_sdk(home: Path | None) -> Path:
    candidates = []
    if home is not None:
        candidates.append(home / "Android" / "sdk")
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        value = os.environ.get(key)
        if value:
            candidates.append(Path(value))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Android" / "Sdk")
    candidates.append(Path.home() / "Android" / "sdk")
    for sdk in candidates:
        if (sdk / "build-tools").is_dir():
            return sdk
    raise FileNotFoundError(
        "Android SDK build-tools were not found. Run the APK build once so Flet can "
        "install them, or set ANDROID_HOME / FOCUSCATCH_BUILD_HOME."
    )


def find_java(home: Path | None) -> Path | None:
    roots = []
    if home is not None:
        roots.append(home / "java")
    configured = os.environ.get("JAVA_HOME")
    if configured:
        roots.append(Path(configured))
    roots.append(Path.home() / "java")
    for root in roots:
        if (root / "bin").is_dir() or (root / "bin" / "java.exe").is_file() or (root / "bin" / "java").is_file():
            return root if (root / "bin").is_dir() else root.parent.parent
        if root.is_dir():
            matches = sorted(p for p in root.iterdir() if p.is_dir() and (p / "bin").is_dir())
            if matches:
                return matches[-1]
    return None


def find_flutter(home: Path | None) -> Path | None:
    roots = []
    if home is not None:
        roots.append(home / "flutter" / flutter_version / "bin")
    roots.append(Path.home() / "flutter" / flutter_version / "bin")
    for flutter in roots:
        if flutter.is_dir():
            return flutter
    return None


def build():
    root = Path(__file__).resolve().parents[1]
    config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    app = config["tool"]["flet"]
    home = build_home()
    env = dict(os.environ,
               # Flutter would create both sets of desktop plugin symlinks even for APKs.
               FLUTTER_WINDOWS="false", FLUTTER_LINUX="false",
               PYTHONUTF8="1", FLUTTER_SUPPRESS_ANALYTICS="true")
    stage_parent = None
    if home is not None:
        home.mkdir(parents=True, exist_ok=True)
        sdk = home / "Android" / "sdk"
        java = find_java(home)
        flutter = find_flutter(home)
        env.update(USERPROFILE=str(home), TEMP=str(home), TMP=str(home),
                   GRADLE_USER_HOME=str(home / "gradle"), PUB_CACHE=str(home / "pub"),
                   ANDROID_HOME=str(sdk), ANDROID_SDK_ROOT=str(sdk))
        path_prefix = []
        if flutter is not None:
            path_prefix.append(str(flutter))
        if java is not None:
            env["JAVA_HOME"] = str(java)
            path_prefix.append(str(java / "bin"))
        if path_prefix:
            env["PATH"] = os.pathsep.join([*path_prefix, os.environ["PATH"]])
        stage_parent = home
    # Keep Gradle, plugin sources and intermediate files on the same drive when a cache root is set.
    with tempfile.TemporaryDirectory(dir=stage_parent, prefix="apk-") as folder:
        stage = Path(folder)
        shutil.copy2(root / "pyproject.toml", stage)
        shutil.copytree(root / "src", stage / "src",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.csv", "*.lock"))
        flet = Path(sys.executable).with_name("flet.exe" if os.name == "nt" else "flet")
        subprocess.run([flet, "build", "apk", "--log-format", "plain", "-v"],
                       cwd=stage, env=env, check=True)
        apk = stage / "build" / "apk" / f"{app['artifact']}.apk"
        sdk = find_android_sdk(home)
        tools = max(p.parent for p in (sdk / "build-tools").glob("*/apksigner.bat" if os.name == "nt" else "*/apksigner"))
        signer = tools / ("apksigner.bat" if os.name == "nt" else "apksigner")
        aapt = tools / ("aapt.exe" if os.name == "nt" else "aapt")
        subprocess.run([signer, "verify", "--verbose", apk],
                       env=env, check=True)
        manifest = subprocess.check_output([aapt, "dump", "badging", apk],
                                           env=env, text=True, encoding="utf-8")
        if (f"package: name='{app['bundle_id']}'" not in manifest or
                f"application-label:'{app['product']}'" not in manifest or
                any(f"android.permission.{mode}_EXTERNAL_STORAGE" in manifest
                    for mode in ("READ", "WRITE", "MANAGE"))):
            raise ValueError("Unexpected app identity or shared storage permissions.")
        print(manifest.splitlines()[0])
        destination = root / "build" / "apk" / apk.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
            temporary = Path(tmp.name)
        try:
            shutil.copyfile(apk, temporary)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Verified {destination}")


if __name__ == "__main__":
    build()
