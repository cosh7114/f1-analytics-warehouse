import json
import pathlib
import time

import requests

BASE = "https://api.jolpi.ca/ergast/f1"
OUT = pathlib.Path("data/raw/results")
OUT.mkdir(parents=True, exist_ok=True)
PAUSE = 2  # seconds between requests


def get_json(url: str, params: dict, max_retries: int = 6) -> dict:
    """GET with retry and backoff on rate limits or temporary errors."""
    for attempt in range(max_retries):
        r = requests.get(url, params=params, timeout=30)
        if r.status_code == 429 or r.status_code >= 500:
            wait = int(r.headers.get("Retry-After", 0)) or 15 * (attempt + 1)
            print(f"  {r.status_code} received, waiting {wait}s (retry {attempt + 1}/{max_retries})")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Gave up after {max_retries} retries: {url}")


def fetch_season(season: int) -> list:
    """Fetch all race results for a season, handling pagination."""
    races, offset = {}, 0
    while True:
        data = get_json(
            f"{BASE}/{season}/results.json",
            {"limit": 100, "offset": offset},
        )
        mr = data["MRData"]
        total = int(mr["total"])
        for race in mr["RaceTable"]["Races"]:
            key = race["round"]
            if key in races:  # a race can span two pages
                races[key]["Results"].extend(race["Results"])
            else:
                races[key] = race
        offset += 100
        if offset >= total:
            break
        time.sleep(PAUSE)
    return list(races.values())


if __name__ == "__main__":
    for season in range(2018, 2026):
        target = OUT / f"{season}.json"
        if target.exists():
            print(f"{season}: already saved, skipping")
            continue
        races = fetch_season(season)
        target.write_text(json.dumps(races))
        print(f"{season}: {len(races)} races saved")
        time.sleep(PAUSE)
