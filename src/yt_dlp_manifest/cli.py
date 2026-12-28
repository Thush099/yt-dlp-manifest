"""CLI for yt-dlp-manifest."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from .manifest import Manifest, ManifestEntry

logger = logging.getLogger("yt_dlp_manifest")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yt-dlp-manifest",
        description="Track yt-dlp downloads across runs — avoid re-downloading, validate archives, detect duplicates.",
    )
    parser.add_argument("manifest", help="Path to manifest file (.json or .txt archive)")
    sub = parser.add_subparsers(dest="command")

    # add
    add = sub.add_parser("add", help="Add a downloaded item")
    add.add_argument("source", help="Source platform (e.g. youtube)")
    add.add_argument("video_id", help="Video ID")
    add.add_argument("--title", default="")
    add.add_argument("--url", default="")
    add.add_argument("--file-path", default="")
    add.add_argument("--file-size", type=int, default=0)
    add.add_argument("--duration", type=int, default=0, help="Duration in seconds")

    # check
    chk = sub.add_parser("check", help="Check if an item is already downloaded")
    chk.add_argument("source")
    chk.add_argument("video_id")

    # remove
    rm = sub.add_parser("remove", help="Remove an item from the manifest")
    rm.add_argument("source")
    rm.add_argument("video_id")

    # export
    exp = sub.add_parser("export", help="Export to yt-dlp --download-archive format")
    exp.add_argument("output", help="Output file path")

    # stats
    sub.add_parser("stats", help="Show manifest statistics")

    # duplicates
    sub.add_parser("duplicates", help="Find duplicate entries")

    # list
    sub.add_parser("list", help="List all entries")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    try:
        manifest = Manifest(args.manifest)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if manifest.unparsed_lines:
        print(
            f"warning: {len(manifest.unparsed_lines)} unrecognised line(s) kept as-is "
            f"(see `stats` — expected format is 'source video_id')",
            file=sys.stderr,
        )

    if args.command == "add":
        try:
            entry = ManifestEntry(
                source=args.source,
                video_id=args.video_id,
                title=args.title,
                url=args.url,
                file_path=args.file_path,
                file_size=args.file_size,
                duration_seconds=args.duration,
            )
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        dropped = [
            flag
            for flag, value in (
                ("--title", args.title),
                ("--url", args.url),
                ("--file-path", args.file_path),
                ("--file-size", args.file_size),
                ("--duration", args.duration),
            )
            if value
        ]
        if dropped and not manifest.is_json:
            print(
                f"note: {manifest.path.name} is a text archive, which stores only "
                f"'source video_id' — {', '.join(dropped)} not saved. "
                "Use a .json manifest to keep metadata.",
                file=sys.stderr,
            )
        is_new = manifest.add(entry)
        manifest.save()
        print(f"{'Added' if is_new else 'Already tracked'}: {entry.archive_key}")

    elif args.command == "check":
        if manifest.has(args.source, args.video_id):
            print(f"Downloaded: {args.source} {args.video_id}")
            return 0
        else:
            print(f"Not found: {args.source} {args.video_id}")
            return 1

    elif args.command == "remove":
        if manifest.remove(args.source, args.video_id):
            manifest.save()
            print(f"Removed: {args.source} {args.video_id}")
        else:
            print(f"Not found: {args.source} {args.video_id}")
            return 1

    elif args.command == "export":
        count = manifest.to_download_archive(args.output)
        print(f"Exported {count} entries to {args.output}")

    elif args.command == "stats":
        stats = manifest.stats()
        print(json.dumps(stats, indent=2))

    elif args.command == "duplicates":
        dups = manifest.find_duplicates()
        if dups:
            for d in dups:
                entries_str = ", ".join(f"{e.source} {e.video_id}" for e in d["entries"])
                print(f"  {d['video_id']}: {entries_str}")
        else:
            print("No duplicates found.")

    elif args.command == "list":
        for entry in sorted(manifest.entries, key=lambda e: e.archive_key):
            print(f"  {entry.archive_key}  {entry.title}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
