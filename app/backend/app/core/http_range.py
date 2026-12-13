"""HTTP Range header parsing (RFC 9110 single byte range). Pure stdlib."""
from __future__ import annotations

import re

_RANGE_RE = re.compile(r"^bytes=(\d{0,19})-(\d{0,19})$")  # bounded: int() of a huge digit run raises


class RangeNotSatisfiable(ValueError):
    pass


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Return inclusive (start, end) for a single byte range, or None to send the whole file.
    Multi-range and malformed headers are ignored (full 200 response is allowed by the RFC).
    Raises RangeNotSatisfiable for a well-formed range that is outside the file."""
    if not header:
        return None
    m = _RANGE_RE.match(header.strip())
    if not m:
        return None
    first, last = m.groups()
    if first == "" and last == "":
        return None
    if first == "":  # suffix range: last N bytes
        n = int(last)
        if n == 0 or size == 0:
            raise RangeNotSatisfiable
        return max(0, size - n), size - 1
    start = int(first)
    end = int(last) if last else size - 1
    if last and end < start:
        return None  # syntactically invalid -> ignore header
    if start >= size:
        raise RangeNotSatisfiable
    return start, min(end, size - 1)
