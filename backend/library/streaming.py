"""HTTP Range support for audio streaming.

Django's FileResponse doesn't honor Range headers, but seeking in an
<audio> element requires 206 partial responses — same trick as the
original app's `_parse_range`.
"""

import os
import re
from pathlib import Path

from django.http import FileResponse, HttpResponse

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")

CONTENT_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".flac": "audio/flac",
                 ".m4a": "audio/mp4", ".ogg": "audio/ogg"}


def _content_type(path: Path) -> str:
    return CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")


def parse_range(header: str, file_size: int) -> tuple[int, int] | None:
    match = _RANGE_RE.match(header or "")
    if not match:
        return None
    start_s, end_s = match.groups()
    if start_s == "" and end_s == "":
        return None
    if start_s == "":  # suffix form: last N bytes
        length = min(int(end_s), file_size)
        return file_size - length, file_size - 1
    start = int(start_s)
    end = int(end_s) if end_s else file_size - 1
    if start >= file_size or start > end:
        return None
    return start, min(end, file_size - 1)


class _FileSlice:
    """File-like wrapper yielding only [start, end] so FileResponse can stream it."""

    def __init__(self, path: Path, start: int, end: int, chunk_size: int = 8192):
        self.file = open(path, "rb")
        self.file.seek(start)
        self.remaining = end - start + 1
        self.chunk_size = chunk_size

    def read(self, size: int = -1) -> bytes:
        if self.remaining <= 0:
            return b""
        size = self.chunk_size if size < 0 else min(size, self.chunk_size)
        data = self.file.read(min(size, self.remaining))
        self.remaining -= len(data)
        return data

    def close(self):
        self.file.close()


def range_file_response(request, path: Path) -> HttpResponse:
    file_size = os.path.getsize(path)
    byte_range = parse_range(request.headers.get("Range", ""), file_size)

    if byte_range is None:
        response = FileResponse(open(path, "rb"), content_type=_content_type(path))
        response["Accept-Ranges"] = "bytes"
        return response

    start, end = byte_range
    response = FileResponse(
        _FileSlice(path, start, end),
        status=206,
        content_type=_content_type(path),
    )
    response["Accept-Ranges"] = "bytes"
    response["Content-Range"] = f"bytes {start}-{end}/{file_size}"
    response["Content-Length"] = str(end - start + 1)
    return response
