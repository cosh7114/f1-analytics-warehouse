import argparse
import json
import logging
import pathlib
import time

import fastf1
import pandas as pd

RAW = pathlib.Path("data/raw")
OUT = RAW / "fastf1"
CACHE = pathlib.Path("data/cache/fastf1")
SEASONS = range(2018, 2026)
PAUSE = 2  # seconds between races
TABLES = ["laps", "weather", "race_control", "track_status"]

LAP_COLUMNS = {
    "Driver": "driver_code",
    "DriverNumber": "driver_number",
    "Team": "team_name",
    "LapNumber": "lap_number",
    "Stint": "stint_number",
    "Compound": "compound",
    "TyreLife": "tyre_age_laps",
    "FreshTyre": "fresh_tyre",
    "Position": "position",
    "TrackStatus": "track_status",
    "IsAccurate": "is_accurate",
    "Deleted": "is_deleted",
    "IsPersonalBest": "is_personal_best",
    "SpeedI1": "speed_i1_kmh",
    "SpeedI2": "speed_i2_kmh",
    "SpeedFL": "speed_finish_kmh",
    "SpeedST": "speed_trap_kmh",
}
LAP_TIME_COLUMNS = {
    "LapTime": "lap_time_seconds",
    "Sector1Time": "sector1_seconds",
    "Sector2Time": "sector2_seconds",
    "Sector3Time": "sector3_seconds",
    "PitOutTime": "pit_out_session_seconds",
    "PitInTime": "pit_in_session_seconds",
    "LapStartTime": "lap_start_session_seconds",
    "Time": "lap_end_session_seconds",
}
WEATHER_COLUMNS = {
    "AirTemp": "air_temp_c",
    "TrackTemp": "track_temp_c",
    "Humidity": "humidity_pct",
    "Pressure": "pressure_mbar",
    "Rainfall": "is_raining",
    "WindSpeed": "wind_speed_ms",
    "WindDirection": "wind_direction_deg",
}
WEATHER_TIME_COLUMNS = {"Time": "session_seconds"}
MESSAGE_COLUMNS = {
    "Time": "message_time",
    "Category": "category",
    "Message": "message",
    "Status": "status",
    "Flag": "flag",
    "Scope": "scope",
    "Sector": "sector",
    "RacingNumber": "driver_number",
    "Lap": "lap_number",
}
STATUS_COLUMNS = {"Status": "status_code", "Message": "status_message"}
STATUS_TIME_COLUMNS = {"Time": "session_seconds"}


def races_for(season: int) -> list:
    """Read (round, date) for each race from the results file we already have."""
    races = json.loads((RAW / "results" / f"{season}.json").read_text())
    return [(int(race["round"]), race["date"]) for race in races]


def fastf1_round(schedule: pd.DataFrame, race_date: str) -> int:
    """Find FastF1's round number for a race by matching dates (within one day)."""
    race_days = pd.to_datetime(schedule["Session5DateUtc"]).dt.normalize()
    gaps = (race_days - pd.Timestamp(race_date)).abs()
    best = gaps.idxmin()
    if gaps[best] > pd.Timedelta(days=1):
        raise ValueError(f"no FastF1 event within a day of {race_date}")
    return int(schedule.loc[best, "RoundNumber"])


def tidy(frame: pd.DataFrame, columns: dict, time_columns: dict, keys: dict) -> pd.DataFrame:
    """Keep and rename the columns we want, convert times to seconds, add key columns."""
    out = pd.DataFrame(index=range(len(frame)))
    for key, value in keys.items():
        out[key] = value
    for source, target in columns.items():
        if source in frame:
            out[target] = frame[source].to_numpy()
    for source, target in time_columns.items():
        if source in frame:
            out[target] = frame[source].dt.total_seconds().to_numpy()
    for column in out.columns:
        if out[column].dtype == object:
            out[column] = out[column].astype("string")
    return out


def save(df: pd.DataFrame, table: str, tag: str) -> None:
    """Write one table for one race as a Parquet file."""
    folder = OUT / table
    folder.mkdir(parents=True, exist_ok=True)
    df.to_parquet(folder / f"{tag}.parquet", index=False)


def already_done(tag: str) -> bool:
    """True when all four files for this race exist."""
    return all((OUT / table / f"{tag}.parquet").exists() for table in TABLES)


def process_race(season: int, rnd: int, race_date: str, schedule: pd.DataFrame) -> None:
    """Download one race and save its laps, weather, race control messages and track status."""
    tag = f"{season}_{rnd:02d}"
    if already_done(tag):
        print(f"  SKIPPED {tag}: already downloaded")
        return
    session = fastf1.get_session(season, fastf1_round(schedule, race_date), "R")
    session.load(laps=True, telemetry=False, weather=True, messages=True)
    keys = {"race_id": season * 100 + rnd, "season": season, "round": rnd}
    parts = {
        "laps": (session.laps, LAP_COLUMNS, LAP_TIME_COLUMNS),
        "weather": (session.weather_data, WEATHER_COLUMNS, WEATHER_TIME_COLUMNS),
        "race_control": (session.race_control_messages, MESSAGE_COLUMNS, {}),
        "track_status": (session.track_status, STATUS_COLUMNS, STATUS_TIME_COLUMNS),
    }
    for table, (frame, columns, time_columns) in parts.items():
        save(tidy(frame, columns, time_columns, keys), table, tag)
    print(f"  saved {tag}: {len(session.laps)} laps")


def remove_failure(failures: list, prefix: str) -> None:
    failures[:] = [
        failure for failure in failures
        if not failure.startswith(prefix)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download FastF1 lap, weather and race control data."
    )
    parser.add_argument("--season", type=int, help="only this season")
    parser.add_argument("--round", type=int, help="only this round (use with --season)")
    args = parser.parse_args()

    if args.round is not None and args.season is None:
        parser.error("--round must be used together with --season")

    logging.getLogger("fastf1").setLevel(logging.WARNING)

    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE))

    seasons = [args.season] if args.season else SEASONS
    failures_file = OUT / "failures.txt"

    # Preserve failures recorded during previous runs.
    failures = (
        failures_file.read_text().splitlines()
        if failures_file.exists()
        else []
    )

    rate_limited = False

    for season in seasons:
        print(f"\nSeason {season}")

        try:
            schedule = fastf1.get_event_schedule(
                season, include_testing=False
            )
        except fastf1.exceptions.RateLimitExceededError as err:
            print(f"\nRATE LIMIT REACHED: {err}")
            print("Stopping extraction. Run the script again later.")
            rate_limited = True
            break
        except Exception as err:
            message = f"{season}_schedule: {err}"
            print(f"  FAILED to retrieve schedule: {err}")
            if message not in failures:
                failures.append(message)
            continue

        for rnd, race_date in races_for(season):
            if args.round is not None and rnd != args.round:
                continue

            try:
                process_race(season, rnd, race_date, schedule)
                remove_failure(failures, f"{season}_{rnd:02d}:")

            except fastf1.exceptions.RateLimitExceededError as err:
                message = f"{season}_{rnd:02d}: RATE LIMIT - {err}"
                print(f"\nRATE LIMIT REACHED: {err}")
                print("Stopping extraction. Run the script again later.")
                if message not in failures:
                    failures.append(message)
                rate_limited = True
                break

            except Exception as err:
                message = f"{season}_{rnd:02d}: {err}"
                print(f"  FAILED {season} round {rnd}: {err}")
                if message not in failures:
                    failures.append(message)

            time.sleep(PAUSE)

        if rate_limited:
            break

    if failures:
        failures_file.write_text("\n".join(failures) + "\n")
        print(f"\nFailure log: {failures_file}")
    else:
        print("\nExtraction completed without failures.")

    if rate_limited:
        print("\nProgress has been preserved. Resume after the rate limit clears.")

if __name__ == "__main__":
    main()
