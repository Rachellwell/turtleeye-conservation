from __future__ import annotations

import sys

from scripts import generate_mock_data


def test_synthetic_pngs_are_valid_and_exif_free(tmp_path, monkeypatch):
    out = tmp_path / "mock"
    monkeypatch.setattr(
        sys,
        "argv",
        ["generate_mock_data.py", "--output-dir", str(out), "--size", "32"],
    )
    generate_mock_data.main()

    files = sorted(out.glob("*.png"))
    assert len(files) == 3
    for path in files:
        data = path.read_bytes()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        assert b"IEND" in data
        assert b"Exif" not in data
        assert b"eXIf" not in data
        assert b"GPS" not in data
        assert path.stat().st_size < 100_000

    manifest = out / "synthetic_manifest.json"
    assert manifest.exists()
    assert '"synthetic": true' in manifest.read_text(encoding="utf-8")
