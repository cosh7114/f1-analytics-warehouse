import json
import pathlib
import sys
import time

from jolpica import BASE, get_json

RAW = pathlib.Path("data/raw")
SEASONS = range(2018, 2026)
PAUSE = 8  # seconds between requests, keeps us under 500 requests an hour


def polite_get(path: str, params: dict) -> dict:
    """Call the API, then wait. Every request in this file goes through here."""
    data = get_json(f"{BASE}/{path}.json", params)
    time.sleep(PAUSE)
    return data


def fetch_races(path: str, child_key: str) -> list:
    """Fetch a paged endpoint where each race holds a list of rows under child_key."""
    races, offset = {}, 0
    while True:
        data = polite_get(path, {"limit": 100, "offset": offset})
        mr = data["MRData"]
        for race in mr["RaceTable"]["Races"]:
            key = race["round"]
            if key in races:  # a race can span two pages
                races[key][child_key].extend(race[child_key])
            else:
                races[key] = race
        offset += 100
        if offset >= int(mr["total"]):
            break
    return list(races.values())


def fetch_standings(path: str) -> list:
    """Fetch the standings after one round. One page is enough (about 20 rows)."""
    data = polite_get(path, {"limit": 100})
    return data["MRData"]["StandingsTable"]["StandingsLists"]


def save_once(target: pathlib.Path, fetch) -> None:
    """Run fetch() and save the result, unless the file already exists."""
    if target.exists():
        return
    rows = fetch()
    if not rows:
        print(f"  {target.parent.name}/{target.name}: no data, nothing saved")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(rows))
    print(f"  saved {target.relative_to(RAW)}")


def rounds_for(season: int) -> list:
    """Read the round numbers from the results file we already downloaded."""
    races = json.loads((RAW / "results" / f"{season}.json").read_text())
    return [race["round"] for race in races]


def main() -> None:
    for season in SEASONS:
        print(season)
        save_once(RAW / "qualifying" / f"{season}.json",
                  lambda: fetch_races(f"{season}/qualifying", "QualifyingResults"))
        save_once(RAW / "sprint" / f"{season}.json",
                  lambda: fetch_races(f"{season}/sprint", "SprintResults"))
        for rnd in rounds_for(season):
            tag = f"{season}_{int(rnd):02d}"
            save_once(RAW / "pitstops" / f"{tag}.json",
                      lambda: fetch_races(f"{season}/{rnd}/pitstops", "PitStops"))
            save_once(RAW / "driver_standings" / f"{tag}.json",
                      lambda: fetch_standings(f"{season}/{rnd}/driverstandings"))
            save_once(RAW / "constructor_standings" / f"{tag}.json",
                      lambda: fetch_standings(f"{season}/{rnd}/constructorstandings"))


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as err:
        print(f"Stopped: {err}")
        print("Still rate limited. Wait 15 to 30 minutes and run the script again. It resumes where it stopped.")
        sys.exit(1)
