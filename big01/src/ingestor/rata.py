"""Download Digitraffic rail data to the staging area of the data lake."""

import argparse
import time
from datetime import date, timedelta
from pathlib import Path

import requests

BASE = "https://rata.digitraffic.fi/api/v1"
HEADERS = {"Digitraffic-User": "StudentProject/OuluDelays 0.1", "Accept-Encoding": "gzip"}
STAGING = Path(__file__).resolve().parents[2] / "data" / "lake" / "staging" / "rata"
METADATA = {
    "stations": "metadata/stations",
    "causes_detailed": "metadata/detailed-cause-category-codes",
}


def fetch(path: str, target: Path) -> None:
    """Write the response bytes once. Existing files are never overwritten."""
    if target.exists():
        print(f"skip   {target.name}")
        return
    response = requests.get(f"{BASE}/{path}", headers=HEADERS, timeout=60)
    response.raise_for_status()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(response.content)
    tmp.rename(target)
    print(f"saved  {target.name}")
    time.sleep(1.1)  # stay under 60 requests per minute


def main() -> None:
    yesterday = date.today() - timedelta(days=1)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2026, 11, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 30))
    args = parser.parse_args()
    if args.end > yesterday:
        parser.error("--end must be a completed day (yesterday or earlier)")

    day = args.start
    while day <= args.end:
        fetch(f"trains/{day}", STAGING / "trains" / f"{day}.json")
        day += timedelta(days=1)
    for name, path in METADATA.items():
        fetch(path, STAGING / "metadata" / f"{name}.json")


if __name__ == "__main__":
    main()
