"""Track yt-dlp downloads across runs — avoid re-downloading, validate archives, detect duplicates."""

from .manifest import Manifest, ManifestEntry, format_archive_line, parse_archive_line

__all__ = ["Manifest", "ManifestEntry", "parse_archive_line", "format_archive_line"]
