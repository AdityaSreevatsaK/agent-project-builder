"""Bounded subprocess execution with cancellation and platform-owned process groups."""
from __future__ import annotations

import ctypes
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable


class StageCancelled(RuntimeError):
    """The current subprocess was stopped following a cancellation request."""


# On Windows the launcher cannot start descendants until assigned to a Job
# Object. A closed stdin (including parent death before assignment) aborts it.
_GATE = "import subprocess,sys; sys.exit(subprocess.call(sys.argv[1:]) if sys.stdin.buffer.read(1)==b'1' else 125)"


class WindowsJob:
    def __init__(self):
        from ctypes import wintypes

        class Basic(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_ulonglong) for name in
                        ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                         "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IO),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        api = self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        api.CreateJobObjectW.restype = wintypes.HANDLE
        api.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        api.SetInformationJobObject.restype = wintypes.BOOL
        api.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        api.AssignProcessToJobObject.restype = wintypes.BOOL
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        api.CloseHandle.restype = wintypes.BOOL
        self.handle = api.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError("Could not create Windows process job")
        info = Extended()
        info.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
        if not api.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            self.close()
            raise OSError("Could not configure Windows process job")

    def assign(self, process: subprocess.Popen) -> None:
        # CPython Popen owns a live process handle, avoiding PID lookup races.
        if not self.api.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise OSError("Could not assign subprocess to Windows process job")

    def close(self) -> None:
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None


def run_owned(args: list[str], *, cwd: Path, env: dict[str, str], timeout: float,
              cancelled: Callable[[], bool]) -> int:
    if cancelled():
        raise StageCancelled("Stage cancelled before launch")
    windows = os.name == "nt"
    job = WindowsJob() if windows else None
    process = None
    try:
        command = [sys.executable, "-I", "-c", _GATE, *args] if windows else args
        process = subprocess.Popen(command, cwd=cwd, env=env,
                                   stdin=subprocess.PIPE if windows else subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   start_new_session=not windows)
        if job:
            job.assign(process)
            process.stdin.write(b"1")
            process.stdin.close()
        deadline = time.monotonic() + timeout
        while True:
            if cancelled():
                raise StageCancelled("Stage cancelled")
            if time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(args, timeout)
            try:
                return process.wait(timeout=min(.2, max(.001, deadline - time.monotonic())))
            except subprocess.TimeoutExpired:
                continue
    finally:
        if job:
            # Also kills any still-running descendants on normal exit.
            job.close()
        if process is not None:
            if process.poll() is None:
                if windows:
                    # Covers failure before the launcher was assigned.
                    process.kill()
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                process.wait(timeout=10)
            if process.stdin is not None:
                process.stdin.close()
