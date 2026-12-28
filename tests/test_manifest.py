"""Tests for yt-dlp-manifest."""

import json
from pathlib import Path

import pytest

from yt_dlp_manifest import Manifest, ManifestEntry, format_archive_line, parse_archive_line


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

    def test_extra_tokens_are_not_parsed(self):
        assert parse_archive_line("youtube abc extra") is None

    def test_extra_spaces_are_normalized(self):
        entry = parse_archive_line("youtube  abc")
        assert entry is not None
        assert entry.source == "youtube"
        assert entry.video_id == "abc"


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

    def test_json_suffix_is_case_insensitive(self, tmp_path):
        path = tmp_path / "manifest.JSON"
        path.write_text(
            json.dumps([{"source": "youtube", "video_id": "abc", "title": "T"}]),
            encoding="utf-8",
        )
        m = Manifest(path)
        assert m.has("youtube", "abc")
        assert m.get("youtube", "abc").title == "T"

        m.add(ManifestEntry(source="vimeo", video_id="xyz"))
        m.save()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert {entry["video_id"] for entry in data} == {"abc", "xyz"}
        assert Manifest(path).count == 2

    def test_blank_and_whitespace_keys_are_rejected(self):
        with pytest.raises(ValueError, match="source.*non-empty"):
            ManifestEntry(source="", video_id="abc")
        with pytest.raises(ValueError, match="video_id.*non-empty"):
            ManifestEntry(source="youtube", video_id="   ")
        with pytest.raises(ValueError, match="source.*whitespace"):
            ManifestEntry(source="you tube", video_id="abc")
        with pytest.raises(ValueError, match="video_id.*whitespace"):
            ManifestEntry(source="youtube", video_id="a b")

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

    def test_duplicate_json_entries_keep_first_metadata(self, tmp_path):
        path = tmp_path / "manifest.json"
        path.write_text(
            json.dumps(
                [
                    {"source": "youtube", "video_id": "abc", "title": "first"},
                    {"source": "youtube", "video_id": "abc", "title": "second"},
                ]
            ),
            encoding="utf-8",
        )

        manifest = Manifest(path)

        assert manifest.count == 1
        assert manifest.get("youtube", "abc").title == "first"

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

    def test_export_creates_missing_parent_directories(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="abc"))
        out = tmp_path / "build" / "nested" / "archive.txt"
        assert m.to_download_archive(out) == 1
        assert out.read_text().strip() == "youtube abc"

    def test_export_omits_comments_and_junk_lines(self, tmp_path):
        p = tmp_path / "archive.txt"
        p.write_text("# header note\nyoutube abc\nbareid\n", encoding="utf-8")
        out = tmp_path / "export.txt"
        Manifest(p).to_download_archive(out)
        assert out.read_text().strip() == "youtube abc"

    def test_stats(self, tmp_path):
        m = Manifest(tmp_path / "test.txt")
        m.add(ManifestEntry(source="youtube", video_id="a", file_size=100, duration_seconds=60))
        m.add(ManifestEntry(source="youtube", video_id="b", file_size=200, duration_seconds=120))
        stats = m.stats()
        assert stats["total_entries"] == 2
        assert stats["total_size_bytes"] == 300
        assert stats["total_duration_seconds"] == 180
        assert stats["sources"]["youtube"] == 2


class TestManifestEntryValidation:
    @pytest.mark.parametrize(
        ("field", "value", "message"),
        [
            ("title", 42, "title.*string"),
            ("url", Path("/tmp/video"), "url.*string"),
            ("downloaded_at", 1, "downloaded_at.*string"),
            ("file_path", ["video.mp4"], "file_path.*string"),
            ("file_size", "123", "file_size.*integer"),
            ("file_size", True, "file_size.*integer"),
            ("duration_seconds", 1.5, "duration_seconds.*integer"),
            ("duration_seconds", False, "duration_seconds.*integer"),
        ],
    )
    def test_wrong_typed_optional_metadata_is_rejected(self, field, value, message):
        with pytest.raises(ValueError, match=message):
            ManifestEntry(source="youtube", video_id="abc", **{field: value})

    @pytest.mark.parametrize("field", ["file_size", "duration_seconds"])
    def test_negative_optional_counters_are_rejected(self, field):
        with pytest.raises(ValueError, match=f"{field}.*>= 0"):
            ManifestEntry(source="youtube", video_id="abc", **{field: -1})


class TestCorruptArchiveHandling:
    """The README promises archive-integrity tooling: bad input must produce clear
    errors, and unrecognised lines must never be silently deleted on save."""

    def test_json_object_instead_of_list(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text('{"not": "a list"}', encoding="utf-8")
        with pytest.raises(ValueError, match="expected a JSON list"):
            Manifest(p)

    def test_invalid_json_syntax(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text("[{oops", encoding="utf-8")
        with pytest.raises(ValueError, match="not valid JSON"):
            Manifest(p)

    @pytest.mark.parametrize(
        ("filename", "contents"),
        [
            ("bad.json", b"[\xff]"),
            ("bad.txt", b"youtube \xff\n"),
        ],
    )
    def test_invalid_utf8_is_a_path_specific_error(self, tmp_path, filename, contents):
        p = tmp_path / filename
        p.write_bytes(contents)
        with pytest.raises(ValueError, match="not valid UTF-8") as exc_info:
            Manifest(p)
        assert str(p) in str(exc_info.value)

    def test_entry_missing_required_field(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text('[{"source": "youtube"}]', encoding="utf-8")
        with pytest.raises(ValueError, match="missing required field"):
            Manifest(p)

    def test_non_object_entry(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text('["youtube abc123"]', encoding="utf-8")
        with pytest.raises(ValueError, match="not an object"):
            Manifest(p)

    def test_non_integer_file_size_rejected(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text(
            '[{"source": "youtube", "video_id": "a", "file_size": "123"}]', encoding="utf-8"
        )
        with pytest.raises(ValueError, match="file_size.*integer"):
            Manifest(p)

    def test_null_duration_rejected(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text(
            '[{"source": "youtube", "video_id": "a", "duration_seconds": null}]', encoding="utf-8"
        )
        with pytest.raises(ValueError, match="duration_seconds.*integer"):
            Manifest(p)

    def test_boolean_file_size_rejected(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text(
            '[{"source": "youtube", "video_id": "a", "file_size": true}]', encoding="utf-8"
        )
        with pytest.raises(ValueError, match="file_size.*integer"):
            Manifest(p)

    @pytest.mark.parametrize("field", ["file_size", "duration_seconds"])
    def test_negative_counter_rejected_with_entry_context(self, tmp_path, field):
        p = tmp_path / "bad.json"
        p.write_text(
            json.dumps([{"source": "youtube", "video_id": "a", field: -1}]),
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match=rf"entry 0 field '{field}' must be >= 0"):
            Manifest(p)

    def test_blank_source_rejected(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text(json.dumps([{"source": " ", "video_id": "a"}]), encoding="utf-8")
        with pytest.raises(ValueError, match="source.*non-empty"):
            Manifest(p)

    def test_non_string_title_rejected(self, tmp_path):
        p = tmp_path / "bad.json"
        p.write_text('[{"source": "youtube", "video_id": "a", "title": 42}]', encoding="utf-8")
        with pytest.raises(ValueError, match="title.*string"):
            Manifest(p)

    def test_unknown_keys_are_ignored(self, tmp_path):
        p = tmp_path / "ok.json"
        p.write_text(
            json.dumps([{"source": "youtube", "video_id": "a", "future_field": 1}]),
            encoding="utf-8",
        )
        m = Manifest(p)
        assert m.has("youtube", "a")

    def test_unrecognised_text_lines_survive_save(self, tmp_path):
        p = tmp_path / "archive.txt"
        p.write_text("# comment\nyoutube aaa\nbareid1234567\n!!!garbage!!!\n", encoding="utf-8")
        m = Manifest(p)
        assert m.count == 1
        assert m.unparsed_lines == ["bareid1234567", "!!!garbage!!!"]
        m.add(ManifestEntry(source="vimeo", video_id="bbb"))
        m.save()
        content = p.read_text(encoding="utf-8")
        assert "bareid1234567" in content and "!!!garbage!!!" in content
        # the user's own annotations are never dropped either
        assert "# comment" in content
        m2 = Manifest(p)
        assert m2.unparsed_lines == ["bareid1234567", "!!!garbage!!!"]
        assert m2.has("youtube", "aaa") and m2.has("vimeo", "bbb")

    def test_stats_reports_unparsed(self, tmp_path):
        p = tmp_path / "archive.txt"
        p.write_text("youtube aaa\nnotarealline\n", encoding="utf-8")
        stats = Manifest(p).stats()
        assert stats["unparsed_lines"] == 1

    def test_comment_lines_are_not_reported_as_unparsed(self, tmp_path):
        p = tmp_path / "archive.txt"
        p.write_text("# keep me\nyoutube aaa\n", encoding="utf-8")
        m = Manifest(p)
        assert m.unparsed_lines == []
        assert m.comment_lines == ["# keep me"]


class TestCLI:
    def test_corrupt_file_exits_2(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "bad.json"
        p.write_text('{"not": "a list"}', encoding="utf-8")
        assert main([str(p), "list"]) == 2
        assert "expected a JSON list" in capsys.readouterr().err

    def test_directory_manifest_path_exits_2_without_traceback(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "manifest.json"
        p.mkdir()
        assert main([str(p), "list"]) == 2
        error = capsys.readouterr().err
        assert str(p) in error
        assert "Traceback" not in error

    @pytest.mark.parametrize(
        ("filename", "contents"),
        [
            ("bad.json", b"[\xff]"),
            ("bad.txt", b"youtube \xff\n"),
        ],
    )
    def test_invalid_utf8_exits_2_without_traceback(self, tmp_path, capsys, filename, contents):
        from yt_dlp_manifest.cli import main

        p = tmp_path / filename
        p.write_bytes(contents)
        assert main([str(p), "list"]) == 2
        error = capsys.readouterr().err
        assert "not valid UTF-8" in error
        assert str(p) in error
        assert "Traceback" not in error

    def test_bad_metadata_exits_2(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "bad.json"
        p.write_text('[{"source": "youtube", "video_id": "a", "file_size": "1"}]', encoding="utf-8")
        assert main([str(p), "stats"]) == 2
        assert "file_size" in capsys.readouterr().err

    def test_unparsed_warning_on_stderr(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "archive.txt"
        p.write_text("youtube aaa\nbareid\n", encoding="utf-8")
        assert main([str(p), "list"]) == 0
        assert "unrecognised line" in capsys.readouterr().err

    def test_add_rejects_blank_source_without_writing(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "archive.txt"
        assert main([str(p), "add", "", "abc"]) == 2
        assert "non-empty" in capsys.readouterr().err
        assert not p.exists()

    def test_add_rejects_negative_metadata_without_writing(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "manifest.json"
        assert main([str(p), "add", "youtube", "abc", "--file-size", "-1", "--duration", "-2"]) == 2
        assert "file_size must be >= 0" in capsys.readouterr().err
        assert not p.exists()

    def test_add_to_text_archive_notes_dropped_metadata(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "archive.txt"
        assert (
            main([str(p), "add", "youtube", "abc", "--title", "A Video", "--file-size", "123"]) == 0
        )
        err = capsys.readouterr().err
        assert "--title" in err and "--file-size" in err and "not saved" in err
        assert p.read_text().strip() == "youtube abc"

    def test_add_to_json_manifest_keeps_metadata_silently(self, tmp_path, capsys):
        from yt_dlp_manifest.cli import main

        p = tmp_path / "m.json"
        assert main([str(p), "add", "youtube", "abc", "--title", "A Video"]) == 0
        assert "not saved" not in capsys.readouterr().err
        assert json.loads(p.read_text())[0]["title"] == "A Video"
