"""URL, filesystem, and text helpers used by SiteAtlas."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urljoin, urlsplit, urlunsplit

from .models import Viewport

_ASSET_EXTENSIONS = {
    ".ai", ".avi", ".avif", ".bmp", ".css", ".eot", ".gif", ".gz", ".ico",
    ".jpeg", ".jpg", ".js", ".json", ".map", ".mjs", ".mov", ".mp3", ".mp4",
    ".mpeg", ".ogg", ".otf", ".pdf", ".png", ".rss", ".svg", ".tar", ".tif",
    ".tiff", ".ttf", ".txt", ".wav", ".webm", ".webp", ".woff", ".woff2",
    ".xml", ".zip",
}

_SAFE_SLUG = re.compile(r"[^a-z0-9]+")


def utc_now() -> str:
    """Return the current UTC timestamp in a stable, JSON-friendly format."""

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_viewport(value: str) -> Viewport:
    """Parse NAME=WIDTHxHEIGHT or WIDTHxHEIGHT into a Viewport."""

    raw = value.strip()
    name = "viewport"
    if "=" in raw:
        name, raw = raw.split("=", 1)
        name = name.strip() or "viewport"
    match = re.fullmatch(r"(\d{2,5})x(\d{2,5})", raw.strip().lower())
    if not match:
        raise ValueError(f"invalid viewport {value!r}; use NAME=1440x1000")
    width, height = int(match.group(1)), int(match.group(2))
    if not (200 <= width <= 10000 and 200 <= height <= 10000):
        raise ValueError("viewport dimensions must be between 200 and 10000")
    return Viewport(name=name, width=width, height=height)


def normalize_url(value: str, base: str | None = None) -> str | None:
    """Return a canonical HTTP(S) URL without a fragment, or None when invalid."""

    raw = (value or "").strip()
    if not raw:
        return None
    try:
        joined = urljoin(base, raw) if base else raw
        parts = urlsplit(joined)
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return None
    host = parts.hostname.lower()
    try:
        port = parts.port
    except ValueError:
        return None
    if port and not ((parts.scheme == "http" and port == 80) or
                     (parts.scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    path = parts.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    if path.lower() in {"/index.html", "/index.htm"}:
        path = "/"
    # Sort query parameters only for stable deduplication.
    query = parts.query
    if query:
        query = "&".join(
            f"{key}={value}" for key, value in sorted(parse_qsl(query, keep_blank_values=True))
        )
    return urlunsplit((parts.scheme, host, path, query, ""))


def origin_key(url: str) -> str:
    """Return scheme://host[:port] for an HTTP(S) URL."""

    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        port = None
    if port and not ((parts.scheme == "http" and port == 80) or
                     (parts.scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    return f"{parts.scheme}://{host}"


def same_origin(base: str, candidate: str) -> bool:
    """Whether two URLs share scheme, host, and effective port."""

    return origin_key(base) == origin_key(candidate)


def is_asset_url(url: str) -> bool:
    """Whether the path suffix looks like a non-document asset."""

    path = urlsplit(url).path.lower()
    suffix = Path(path).suffix
    return suffix in _ASSET_EXTENSIONS


def slugify_url(url: str) -> str:
    """Create a short, stable, filesystem-safe slug for a URL."""

    parts = urlsplit(url)
    path = parts.path.strip("/") or "home"
    base = _SAFE_SLUG.sub("-", path.lower()).strip("-")[:64] or "home"
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}"


def ensure_dir(path: Path) -> Path:
    """Create a directory tree and return the path."""

    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, value: object) -> None:
    """Write indented UTF-8 JSON using a deterministic key order."""

    ensure_dir(path.parent)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False), encoding="utf-8")


def read_json(path: Path) -> object:
    """Read a UTF-8 JSON file."""

    return json.loads(path.read_text(encoding="utf-8"))


def trim_text(value: object, limit: int = 4000) -> str:
    """Collapse whitespace in a string and cap its length."""

    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def byte_length(value: object) -> int:
    """Return the UTF-8 byte length of a string or JSON value."""

    if isinstance(value, str):
        return len(value.encode("utf-8"))
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8"))
