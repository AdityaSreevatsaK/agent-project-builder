"""Single-workspace Studio journal; never resumes interrupted code automatically."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


class JobStore:
    def __init__(self, root: Path):
        self.directory = root / ".aet-studio"
        self.directory.mkdir(mode=0o700, exist_ok=True)
        if self.directory.is_symlink() or self.directory.resolve() != self.directory:
            raise ValueError("Unsafe Studio state directory")
        self.path = self.directory / "last-job.json"
        lock = self.directory / "session.lock"
        if lock.is_symlink() or self.path.is_symlink():
            raise ValueError("Unsafe Studio state file")
        self.handle = lock.open("a+b")
        try:
            if os.name == "nt":
                import msvcrt
                if lock.stat().st_size == 0:
                    self.handle.write(b"0")
                    self.handle.flush()
                self.handle.seek(0)
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.handle.close()
            raise ValueError("Another Studio session is using this workspace") from exc

    def load(self) -> dict | None:
        if not self.path.exists():
            return None
        if self.path.is_symlink() or not self.path.is_file() or self.path.stat().st_size > 262144:
            raise ValueError("Invalid Studio journal")
        record = json.loads(self.path.read_text(encoding="utf-8"))
        if (not isinstance(record, dict) or record.get("schema_version") != 1
                or not isinstance(record.get("job"), dict)):
            raise ValueError("Invalid Studio journal schema")
        job = record["job"]
        if (job.get("status") not in {"running", "passed", "failed", "cancelled", "interrupted"}
                or not isinstance(job.get("events"), list)):
            raise ValueError("Invalid Studio job status")
        if job["status"] == "running":
            job["status"] = "interrupted"
            job["error"] = "Previous session ended unexpectedly; inspect the retained project before starting a new job."
            self.save(job)
        return job

    def save(self, job: dict) -> None:
        if self.path.is_symlink():
            raise ValueError("Unsafe Studio journal")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.directory,
                                         prefix="job-", suffix=".tmp", delete=False) as out:
            path = Path(out.name)
            try:
                json.dump({"schema_version": 1, "job": job}, out, ensure_ascii=True)
                out.flush()
                os.fsync(out.fileno())
            except BaseException:
                out.close()
                path.unlink(missing_ok=True)
                raise
        try:
            os.replace(path, self.path)
        finally:
            path.unlink(missing_ok=True)

    def close(self) -> None:
        self.handle.close()
