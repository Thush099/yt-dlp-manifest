"""Core manifest logic: parse/write yt-dlp download archives, track state."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path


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

    @property
    def archive_key(self) -> str:
        return f"{self.source} {self.video_id}"


def parse_archive_line(line: str) -> ManifestEntry | None:
    """Parse a single line from a yt-dlp --download-archive file."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split(" ", 1)
    if len(parts) != 2:
        return None
    return ManifestEntry(source=parts[0], video_id=parts[1])


def format_archive_line(entry: ManifestEntry) -> str:
    """Format an entry as a yt-dlp --download-archive line."""
    return f"{entry.source} {entry.video_id}"


class Manifest:
    """Persistent download manifest that tracks yt-dlp downloads across runs."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._entries: dict[str, ManifestEntry] = {}
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            if self.path.suffix == ".json":
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for item in data:
                    entry = ManifestEntry(**item)
                    self._entries[entry.archive_key] = entry
            else:
                for line in self.path.read_text(encoding="utf-8").splitlines():
                    entry = parse_archive_line(line)
                    if entry:
                        self._entries[entry.archive_key] = entry

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.suffix == ".json":
            data = [vars(e) for e in self._entries.values()]
            self.path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        else:
            lines = [format_archive_line(e) for e in self._entries.values()]
            self.path.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")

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
        }
