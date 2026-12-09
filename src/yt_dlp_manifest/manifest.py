"""Core manifest logic: parse/write yt-dlp download archives, track state."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path


_OPTIONAL_FIELD_TYPES = {
    "title": str,
    "url": str,
    "downloaded_at": str,
    "file_path": str,
    "file_size": int,
    "duration_seconds": int,
}


def _type_label(expected: type) -> str:
    return "an integer" if expected is int else "a string"


@dataclass
class ManifestEntry:
    """One downloaded item in the manifest."""
    source: str          # e.g. "youtube"
    video_id: str        # e.g. "dQw4w9WgXcQ"
    title: str = ""
    url: str = ""
    downloaded_at: str = ""
    file_path: str = ""
    file_size: int = 0
    duration_seconds: int = 0

    def __post_init__(self) -> None:
        for name in ("source", "video_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
            if any(char.isspace() for char in value):
                raise ValueError(f"{name} must not contain whitespace")
        for name, expected in _OPTIONAL_FIELD_TYPES.items():
            value = getattr(self, name)
            if not isinstance(value, expected) or isinstance(value, bool):
                raise ValueError(
                    f"{name} must be {_type_label(expected)}, "
                    f"got {type(value).__name__}"
                )
            if name in ("file_size", "duration_seconds") and value < 0:
                raise ValueError(f"{name} must be >= 0, got {value}")

    @property
    def archive_key(self) -> str:
        return f"{self.source} {self.video_id}"


def parse_archive_line(line: str) -> ManifestEntry | None:
    """Parse a single line from a yt-dlp --download-archive file."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split()
    if len(parts) != 2:
        return None
    return ManifestEntry(source=parts[0], video_id=parts[1])


def format_archive_line(entry: ManifestEntry) -> str:
    """Format an entry as a yt-dlp --download-archive line."""
    return f"{entry.source} {entry.video_id}"


_REQUIRED_FIELDS = ("source", "video_id")


def _entry_from_dict(item, path, index) -> ManifestEntry:
    """Build a ManifestEntry from a JSON object, with a clear error when invalid."""
    if not isinstance(item, dict):
        raise ValueError(f"{path}: entry {index} is not an object (got {type(item).__name__})")
    missing = [f for f in _REQUIRED_FIELDS if not item.get(f)]
    if missing:
        raise ValueError(f"{path}: entry {index} is missing required field(s): {', '.join(missing)}")
    for name in _REQUIRED_FIELDS:
        value = item[name]
        if not isinstance(value, str):
            raise ValueError(
                f"{path}: entry {index} field '{name}' must be a string, "
                f"got {type(value).__name__}"
            )
        if not value.strip():
            raise ValueError(
                f"{path}: entry {index} field '{name}' must be a non-empty string"
            )
        if any(char.isspace() for char in value):
            raise ValueError(
                f"{path}: entry {index} field '{name}' must not contain whitespace"
            )
    for name, expected in _OPTIONAL_FIELD_TYPES.items():
        if name not in item:
            continue
        value = item[name]
        valid = isinstance(value, expected) and not isinstance(value, bool)
        if not valid:
            raise ValueError(
                f"{path}: entry {index} field '{name}' must be {_type_label(expected)}, "
                f"got {type(value).__name__}"
            )
        if name in ("file_size", "duration_seconds") and value < 0:
            raise ValueError(
                f"{path}: entry {index} field '{name}' must be >= 0, got {value}"
            )
    known = set(ManifestEntry.__dataclass_fields__)
    return ManifestEntry(**{k: v for k, v in item.items() if k in known})


class Manifest:
    """Persistent download manifest that tracks yt-dlp downloads across runs."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._entries: dict[str, ManifestEntry] = {}
        # Lines a text archive contained that are not in "source id" format.
        # Kept so a save never silently deletes data.
        self.unparsed_lines: list[str] = []
        # `#` lines a text archive contained. Also kept: users annotate their
        # archives, and rewriting the file used to drop those notes.
        self.comment_lines: list[str] = []
        self._load()

    @property
    def is_json(self) -> bool:
        """Whether this manifest uses JSON format (case-insensitive .json)."""
        return self.path.suffix.lower() == ".json"

    def _load(self) -> None:
        if self.path.exists():
            try:
                text = self.path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError(f"{self.path}: not valid UTF-8 ({exc})") from exc

            if self.is_json:
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{self.path}: not valid JSON ({exc})") from exc
                if not isinstance(data, list):
                    raise ValueError(
                        f"{self.path}: expected a JSON list of entries, got {type(data).__name__}"
                    )
                for index, item in enumerate(data):
                    entry = _entry_from_dict(item, self.path, index)
                    self._entries.setdefault(entry.archive_key, entry)
            else:
                for line in text.splitlines():
                    entry = parse_archive_line(line)
                    if entry:
                        self._entries.setdefault(entry.archive_key, entry)
                    elif line.strip().startswith("#"):
                        self.comment_lines.append(line)
                    elif line.strip():
                        self.unparsed_lines.append(line)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.is_json:
            data = [vars(e) for e in self._entries.values()]
            self.path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        else:
            lines = list(self.comment_lines)
            lines.extend(sorted(format_archive_line(e) for e in self._entries.values()))
            lines.extend(self.unparsed_lines)
            self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def add(self, entry: ManifestEntry) -> bool:
        """Add an entry. Returns True if new, False if already tracked."""
        key = entry.archive_key
        if key in self._entries:
            return False
        self._entries[key] = entry
        return True

    def has(self, source: str, video_id: str) -> bool:
        return f"{source} {video_id}" in self._entries

    def get(self, source: str, video_id: str) -> ManifestEntry | None:
        return self._entries.get(f"{source} {video_id}")

    def remove(self, source: str, video_id: str) -> bool:
        key = f"{source} {video_id}"
        if key in self._entries:
            del self._entries[key]
            return True
        return False

    @property
    def entries(self) -> list[ManifestEntry]:
        return list(self._entries.values())

    @property
    def count(self) -> int:
        return len(self._entries)

    def find_duplicates(self) -> list[dict]:
        """Find entries with the same video_id but different sources (possible duplicates)."""
        by_id: dict[str, list[ManifestEntry]] = {}
        for entry in self._entries.values():
            by_id.setdefault(entry.video_id, []).append(entry)
        return [
            {"video_id": vid, "entries": entries}
            for vid, entries in by_id.items()
            if len(entries) > 1
        ]

    def to_download_archive(self, output_path: str | Path) -> int:
        """Export to yt-dlp --download-archive format. Returns entry count."""
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        lines = sorted(format_archive_line(e) for e in self._entries.values())
        output.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return len(lines)

    def stats(self) -> dict:
        total_size = sum(e.file_size for e in self._entries.values())
        total_duration = sum(e.duration_seconds for e in self._entries.values())
        sources = {}
        for e in self._entries.values():
            sources[e.source] = sources.get(e.source, 0) + 1
        return {
            "total_entries": self.count,
            "total_size_bytes": total_size,
            "total_duration_seconds": total_duration,
            "sources": sources,
            "duplicates": len(self.find_duplicates()),
            "unparsed_lines": len(self.unparsed_lines),
        }
