#!/usr/bin/env python3
"""Generate synthetic, EXIF-free PNG images for local demos and tests.

No real observation data or images are included in this repository. This
script creates deterministic placeholder images in a git-ignored directory so
that the demo-mode upload flow can be exercised locally.

Usage:
    python scripts/generate_mock_data.py
    python scripts/generate_mock_data.py --output-dir services/api/data/mock_images
"""

from __future__ import annotations

import argparse
import json
import random
import struct
import zlib
from pathlib import Path
from typing import Callable, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO_ROOT / "services" / "api" / "data" / "mock_images"


def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_png(width: int, height: int, rows: List[bytes]) -> bytes:
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raw, level=9))
        + _chunk(b"IEND", b"")
    )


def _pixel_rows(
    width: int,
    height: int,
    pixel: Callable[[int, int], Tuple[int, int, int]],
) -> List[bytes]:
    rows: List[bytes] = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend(pixel(x, y))
        rows.append(bytes(row))
    return rows


def write_synthetic_images(output_dir: Path, size: int = 96) -> List[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20260101)

    patterns: List[Tuple[str, Callable[[int, int], Tuple[int, int, int]]]] = [
        (
            "gradient",
            lambda x, y: (
                (40 + 2 * x) % 256,
                (90 + 1 * y) % 256,
                (120 + x + y) % 256,
            ),
        ),
        (
            "checker",
            lambda x, y: (235, 235, 225) if ((x // 12) + (y // 12)) % 2 else (70, 115, 80),
        ),
        (
            "noise",
            lambda x, y: (
                (rng.randrange(40, 120), rng.randrange(100, 170), rng.randrange(70, 140))
            ),
        ),
    ]

    written: List[Path] = []
    for name, pixel in patterns:
        rows = _pixel_rows(size, size, pixel)
        target = output_dir / f"synthetic_{name}.png"
        target.write_bytes(encode_png(size, size, rows))
        written.append(target)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Target directory (git-ignored by default).",
    )
    parser.add_argument("--size", type=int, default=96, help="Image width/height in pixels.")
    args = parser.parse_args()
    if not 16 <= args.size <= 1024:
        parser.error("--size must be between 16 and 1024")

    files = write_synthetic_images(args.output_dir.resolve(), args.size)
    manifest = {
        "synthetic": True,
        "note": "Placeholder images only; not real turtle observations and contain no EXIF/GPS.",
        "files": [path.name for path in files],
    }
    manifest_path = args.output_dir.resolve() / "synthetic_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Wrote {len(files)} synthetic PNG files to {args.output_dir.resolve()}")
    for path in files:
        print(f" - {path.name}")
    print("These files live in a git-ignored directory and must not be committed.")


if __name__ == "__main__":
    main()
