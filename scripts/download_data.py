from __future__ import annotations

import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ARCHIVE = RAW / "zippto_night_owl_v1.1.zip"
SOURCE = RAW / "source"
EXPECTED = {
    "README.md", "cost_rider_by_hour.csv", "cost_sheet.json", "customers.csv",
    "experiment_assignment.csv", "orders.csv", "questions.md", "riders.csv", "stores.csv",
}


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists():
        print(f"Downloading source dataset from {URL}")
        request = urllib.request.Request(URL, headers={"User-Agent": "zippto-night-owl-analysis/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response, ARCHIVE.open("wb") as output:
            output.write(response.read())
    SOURCE.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE) as archive:
        members = {Path(info.filename).name for info in archive.infolist() if not info.is_dir()}
        missing = EXPECTED - members
        if missing:
            raise RuntimeError(f"Dataset archive is missing expected files: {sorted(missing)}")
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            if name in EXPECTED:
                target = SOURCE / name
                target.write_bytes(archive.read(info))
    print(f"Dataset extracted to {SOURCE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
