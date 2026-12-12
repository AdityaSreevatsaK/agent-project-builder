"""Trusted, server-owned Python interpreter catalogue.

The browser can select catalogue IDs, never executable paths or commands.
Optional PATH discovery is explicitly enabled by the operator at launch.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from .processes import run_owned

SUPPORTED = {(3, 11), (3, 12)}


def _identity(path: Path) -> tuple:
    resolved = path.resolve(strict=True)
    info = resolved.stat()
    if not resolved.is_file():
        raise ValueError("Interpreter is not a file")
    return (str(resolved), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def _probe(path: Path) -> tuple[int, ...]:
    # Explicitly trusted operator-selected executables only. Isolated Python
    # startup, no inherited PYTHONPATH, no project imports.
    # The version check runs in an owned process; use a private temporary
    # directory for the small machine-readable result.
    import tempfile

    with tempfile.TemporaryDirectory(prefix="aet-python-") as temp:
        result = Path(temp) / "version.json"
        code = ("import json,sys,venv,ensurepip; "
                "from pathlib import Path; "
                "Path(sys.argv[1]).write_text(json.dumps(list(sys.version_info[:3])),encoding='utf-8')")
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
            "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL"}}
        status = run_owned([str(path), "-I", "-S", "-c", code, str(result)],
                           cwd=Path(temp), env=env, timeout=5, cancelled=lambda: False)
        if status or not result.is_file() or result.stat().st_size > 128:
            raise ValueError("Interpreter probe failed")
        version = json.loads(result.read_text(encoding="utf-8"))
        if not isinstance(version, list) or len(version) != 3 or any(type(v) is not int for v in version):
            raise ValueError("Invalid interpreter version")
        return tuple(version)


class InterpreterCatalogue:
    def __init__(self, extra: tuple[str, ...] = (), *, discover: bool = False):
        self.items: dict[str, dict] = {}
        self.rejected: list[str] = []
        current = Path(os.path.abspath(sys.executable))
        self.default = self._add(current, tuple(sys.version_info[:3]))
        for value in extra:
            path = Path(value).expanduser()
            if not path.is_absolute():
                raise ValueError("Explicit Python interpreter must be an absolute path")
            self._try_add(path)
        if discover:
            # Skip relative PATH entries, Windows Store aliases and scripts.
            # The operator must trust their PATH before enabling discovery.
            names = ("python3.11.exe", "python3.12.exe", "python.exe") if os.name == "nt" else (
                "python3.11", "python3.12", "python3", "python")
            candidates = []
            for entry in os.get_exec_path():
                directory = Path(entry)
                if not directory.is_absolute() or "windowsapps" in str(directory).lower():
                    continue
                for name in names:
                    candidate = directory / name
                    if candidate.is_file() and candidate not in candidates and candidate != current:
                        candidates.append(candidate)
            for candidate in candidates[:12]:
                self._try_add(candidate)

    def _add(self, path: Path, version: tuple[int, ...]) -> str:
        if version[:2] not in SUPPORTED:
            raise ValueError("Python 3.11 or 3.12 is required")
        path = Path(os.path.abspath(path))
        identity = _identity(path)
        # Preserve the invocation path (venv symlinks must not be resolved
        # into their base interpreter). Deduplicate identical invocation paths.
        identifier = hashlib.sha256(os.path.normcase(str(path)).encode()).hexdigest()[:24]
        self.items[identifier] = {
            "id": identifier, "path": str(path),
            "version": ".".join(map(str, version)), "identity": identity,
        }
        return identifier

    def _try_add(self, path: Path) -> None:
        try:
            if os.name == "nt" and path.suffix.lower() != ".exe":
                raise ValueError("Expected a Python executable")
            self._add(path, _probe(path))
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
            self.rejected.append(str(path))

    def public(self) -> list[dict]:
        return [{k: v for k, v in item.items() if k != "identity"} for item in self.items.values()]

    def select(self, identifier: str | None = None) -> dict:
        if identifier is not None and not isinstance(identifier, str):
            raise ValueError("Invalid interpreter selection")
        key = self.default if identifier is None else identifier
        if key not in self.items:
            raise ValueError("Unknown interpreter ID; select a listed interpreter")
        item = self.items[key]
        if _identity(Path(item["path"])) != item["identity"]:
            raise ValueError("Interpreter changed; restart Studio and review a fresh plan")
        return {k: v for k, v in item.items() if k != "identity"}
