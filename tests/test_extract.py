import json

import pytest

from standby import extract


class FakeReply:
    def __init__(self, payload=None, content=b""):
        self.payload, self.content = payload, content

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


class FakeSession:
    """Stands in for the open data portal, so tests need no network."""
    resources = [
        {"name": "ttc-subway-delay-data-2024", "format": "XLSX", "url": "u/2024"},
        {"name": "ttc-subway-delay-jan-2014-april-2017", "format": "XLSX", "url": "u/old"},
        {"name": "TTC Subway Delay Data since 2025", "format": "CSV", "url": "u/new"},
        {"name": "TTC Subway Delay Data since 2025.json", "format": "JSON", "url": "u/json"},
        {"name": "ttc-subway-delay-codes", "format": "XLSX", "url": "u/codes"},
        {"name": "ttc-subway-delay-data-readme", "format": "XLSX", "url": "u/readme"},
    ]

    def get(self, url, **_):
        if url.endswith("package_show"):
            return FakeReply({"result": {"resources": self.resources}})
        return FakeReply(content=url.encode())


def test_run_downloads_only_delay_files(tmp_path):
    manifest = extract.run(tmp_path, FakeSession())
    assert set(manifest["files"]) == {"ttc-subway-delay-data-2024.xlsx",
                                      "ttc-subway-delay-data-since-2025.csv"}
    assert not list(tmp_path.glob("*.part"))
    extract.verify_manifest(tmp_path)


def test_changed_file_is_caught(tmp_path):
    extract.run(tmp_path, FakeSession())
    (tmp_path / "ttc-subway-delay-data-2024.xlsx").write_bytes(b"edited")
    with pytest.raises(ValueError, match="checksum"):
        extract.verify_manifest(tmp_path)


def test_manifest_matches_repository():
    extract.verify_manifest()
    assert len(json.loads(extract.MANIFEST.read_text())["files"]) == 8
