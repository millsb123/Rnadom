#!/usr/bin/env python3
"""
Download MoneyPuck NHL data files for the 2024-25 season.

Outputs:
  skaters_season_summary.csv      — season totals per skater (all situations)
  teams_season_summary.csv        — team season totals (all situations)
  skaters_game_by_game.csv        — every skater's game-by-game log
  teams_game_by_game.csv          — team game-by-game log
  goalies_game_by_game.csv        — goalie game-by-game log

Usage:
  python3 download_moneypuck.py [--season 2024] [--output-dir .]
"""

import argparse
import io
import time
import urllib.request
import urllib.error
from pathlib import Path

BASE = "https://moneypuck.com/moneypuck/playerData"

# All 32 NHL franchises active in the 2024-25 season
# Arizona relocated to Utah Hockey Club (UTA) for 2024-25
NHL_TEAMS = [
    "ANA", "BOS", "BUF", "CGY", "CAR", "CHI", "COL", "CBJ",
    "DAL", "DET", "EDM", "FLA", "LAK", "MIN", "MTL", "NSH",
    "NJD", "NYI", "NYR", "OTT", "PHI", "PIT", "SJS", "SEA",
    "STL", "TBL", "TOR", "UTA", "VAN", "VGK", "WSH", "WPG",
]

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; moneypuck-downloader/1.0)"}


def fetch(url: str, retries: int = 4) -> bytes:
    """Fetch URL with retries and exponential backoff."""
    req = urllib.request.Request(url, headers=HEADERS)
    delay = 2
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            if attempt == retries:
                raise
        except urllib.error.URLError:
            if attempt == retries:
                raise
        print(f"  Retry {attempt + 1}/{retries} in {delay}s …")
        time.sleep(delay)
        delay *= 2
    raise RuntimeError("Unreachable")


def download_single(url: str, dest: Path) -> None:
    """Download a single CSV and save it."""
    print(f"Downloading {url}")
    data = fetch(url)
    dest.write_bytes(data)
    print(f"  -> {dest}  ({len(data):,} bytes)")


def download_combined(urls: list[tuple[str, str]], dest: Path) -> None:
    """
    Download multiple per-team CSVs and concatenate them into one file.
    urls: list of (label, url) pairs
    The header row is taken from the first successful response;
    subsequent files have their header stripped.
    """
    print(f"\nBuilding combined file: {dest.name}")
    rows: list[bytes] = []
    header_written = False
    missing: list[str] = []

    for label, url in urls:
        print(f"  Fetching {label} …", end=" ", flush=True)
        try:
            data = fetch(url)
            lines = data.splitlines(keepends=True)
            if not lines:
                print("empty, skipping")
                continue
            if not header_written:
                rows.extend(lines)
                header_written = True
            else:
                rows.extend(lines[1:])  # skip header
            print(f"ok ({len(data):,} bytes)")
        except urllib.error.HTTPError as e:
            print(f"HTTP {e.code}, skipping")
            missing.append(label)
        except Exception as e:
            print(f"error ({e}), skipping")
            missing.append(label)

    if not rows:
        print(f"  WARNING: no data collected for {dest.name}")
        return

    dest.write_bytes(b"".join(rows))
    size = dest.stat().st_size
    print(f"  -> {dest}  ({size:,} bytes)")
    if missing:
        print(f"  Missing teams: {', '.join(missing)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download MoneyPuck NHL data")
    parser.add_argument("--season", type=int, default=2024,
                        help="Season start year (default: 2024 = 2024-25 season)")
    parser.add_argument("--output-dir", default=".", metavar="DIR",
                        help="Directory to write CSV files into (default: .)")
    args = parser.parse_args()

    season = args.season
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. Season summary — single combined files already provided by MoneyPuck
    # ------------------------------------------------------------------
    print("\n=== Season Summaries ===")

    download_single(
        f"{BASE}/seasonSummary/{season}/regular/skaters.csv",
        out / "skaters_season_summary.csv",
    )

    download_single(
        f"{BASE}/seasonSummary/{season}/regular/teams.csv",
        out / "teams_season_summary.csv",
    )

    # ------------------------------------------------------------------
    # 2. Skaters game-by-game — one CSV per team, combine into one
    # ------------------------------------------------------------------
    print("\n=== Skaters Game-by-Game ===")
    skater_gbg_urls = [
        (team, f"{BASE}/teamPlayerGameByGame/{season}/regular/skaters/{team}.csv")
        for team in NHL_TEAMS
    ]
    download_combined(skater_gbg_urls, out / "skaters_game_by_game.csv")

    # ------------------------------------------------------------------
    # 3. Teams game-by-game — one CSV per team, combine into one
    # ------------------------------------------------------------------
    print("\n=== Teams Game-by-Game ===")
    team_gbg_urls = [
        (team, f"{BASE}/teamGameByGame/{season}/regular/{team}.csv")
        for team in NHL_TEAMS
    ]
    download_combined(team_gbg_urls, out / "teams_game_by_game.csv")

    # ------------------------------------------------------------------
    # 4. Goalies game-by-game — one CSV per team, combine into one
    # ------------------------------------------------------------------
    print("\n=== Goalies Game-by-Game ===")
    goalie_gbg_urls = [
        (team, f"{BASE}/teamPlayerGameByGame/{season}/regular/goalies/{team}.csv")
        for team in NHL_TEAMS
    ]
    download_combined(goalie_gbg_urls, out / "goalies_game_by_game.csv")

    print("\nDone! Files written to:", out.resolve())


if __name__ == "__main__":
    main()
