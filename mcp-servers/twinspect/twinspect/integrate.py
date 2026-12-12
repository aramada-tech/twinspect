"""Twinspect from other programs: git difftool / mergetool (INT-01) and the Explorer right-click menu (INT-02).

  twinspect setup git [--global|--local] [--default] [--remove]
      defines the git tool `twinspect` (git difftool -t twinspect, git mergetool -t twinspect); --default also makes it
      git's diff.tool / merge.tool. git waits until the window is closed.
  twinspect setup explorer [--remove] [--registry]   (Windows, the current user only - no administrator rights)
      puts Twinspect in Explorer's right-click "Send to" menu: one small file, Twinspect.cmd, in the user's SendTo
      folder - nothing is written to the registry. Two items sent together are compared at once; one item sent is
      remembered as the left side and the next one sent is compared with it.
      --registry instead adds two entries of its own to the right-click menu ("Twinspect: select as left",
      "Twinspect: compare with the selected left") under HKEY_CURRENT_USER\Software\Classes.
  twinspect pick PATH [PATH2]
      what the menu runs: two paths are compared; one is remembered (~/.twinspect/pick.json, for 10 minutes) and the
      next one opens the compare of both and forgets the first.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # mcp-servers/twinspect
LAUNCHER = os.path.join(os.path.dirname(os.path.dirname(PKG)), "studio", "twinspect_open.pyw")
PICK_TTL = 600
MENU = (("TwinspectLeft", "Twinspect: select as left", "pick"),
        ("TwinspectCompare", "Twinspect: compare with the selected left", "pick"))
CLASSES = ("*", "Directory")


def home() -> str:
    d = os.path.join(os.path.expanduser("~"), ".twinspect")
    os.makedirs(d, exist_ok=True)
    return d


def launch_command(windowed: bool = False) -> list:
    """The program and arguments that start Twinspect's command line from anywhere (git, the registry)."""
    if getattr(sys, "frozen", False):                      # the packed .exe is the command line itself
        return [sys.executable]
    py = sys.executable
    if windowed and os.name == "nt":
        w = os.path.join(os.path.dirname(py), "pythonw.exe")
        py = w if os.path.isfile(w) else py
    return [py, LAUNCHER]


def _sh(s: str) -> str:
    return '"' + s.replace("\\", "/").replace('"', '\\"') + '"'


def git_commands(scope: str = "--global", default: bool = False) -> list:
    """The `git config` calls that define the tool (each a list of arguments)."""
    base = " ".join(_sh(x) for x in launch_command())
    cmds = [["git", "config", scope, "difftool.twinspect.cmd", f'{base} difftool "$LOCAL" "$REMOTE"'],
            ["git", "config", scope, "mergetool.twinspect.cmd",
             f'{base} merge "$BASE" "$LOCAL" "$REMOTE" -o "$MERGED"'],
            ["git", "config", scope, "mergetool.twinspect.trustExitCode", "true"]]
    if default:
        cmds += [["git", "config", scope, "diff.tool", "twinspect"], ["git", "config", scope, "merge.tool", "twinspect"]]
    return cmds


def git_remove_commands(scope: str = "--global") -> list:
    return [["git", "config", scope, "--remove-section", "difftool.twinspect"],
            ["git", "config", scope, "--remove-section", "mergetool.twinspect"]]


def setup_git(scope: str = "--global", default: bool = False, remove: bool = False, run=subprocess.run) -> str:
    if not shutil.which("git") and run is subprocess.run:
        raise OSError("git is not on the PATH")
    cmds = git_remove_commands(scope) if remove else git_commands(scope, default)
    for c in cmds:
        r = run(c, capture_output=True, text=True)
        if r.returncode and not remove:
            raise OSError(f"{' '.join(c[:4])}: {(r.stderr or '').strip()}")
    if remove:
        return "Twinspect removed from git's tools (diff.tool / merge.tool left as they were)."
    return ("Twinspect is a git tool now: git difftool -t twinspect, git mergetool -t twinspect"
            + (" - and git's default diff and merge tool." if default else
               ". Add --default to make it git's default."))


def registry_entries() -> list:
    """(key under HKEY_CURRENT_USER, value name, value) for the right-click menu."""
    cmd = " ".join(f'"{x}"' for x in launch_command(windowed=True))
    out = []
    for cls in CLASSES:
        for key, label, verb in MENU:
            k = rf"Software\Classes\{cls}\shell\{key}"
            out.append((k, "", label))
            out.append((k, "Icon", launch_command(windowed=True)[0]))
            out.append((k + r"\command", "", f'{cmd} {verb} "%1"' + (" --left" if key == "TwinspectLeft" else "")))
    return out


def setup_explorer(remove: bool = False) -> str:
    if os.name != "nt":
        raise OSError("the right-click menu is for Windows Explorer")
    import winreg                                            # noqa: PLC0415 - Windows only
    keys = sorted({k for k, _n, _v in registry_entries()}, key=len, reverse=True)
    if remove:
        for k in keys:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, k)
            except OSError:
                pass
        return "Twinspect removed from the right-click menu."
    for k, name, value in registry_entries():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, k) as h:
            winreg.SetValueEx(h, name, 0, winreg.REG_SZ, value)
    return ("Right-click a file or folder: 'Twinspect: select as left', then on the other one 'Twinspect: compare with "
            "the selected left'. Remove with: twinspect setup explorer --remove")


SENDTO_NAME = "Twinspect.cmd"


def sendto_dir() -> str:
    return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Microsoft", "Windows", "SendTo")


def sendto_script() -> str:
    """The Send To entry: a batch file that starts Twinspect without a window of its own and passes the items on."""
    cmd = " ".join(f'"{x}"' for x in launch_command(windowed=True))
    return ("@echo off\r\n"
            "rem Twinspect in the Send to menu: two items are compared, one is remembered as the left side.\r\n"
            "rem Made by: twinspect setup explorer      Remove with: twinspect setup explorer --remove\r\n"
            f'start "" {cmd} pick %*\r\n')


def setup_sendto(remove: bool = False, folder: str | None = None) -> str:
    """INT-02: Twinspect in the Send to menu (a file in the user's SendTo folder; no registry)."""
    folder = folder or sendto_dir()
    path = os.path.join(folder, SENDTO_NAME)
    if remove:
        if os.path.isfile(path):
            os.remove(path)
        return "Twinspect removed from the Send to menu."
    if not os.path.isdir(folder):
        raise OSError(f"no Send to folder here: {folder}")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(sendto_script())
    return ("Twinspect is in Explorer's Send to menu. Select two files or two folders, right-click, Send to > Twinspect: "
            "they are compared. Or send one, then the other. Remove with: twinspect setup explorer --remove")


def pair(a: str, b: str) -> tuple:
    """Two items sent together: both must exist and be of one kind (two files or two folders)."""
    for p in (a, b):
        if not os.path.exists(p):
            raise OSError(f"not there any more: {p}")
    if os.path.isdir(a) != os.path.isdir(b):
        raise OSError("a file and a folder cannot be compared - choose two files or two folders")
    if os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b)):
        raise OSError("that is the same item twice")
    return os.path.abspath(a), os.path.abspath(b)


def _pick_file() -> str:
    return os.path.join(home(), "pick.json")


def pick(path: str, left: bool = False, now: float = 0.0) -> tuple:
    """('wait', path) when this is the first item, ('compare', left, right) when it is the second."""
    now = now or time.time()
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise OSError(f"not found: {path}")
    f = _pick_file()
    try:
        with open(f, encoding="utf-8") as h:
            got = json.load(h)
    except (OSError, ValueError):
        got = {}
    first = got.get("path") if now - got.get("time", 0) <= PICK_TTL else None
    if left or not first or not os.path.exists(first):
        with open(f, "w", encoding="utf-8") as h:
            json.dump({"path": path, "time": now}, h)
        return ("wait", path)
    if os.path.normcase(first) == os.path.normcase(path):
        raise OSError("the same item twice: select the other side")
    if os.path.isdir(first) != os.path.isdir(path):
        raise OSError("a folder and a file cannot be compared: select two folders or two files")
    os.remove(f)
    return ("compare", first, path)
