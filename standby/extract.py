"""Download the subway delay files from Toronto Open Data.

The repository ships with a checked snapshot, so nobody has to download
anything to reproduce the results. Run this step to refresh the data:

    python -m standby extract
"""
import hashlib
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import requests

from .config import CKAN_API, CKAN_PACKAGE, MANIFEST, RAW

log = logging.getLogger(__name__)
KEEP_FORMATS = {"CSV", "XLSX"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pick_resources(package: dict) -> list[dict]:
    """Choose the delay files for 2018 onward, one download per year."""
    chosen = {}
    for res in package["resources"]:
        name, fmt = res["name"].lower(), res["format"].upper()
        if fmt not in KEEP_FORMATS or "code" in name or "readme" in name:
            continue
        if "since" in name:
            key, filename = "since-2025", "ttc-subway-delay-data-since-2025.csv"
            if fmt != "CSV":
                continue
        else:
            year = next((y for y in range(2018, 2025) if str(y) in name), None)
            if year is None or fmt != "XLSX":
                continue
            key, filename = str(year), f"ttc-subway-delay-data-{year}.xlsx"
        chosen[key] = {"filename": filename, "url": res["url"]}
    return [chosen[k] for k in sorted(chosen)]


def write_manifest(folder: Path = RAW, source: str = "Toronto Open Data") -> dict:
    files = sorted(p for p in folder.iterdir() if p.suffix in {".csv", ".xlsx"})
    manifest = {
        "dataset": CKAN_PACKAGE,
        "source": source,
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "files": {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in files},
    }
    (folder / MANIFEST.name).write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def verify_manifest(folder: Path = RAW) -> None:
    """Stop the run if a raw file is missing or has changed since it was recorded."""
    manifest = json.loads((folder / MANIFEST.name).read_text())
    for name, expected in manifest["files"].items():
        path = folder / name
        if not path.exists():
            raise FileNotFoundError(f"{name} is listed in the manifest but missing")
        if sha256(path) != expected["sha256"]:
            raise ValueError(f"{name} does not match its recorded checksum")
    log.info("verified %d raw files", len(manifest["files"]))


def run(folder: Path = RAW, session: requests.Session | None = None) -> dict:
    session = session or requests.Session()
    reply = session.get(f"{CKAN_API}/package_show", params={"id": CKAN_PACKAGE}, timeout=30)
    reply.raise_for_status()
    resources = pick_resources(reply.json()["result"])
    if not resources:
        raise RuntimeError("the open data portal returned no usable delay files")
    folder.mkdir(parents=True, exist_ok=True)
    for res in resources:
        body = session.get(res["url"], timeout=120)
        body.raise_for_status()
        # Write beside the target first, so a failed download never leaves half a file.
        partial = folder / (res["filename"] + ".part")
        partial.write_bytes(body.content)
        partial.replace(folder / res["filename"])
        log.info("downloaded %s", res["filename"])
    return write_manifest(folder)
