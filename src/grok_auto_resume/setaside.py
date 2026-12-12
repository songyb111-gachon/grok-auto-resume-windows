"""What an update moved aside and could not delete, swept when the watcher starts (v0.6.18) and from the Dashboard's
bridge (v0.6.24, controlcli.sweep_soon) - beside the package, not in runtime/, so the bridge loads no watcher with it.
Where the watcher's start sweep leaves something, the watcher looks again on the bridge's schedule (look_again).

An update moves `app`, `runtime` and the Dashboard's files aside as `<name>.old-<stamp>` before it copies the new
ones (build/install/install.ps1), and deletes them once the copy is in place - unless something still had them open:
a Dashboard window of the old version, a Codex-started MCP server on the old runtime. Those stayed in the home until
the next install, about 14 MB each. The watcher now sweeps them as it starts, once it holds its mutex.

It touches nothing:
* in a home that is not provably ours (Paths.owns_home, the installer's own gate for the same sweep);
* while an installation, repair or update runs, or whether one does cannot be told (its lock);
* while the installer's copy journal is there: an update cut off by a power cut leaves the only complete tree under
  an `.old-` name, and only that journal tells which - the next install reads it and puts the tree back;
* that is not a direct child named `<name>.old-<14 digits>`, or that is a link or junction.

What is in use is left for a later look. A folder is first renamed, which Windows refuses while a file in it is open -
but not while a program runs from it: an image Windows has loaded does not hold its folder's name (the v0.6.24 review,
with PING.EXE run from a runtime.old- folder). So a folder any running program's file lies in is left as it is, asked of
every process this account can look at (windows.running_images), and every folder is left where that list cannot be
made. One line in the log says what was swept and what was left, and only when there was something.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import threading
import time

from . import config, windows

# install.ps1: `$pair.dst + '.old-' + $stamp`, the stamp Get-Date -Format 'yyyyMMddHHmmss'; and the name a folder is
# given here just before it is deleted, so one whose deletion stopped half way is swept the next time.
SET_ASIDE = re.compile(r"[^\\/]+\.old-\d{14}(\.sweep)?")
# install.ps1 $Journal.
JOURNAL = ".grok-auto-resume-install-journal.json"
# v0.6.24: when a sweep looks again for what an update set aside, in seconds after the look before - the first once the
# Dashboard's first reads are on their way, then while something is still in use, for about twelve minutes in all. The
# bridge (controlcli.sweep_soon) and the watcher (look_again) keep the same schedule.
SWEEP_AFTER = (3.0, 10.0, 30.0, 120.0, 600.0)


def candidates(home: Path) -> list[Path]:
    """The set-aside copies directly under `home`, by name; links and junctions are never one."""
    try:
        entries = sorted(Path(home).iterdir())
    except OSError:
        return []
    return [entry for entry in entries if SET_ASIDE.fullmatch(entry.name) and not config.is_link(entry)]


def _holds_a_program(entry: Path, images) -> bool:
    """Whether a running program's file lies inside the folder `entry`, by full path, case-blind."""
    try:
        inside = os.path.normcase(str(Path(entry).resolve())).rstrip("\\/") + os.sep
    except OSError:
        return True
    return any(os.path.normcase(image).startswith(inside) for image in images)


def _images(running):
    try:
        return running()
    except Exception:                               # noqa: BLE001 - a list not made is no list
        return None


def sweep(paths, log=None, *, installing=None, running=None) -> tuple[int, int]:
    """Delete what an update set aside in `paths.home`, where nothing holds it. (swept, left in use)."""
    home = paths.home
    found = candidates(home)
    if not found:
        return 0, 0
    installing = windows.install_in_progress if installing is None else installing
    if (home / JOURNAL).exists() or installing() is not False or not paths.owns_home():
        return 0, 0
    running = windows.running_images if running is None else running
    images = None
    swept = left = 0
    for entry in found:
        if not paths.confined(entry) or config.is_link(entry):
            continue
        try:
            if entry.is_dir():
                if images is None:
                    images = _images(running)
                if images is None or _holds_a_program(entry, images):
                    left += 1                      # a program runs from it, or that cannot be told: a later look
                    continue
                target = entry if entry.name.endswith(".sweep") else entry.with_name(entry.name + ".sweep")
                if target != entry:
                    os.rename(entry, target)       # refused while anything in it is open
                shutil.rmtree(target)
            else:
                entry.unlink()                     # refused while the program runs
            swept += 1
        except OSError:
            left += 1
    if log is not None:
        log("set-aside copies an update left: %d removed, %d still in use", swept, left)
    return swept, left


def sweep_soon(paths, log=None, *, wait=time.sleep):
    """v0.6.24: sweep what an update set aside and could not delete, with every gate `sweep` has, on a thread of its
    own - after each of SWEEP_AFTER's waits, until nothing set aside is left or the schedule ends.

    The Dashboard's long-lived bridge starts it (controlcli.sweep_soon): an update starts the watcher while the window
    that ran the update is still open, and that window is the previous GrokAutoResumeSettings.exe, which the update
    could only rename to `.old-<stamp>`; an update over a stopped watcher starts no watcher at all. The Dashboard the
    update opens again is the first of ours to start after the old window has gone, so its bridge looks too. The watcher
    starts it as well where its own start sweep left something (look_again).

    Whatever is there at the last look waits for the next start. The stop is asked of what is on disk, not of what the
    sweep said: a closed gate (an install or a Repair still running) sweeps nothing and reports nothing in use, and
    stopping on that answer would end the looks after the first. A failure ends this thread and nothing else."""
    def run():
        for delay in SWEEP_AFTER:
            try:
                wait(delay)
                sweep(paths, log)
                if not candidates(paths.home):
                    return
            except Exception:                       # noqa: BLE001 - never the caller's concern
                return

    worker = threading.Thread(target=run, name="set-aside sweep", daemon=True)
    worker.start()
    return worker


def look_again(paths, log=None, *, wait=time.sleep):
    """After the watcher's start sweep: look again on SWEEP_AFTER's schedule (sweep_soon) where that sweep left
    something set aside, and start no thread where it left nothing. Returns the thread, or None.

    The watcher that an install, an update or a Repair starts makes its first sweep while that installer still holds its
    lock, so the gate is closed and a copy the installer could not delete a moment before stays. With "Open the
    Dashboard" unticked no bridge looks either, and a Repair's `app.old-<stamp>` stayed until the next installer run.
    Nothing is ever ended to free a copy: one still in use waits for a later look."""
    if candidates(paths.home):
        return sweep_soon(paths, log, wait=wait)
    return None
