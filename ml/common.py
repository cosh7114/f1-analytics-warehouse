import numpy as np
import pandas as pd

import duckdb

DB_PATH = "f1.duckdb"
TRAIN_LAST_SEASON = 2022
VALID_SEASON = 2023
BOOLEAN_COLUMNS = ["is_pit_lane_start", "reached_q3", "race_had_rain", "is_ground_effect_era"]

FEATURE_GROUPS = {
    "grid_and_qualifying": ["grid_position", "is_pit_lane_start", "qualifying_position", "gap_to_pole_seconds", "reached_q3"],
    "driver_form": ["driver_avg_finish_last5", "driver_avg_points_last5", "driver_dnf_rate_last10", "driver_avg_finish_at_circuit_history"],
    "team_form": ["team_avg_points_last5", "team_dnf_rate_last10"],
    "circuit_history": ["circuit_dnf_rate_history", "circuit_positions_gained_history"],
    "weather": ["race_had_rain", "race_avg_track_temp_c", "race_avg_air_temp_c", "race_avg_wind_speed_ms", "race_avg_humidity_pct"],
    "context": ["is_ground_effect_era", "championship_points_before_race", "championship_position_before_race",
                "start_tyre_age_laps", "start_soft", "start_medium", "start_hard"],
}
ALL_GROUPS = list(FEATURE_GROUPS)


def load_data() -> pd.DataFrame:
    """Read the feature table from the warehouse (read only, so dbt and DBeaver are not blocked)."""
    con = duckdb.connect(DB_PATH, read_only=True)
    df = con.execute("select * from ml.ml_pre_race_features").df()
    con.close()
    return df


def add_basic_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Turn booleans into numbers, add starting-tyre flags and put pit lane starters at the back."""
    df = df.copy()
    for compound in ["soft", "medium", "hard"]:
        df[f"start_{compound}"] = (df["start_compound"] == compound.upper()).astype(float)
    for column in BOOLEAN_COLUMNS:
        df[column] = df[column].astype(float)
    df.loc[df["is_pit_lane_start"] == 1, "grid_position"] = 21
    return df


def columns_for(groups: list) -> list:
    return [column for group in groups for column in FEATURE_GROUPS[group]]


def split_by_season(df: pd.DataFrame) -> tuple:
    """Train up to 2022, validate on 2023, test on 2024 and later. Whole seasons, so whole races, stay together."""
    train = df[df["season"] <= TRAIN_LAST_SEASON]
    valid = df[df["season"] == VALID_SEASON]
    test = df[df["season"] > VALID_SEASON]
    return train, valid, test


def clip(p):
    return np.clip(p, 1e-4, 1 - 1e-4)


def race_bootstrap(race_ids, statistic, reps: int = 500, seed: int = 0) -> list:
    """95 percent interval for statistic(row_indices), resampling whole races with replacement."""
    rng = np.random.default_rng(seed)
    by_race = {race: np.where(race_ids == race)[0] for race in np.unique(race_ids)}
    races = np.array(list(by_race))
    values = []
    for _ in range(reps):
        picked = rng.choice(races, size=len(races), replace=True)
        values.append(statistic(np.concatenate([by_race[r] for r in picked])))
    return [round(float(np.percentile(values, 2.5)), 4), round(float(np.percentile(values, 97.5)), 4)]
