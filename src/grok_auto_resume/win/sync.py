"""The named objects the watcher is one of, and the three it is woken by.

One mutex says a watcher is running; a manual-reset event asks it to stop and an auto-reset
event asks it to look now; and from v0.6.11 one more asks its icon to show a demo card. Each is created at this process's own integrity level and refused
if something lower got there first (`_refuse_if_squatted`), because a named object is a name
anyone in the session can take.
"""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
import hashlib
import os
from pathlib import Path
import time

from ..domain.errors import AdapterError
from .kernel import ERROR_ALREADY_EXISTS, NO_WINDOW, _kernel, _refuse_if_squatted


# `StopAsking.while_held` made no look at the mutex (the first signal landed or raised). Not None: None is a look that
# could not tell, and the callers treat the two differently.
NO_WATCHER_LOOK = object()


class StopAsking:
    """A stop asked of the watcher through its stop event: signalled once, and again after each wait while the mutex
    is held and no signal has reached the event yet.

    A watcher in its first moments holds its single-instance mutex before it makes its stop event (runtime/loop.py), so
    a stop asked in between finds no event to open: `StopEvent.signal` answers False and the watcher runs on, while the
    caller waits out its time and says it is still finishing, or that none runs, or refuses to go on. Each signal opens
    the event and never creates it, so no stop is ever left lying for a later watcher to find and obey. The asking ends
    at the first signal that lands, and after one that raised: asked again, it would raise again. Nothing is killed.

    Stop watcher (control/watcher.py), `stop`, `uninstall` and `downgrade-state --stop-watcher` all ask through this
    one, each with the wait it had before."""

    def __init__(self, signal, probe):
        self._signal = signal
        self._probe = probe
        self.signalled = False
        self._asking = False

    @classmethod
    def first(cls, signal, probe):
        request = cls(signal, probe)
        request._ask()
        return request

    def _ask(self):
        try:
            answer = self._signal()
        except Exception:
            self._asking = False
        else:
            self.signalled = answer is True
            self._asking = answer is False

    def again(self, running):
        """After a wait whose look before it said the mutex is held (`running` True): ask again, while still asking."""
        if self._asking and not self.signalled and running is True:
            self._ask()

    def while_held(self, tries, interval):
        """After a first signal that found no event: look, and while the mutex is held and the stop is still asked,
        wait `interval`, ask again and look again, at most `tries` waits. Returns the last look (NO_WATCHER_LOOK where
        none was made, as the first signal landed or raised) and the waits taken. A signal that lands ends it before the
        next look: the caller's own wait looks from there."""
        if not self._asking or self.signalled:
            return NO_WATCHER_LOOK, 0
        running = self._probe()
        waited = 0
        while running is True and self._asking and waited < tries:
            time.sleep(interval)
            waited += 1
            self.again(running)
            if self.signalled:
                break
            running = self._probe()
        return running, waited


def stop_and_wait(app, tries, interval):
    """The command line's `stop` and `uninstall`: the stop asked (StopAsking), then, where a signal landed, the wait
    they always had - a look, and `interval` after each that did not find the mutex free, `tries` waits in all, the
    asking's included - and a last look. Returns whether a signal landed and the last look (NO_WATCHER_LOOK where none
    was made)."""
    request = StopAsking.first(lambda: app.stop_event().signal(), app.watcher_running)
    running, waited = request.while_held(tries, interval)
    if not request.signalled:
        return False, running
    for _ in range(waited, tries):
        if app.watcher_running() is False:
            break
        time.sleep(interval)
    return True, app.watcher_running()


class Mutex:
    """Current-session named mutex, default user DACL, unique per user + state path.

    Abandonment grants the lock; the engine must reconcile its durable dispatch
    journal before sending. No PID-file inference or force-unlocking.
    """
    def __init__(self, name: str, timeout: float = 5.0):
        identity = os.path.normcase(str(Path.home().resolve())) + "\0" + str(name)
        self.name = "Local\\grok-auto-resume-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        self.timeout = max(0.0, min(float(timeout), 60.0))
        self.handle = None
        self.abandoned = False

    def __enter__(self):
        k = _kernel()
        k.CreateMutexW.argtypes = [C.c_void_p, W.BOOL, W.LPCWSTR]
        k.CreateMutexW.restype = W.HANDLE
        self.handle = k.CreateMutexW(None, False, self.name)
        existed = C.get_last_error() == ERROR_ALREADY_EXISTS
        if not self.handle:
            raise AdapterError("mutex_creation_failed")
        try:
            _refuse_if_squatted(self.handle, existed)
        except AdapterError:
            self.handle = None
            raise
        result = k.WaitForSingleObject(self.handle, int(self.timeout * 1000))
        if result not in (0, 128):
            k.CloseHandle(self.handle)
            self.handle = None
            raise AdapterError("mutex_busy" if result == 258 else "mutex_wait_failed")
        self.abandoned = result == 128
        return self

    def __exit__(self, *unused):
        if self.handle is not None:
            k = _kernel()
            k.ReleaseMutex.argtypes = [W.HANDLE]
            k.ReleaseMutex.restype = W.BOOL
            k.ReleaseMutex(self.handle)
            k.CloseHandle(self.handle)
            self.handle = None


class StopEvent:
    """Manual-reset named event so `stop` can wake the watcher without killing it."""

    def __init__(self, name: str):
        identity = os.path.normcase(str(Path.home().resolve())) + "::stop::" + str(name)
        self.name = "Local\\grok-auto-resume-stop-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        self.handle = None

    @staticmethod
    def _api():
        k = _kernel()
        k.CreateEventW.argtypes = [C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR]
        k.CreateEventW.restype = W.HANDLE
        k.OpenEventW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
        k.OpenEventW.restype = W.HANDLE
        k.SetEvent.argtypes = [W.HANDLE]
        k.SetEvent.restype = W.BOOL
        k.ResetEvent.argtypes = [W.HANDLE]
        k.ResetEvent.restype = W.BOOL
        return k

    def __enter__(self):
        k = self._api()
        self.handle = k.CreateEventW(None, True, False, self.name)
        existed = C.get_last_error() == ERROR_ALREADY_EXISTS
        if not self.handle:
            raise AdapterError("stop_event_creation_failed")
        try:
            _refuse_if_squatted(self.handle, existed)
        except AdapterError:
            self.handle = None
            raise
        k.ResetEvent(self.handle)  # a stale signal must not stop a fresh watcher
        return self

    def wait(self, seconds: float) -> bool:
        """True when a stop was requested; False after the timeout elapsed."""
        k = self._api()
        millis = int(max(0.0, min(float(seconds), 3600.0)) * 1000)
        return k.WaitForSingleObject(self.handle, millis) == 0

    def __exit__(self, *unused):
        if self.handle is not None:
            _kernel().CloseHandle(self.handle)
            self.handle = None

    def signal(self) -> bool:
        """Signal a running watcher. False when no watcher currently holds the event."""
        k = self._api()
        handle = k.OpenEventW(0x0002, False, self.name)  # EVENT_MODIFY_STATE
        if not handle:
            return False
        try:
            return bool(k.SetEvent(handle))
        finally:
            k.CloseHandle(handle)


class WakeEvent:
    """Auto-reset named event: "look now", sent by Retry Now.

    Only the watcher creates it, and it refuses one a lower-integrity process created
    first, exactly like the stop event. A client can only open it and set it. It is
    never an instruction to send: a wake runs the ordinary tick, every gate included,
    and the stored schedule stays the authority, so a lost wake only delays.
    """

    def __init__(self, name: str):
        identity = os.path.normcase(str(Path.home().resolve())) + "::wake::" + str(name)
        self.name = "Local\\grok-auto-resume-wake-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        self.handle = None

    def __enter__(self):
        k = StopEvent._api()
        self.handle = k.CreateEventW(None, False, False, self.name)
        existed = C.get_last_error() == ERROR_ALREADY_EXISTS
        if not self.handle:
            raise AdapterError("wake_event_creation_failed")
        try:
            _refuse_if_squatted(self.handle, existed)
        except AdapterError:
            self.handle = None
            raise
        return self

    def __exit__(self, *unused):
        if self.handle is not None:
            _kernel().CloseHandle(self.handle)
            self.handle = None

    def signal(self) -> bool:
        """Ask a running watcher to look now. False when none holds the event."""
        k = StopEvent._api()
        handle = k.OpenEventW(0x0002, False, self.name)  # EVENT_MODIFY_STATE
        if not handle:
            return False
        try:
            return bool(k.SetEvent(handle))
        finally:
            k.CloseHandle(handle)


class DemoEvent(WakeEvent):
    """Auto-reset named event: "show me what happens" (v0.6.11), sent from Diagnostics.

    Made and refused like the wake event, by the watcher's icon, which looks at it once a second
    (`taken`) and then draws one card of made-up words (demo.py, notifier.build_demo). It reaches no
    store and no engine: all a signal can ever do is draw that card."""

    def __init__(self, name: str):
        identity = os.path.normcase(str(Path.home().resolve())) + "::demo::" + str(name)
        self.name = "Local\\grok-auto-resume-demo-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
        self.handle = None

    def taken(self) -> bool:
        """Whether it was signalled since the last look, which resets it. Never waits."""
        return self.handle is not None and _kernel().WaitForSingleObject(self.handle, 0) == 0


def wait_any(handles, seconds: float):
    """Wait on several events. Returns the index of the one signalled, or None on timeout."""
    live = [handle for handle in handles if handle]
    if not live:
        time.sleep(max(0.0, min(float(seconds), 3600.0)))
        return None
    k = _kernel()
    k.WaitForMultipleObjects.argtypes = [W.DWORD, C.POINTER(W.HANDLE), W.BOOL, W.DWORD]
    k.WaitForMultipleObjects.restype = W.DWORD
    array = (W.HANDLE * len(live))(*live)
    millis = int(max(0.0, min(float(seconds), 3600.0)) * 1000)
    result = k.WaitForMultipleObjects(len(live), array, False, millis)
    if result < len(live):
        return handles.index(live[result])
    return None
