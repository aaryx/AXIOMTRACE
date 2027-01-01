"""Safe bounded filesystem reading with concurrent modification detection."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SafeReadOutcome:
    """Outcome of attempting a bounded read-only file inspection."""

    status: str  # "OK" | "OVERSIZED" | "CHANGED_DURING_ANALYSIS" | "UNREADABLE" | "UNSAFE_LINK"
    data: bytes = b""
    size: int = 0
    error_detail: str | None = None


def safe_read_bounded_bytes(
    file_path: Path,
    max_bytes: int,
    expected_stat: os.stat_result | None = None,
) -> SafeReadOutcome:
    """Read up to max_bytes strictly read-only while detecting size/stat changes.

    TOCTOU limitation: On Windows, O_NOFOLLOW is unavailable and an atomic kernel
    snapshot across directory traversal and open does not exist without volume VSS.
    We narrow the race window by opening read-only with O_RDONLY and comparing
    os.fstat(fd) against pre-open lstat metadata before and after reading.
    """
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(file_path, flags)
    except OSError as exc:
        return SafeReadOutcome(status="UNREADABLE", error_detail=str(exc))

    try:
        st_open = os.fstat(fd)
        if not stat.S_ISREG(st_open.st_mode):
            return SafeReadOutcome(
                status="UNSAFE_LINK", error_detail="Target is not a regular file"
            )

        if expected_stat is not None and (
            st_open.st_size != expected_stat.st_size
            or (
                expected_stat.st_ino != 0
                and st_open.st_ino != 0
                and st_open.st_ino != expected_stat.st_ino
            )
            or st_open.st_mtime_ns != expected_stat.st_mtime_ns
        ):
            return SafeReadOutcome(
                status="CHANGED_DURING_ANALYSIS",
                size=st_open.st_size,
                error_detail="File metadata changed between directory scan and open",
            )

        if st_open.st_size > max_bytes:
            return SafeReadOutcome(
                status="OVERSIZED",
                size=st_open.st_size,
                error_detail=f"File size {st_open.st_size} exceeds limit {max_bytes}",
            )

        chunks: list[bytes] = []
        total = 0
        chunk_size = min(65536, max_bytes + 1)
        while True:
            buf = os.read(fd, chunk_size)
            if not buf:
                break
            total += len(buf)
            if total > max_bytes:
                return SafeReadOutcome(
                    status="OVERSIZED",
                    size=total,
                    error_detail=f"File grew beyond limit {max_bytes} while reading",
                )
            chunks.append(buf)

        st_after = os.fstat(fd)
        if st_after.st_size != st_open.st_size or st_after.st_mtime_ns != st_open.st_mtime_ns:
            return SafeReadOutcome(
                status="CHANGED_DURING_ANALYSIS",
                size=st_after.st_size,
                error_detail="File modified concurrently during read",
            )

        return SafeReadOutcome(status="OK", data=b"".join(chunks), size=total)
    except OSError as exc:
        return SafeReadOutcome(status="UNREADABLE", error_detail=str(exc))
    finally:
        os.close(fd)
