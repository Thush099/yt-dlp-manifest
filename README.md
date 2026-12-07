# yt-dlp-manifest

Track yt-dlp downloads across runs — avoid re-downloading, validate archives, detect duplicates.

If you archive YouTube channels or playlists with [yt-dlp](https://github.com/yt-dlp/yt-dlp), you've hit this: run the same command again and it re-downloads everything, or the `--download-archive` file gets corrupted and you lose track of what you have. `yt-dlp-manifest` solves both.

## What it does

- **Persistent manifest** — tracks every downloaded item (source, ID, title, file size, duration) in a JSON or text file
- **Duplicate detection** — finds items with the same video ID across different sources
- **Archive export** — generates clean `--download-archive` files for yt-dlp
- **Statistics** — total size, duration, per-source breakdown
- **Check before download** — query the manifest to skip already-downloaded items

## Install

`yt-dlp-manifest` is not published on PyPI yet, so `pip install yt-dlp-manifest` will not
work. Install it from the repository instead:

```bash
pip install "yt-dlp-manifest @ git+https://github.com/Thush099/yt-dlp-manifest.git"
```

Or work from a clone (this is also the development setup):

```bash
git clone https://github.com/Thush099/yt-dlp-manifest.git
cd yt-dlp-manifest
pip install -e ".[dev]"
```

## Usage

### Add a downloaded item

```bash
yt-dlp-manifest manifest.json add youtube dQw4w9WgXcQ --title "Never Gonna Give You Up" --file-size 4500000
```

Source and video ID must be non-empty and cannot contain whitespace. File sizes and
durations must be non-negative.

### Check if already downloaded

```bash
yt-dlp-manifest manifest.json check youtube dQw4w9WgXcQ
# → "Downloaded: youtube dQw4w9WgXcQ" (exit 0) or "Not found: youtube dQw4w9WgXcQ" (exit 1)
```

### Text vs JSON manifests

The manifest path decides the format; `.json` is matched case-insensitively. A `.json`
manifest keeps title, URL, file path, size and duration; a plain text archive keeps only
`source video_id` — the format yt-dlp itself reads — so `add --title ...` against a `.txt`
path prints a note that the extra metadata was not stored rather than dropping it silently.

### Export to yt-dlp archive format

```bash
yt-dlp-manifest manifest.json export archive.txt
# → Use with: yt-dlp --download-archive archive.txt ...
```

### Find duplicates

```bash
yt-dlp-manifest manifest.json duplicates
```

### Show statistics

```bash
yt-dlp-manifest manifest.json stats
```

### List all entries

```bash
yt-dlp-manifest manifest.json list
```

## Python API

```python
from yt_dlp_manifest import Manifest, ManifestEntry

m = Manifest("downloads.json")
m.add(ManifestEntry(source="youtube", video_id="abc123", title="My Video", file_size=5_000_000))
m.save()

if m.has("youtube", "abc123"):
    print("Already downloaded")

# Export for yt-dlp
m.to_download_archive("archive.txt")

# Check for duplicates
dups = m.find_duplicates()
```

## Why this matters

- **Bandwidth savings** — never re-download content you already have
- **Archive integrity** — a corrupted JSON manifest fails with a clear error naming the
  entry and the offending field (e.g. a non-integer `file_size`), and lines in a text
  archive that don't match `source video_id` (e.g. legacy
  bare-ID lines from youtube-dl) are kept verbatim through `save()` and reported by
  `stats` / a CLI warning instead of being silently dropped. `#` comment lines you
  add to a text archive are preserved too, and `export` writes into a new directory
  tree instead of failing
- **Cross-source tracking** — find the same video downloaded from different platforms
- **Storage awareness** — know total size and duration at a glance

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## License

MIT
