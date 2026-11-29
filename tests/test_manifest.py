"""Tests for yt-dlp-manifest."""
import json
import pytest
from pathlib import Path
from yt_dlp_manifest import Manifest, ManifestEntry, parse_archive_line, format_archive_line


class TestParseArchiveLine:
    def test_parse_valid_line(self):
        entry = parse_archive_line("youtube dQw4w9WgXcQ")
        assert entry is not None
        assert entry.source == "youtube"
        assert entry.video_id == "dQw4w9WgXcQ"

    def test_parse_comment_returns_none(self):
        assert parse_archive_line("# comment") is None

    def test_parse_empty_returns_none(self):
        assert parse_archive_line("") is None
        assert parse_archive_line("  ") is None

    def test_parse_no_space_returns_none(self):
        assert parse_archive_line("nospaces") is None

    def test_roundtrip(self):
        entry = ManifestEntry(source="youtube", video_id="abc123")
        line = format_archive_line(entry)
        parsed = parse_archive_line(line)
        assert parsed.video_id == "abc123"


class TestManifest:
    def test_add_and_check(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        entry = ManifestEntry(source="youtube", video_id="abc", title="Test Video")
        assert m.add(entry) is True
        assert m.has("youtube", "abc") is True
        assert m.count == 1

    def test_add_duplicate_returns_false(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        entry = ManifestEntry(source="youtube", video_id="abc")
        assert m.add(entry) is True
        assert m.add(entry) is False
        assert m.count == 1

    def test_remove(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        assert m.remove("youtube", "abc") is True
        assert m.count == 0
        assert m.remove("youtube", "abc") is False

    def test_save_and_load_txt(self, tmp_path):
        path = tmp_path / "archive.txt"
        m = Manifest(path)
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        m.add(ManifestEntry(source="vimeo", video_id="xyz"))
        m.save()

        m2 = Manifest(path)
        assert m2.count == 2
        assert m2.has("youtube", "abc")
        assert m2.has("vimeo", "xyz")

    def test_save_and_load_json(self, tmp_path):
        path = tmp_path / "manifest.json"
        m = Manifest(path)
        m.add(ManifestEntry(source="youtube", video_id="abc", title="My Video", file_size=12345))
        m.save()

        m2 = Manifest(path)
        assert m2.count == 1
        entry = m2.get("youtube", "abc")
        assert entry.title == "My Video"
        assert entry.file_size == 12345

    def test_find_duplicates(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        m.add(ManifestEntry(source="vimeo", video_id="abc"))
        dups = m.find_duplicates()
        assert len(dups) == 1
        assert dups[0]["video_id"] == "abc"

    def test_no_duplicates(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        m.add(ManifestEntry(source="youtube", video_id="xyz"))
        assert len(m.find_duplicates()) == 0

    def test_export_download_archive(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        m.add(ManifestEntry(source="vimeo", video_id="xyz"))
        out = tmp_path / "export.txt"
        count = m.to_download_archive(out)
        assert count == 2
        content = out.read_text()
        assert "youtube abc" in content
        assert "vimeo xyz" in content

    def test_stats(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="a", file_size=100, duration_seconds=60))
        m.add(ManifestEntry(source="youtube", video_id="b", file_size=200, duration_seconds=120))
        stats = m.stats()
        assert stats["total_entries"] == 2
        assert stats["total_size_bytes"] == 300
        assert stats["total_duration_seconds"] == 180
        assert stats["sources"]["youtube"] == 2
