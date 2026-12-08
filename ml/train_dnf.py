import json
import pathlib

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DB_PATH = "f1.duckdb"
REPORTS = pathlib.Path("ml/reports")
PREDICTIONS = pathlib.Path("data/predictions")
TRAIN_LAST_SEASON = 2022
VALID_SEASON = 2023
RETIRED = ["incident", "mechanical", "other"]
NOT_RACING = ["did_not_start", "disqualified"]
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


def load_data() -> pd.DataFrame:
    con = duckdb.connect(DB_PATH, read_only=True)
    df = con.execute("select * from ml.ml_pre_race_features").df()
    con.close()
    return df


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Keep drivers who actually raced, build the target and a few simple columns."""
    df = df[~df["finish_class"].isin(NOT_RACING)].copy()
    df["target"] = df["finish_class"].isin(RETIRED).astype(int)
    for compound in ["soft", "medium", "hard"]:
        df[f"start_{compound}"] = (df["start_compound"] == compound.upper()).astype(float)
    for column in BOOLEAN_COLUMNS:
        df[column] = df[column].astype(float)
    return df


def columns_for(groups: list) -> list:
    return [column for group in groups for column in FEATURE_GROUPS[group]]


def make_models() -> dict:
    return {
        "logistic": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            LogisticRegression(C=0.3, max_iter=2000),
        ),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_depth=3, learning_rate=0.05, max_iter=150,
            min_samples_leaf=40, l2_regularization=1.0, random_state=0,
        ),
    }


def score(y, p) -> dict:
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return {
        "log_loss": log_loss(y, p),
        "brier": brier_score_loss(y, p),
        "roc_auc": roc_auc_score(y, p),
        "pr_auc": average_precision_score(y, p),
    }


def bootstrap_log_loss_gap(race_ids, y, p_model, p_base, reps=500, seed=0) -> tuple:
    """Resample whole races. Returns the 95 percent interval of (model log loss - baseline log loss)."""
    rng = np.random.default_rng(seed)
    by_race = {race: np.where(race_ids == race)[0] for race in np.unique(race_ids)}
    races = np.array(list(by_race))
    gaps = []
    for _ in range(reps):
        picked = rng.choice(races, size=len(races), replace=True)
        idx = np.concatenate([by_race[r] for r in picked])
        gaps.append(log_loss(y[idx], np.clip(p_model[idx], 1e-4, 1 - 1e-4))
                    - log_loss(y[idx], np.clip(p_base[idx], 1e-4, 1 - 1e-4)))
    return float(np.percentile(gaps, 2.5)), float(np.percentile(gaps, 97.5))


def run_experiment(df: pd.DataFrame, features: list) -> dict:
    """Pick the best model on the validation season, refit on train plus validation, test once."""
    train = df[df["season"] <= TRAIN_LAST_SEASON]
    valid = df[df["season"] == VALID_SEASON]
    test = df[df["season"] > VALID_SEASON]
    train_valid = pd.concat([train, valid])

    results = {}
    for name, model in make_models().items():
        model.fit(train[features], train["target"])
        results[name] = log_loss(valid["target"], np.clip(model.predict_proba(valid[features])[:, 1], 1e-4, 1 - 1e-4))
    best = min(results, key=results.get)

    final = make_models()[best]
    final.fit(train_valid[features], train_valid["target"])
    p_test = final.predict_proba(test[features])[:, 1]

    base_rate = train_valid["target"].mean()
    p_constant = np.full(len(test), base_rate)
    p_team = test["team_dnf_rate_last10"].fillna(base_rate).clip(0.01, 0.99).to_numpy()

    return {
        "validation_log_loss": results, "chosen_model": best, "model": final, "test": test,
        "p_model": p_test, "p_constant": p_constant, "p_team": p_team,
    }


def describe(label: str, result: dict) -> dict:
    y = result["test"]["target"].to_numpy()
    race_ids = result["test"]["race_id"].to_numpy()
    out = {"label": label, "chosen_model": result["chosen_model"], "test_rows": int(len(y)),
           "test_dnf_rate": float(y.mean()),
           "validation_log_loss": {k: round(v, 4) for k, v in result["validation_log_loss"].items()}}
    for name, p in [("model", result["p_model"]), ("team_dnf_rate_baseline", result["p_team"]),
                    ("constant_baseline", result["p_constant"])]:
        out[name] = {k: round(v, 4) for k, v in score(y, p).items()}
    low, high = bootstrap_log_loss_gap(race_ids, y, result["p_model"], result["p_constant"])
    out["log_loss_gap_vs_constant_95ci"] = [round(low, 4), round(high, 4)]
    low, high = bootstrap_log_loss_gap(race_ids, y, result["p_model"], result["p_team"])
    out["log_loss_gap_vs_team_baseline_95ci"] = [round(low, 4), round(high, 4)]
    return out


def calibration_plot(result: dict, path: pathlib.Path) -> None:
    y = result["test"]["target"]
    frac, mean_pred = calibration_curve(y, result["p_model"], n_bins=5, strategy="quantile")
    plt.figure(figsize=(5, 5))
    plt.plot([0, max(mean_pred.max(), frac.max())], [0, max(mean_pred.max(), frac.max())], "--", color="grey", label="perfect")
    plt.plot(mean_pred, frac, "o-", label="model")
    plt.xlabel("Predicted DNF probability")
    plt.ylabel("Observed DNF rate")
    plt.title("DNF model calibration (2024-2025 test)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    PREDICTIONS.mkdir(parents=True, exist_ok=True)
    df = prepare(load_data())
    print(f"{len(df)} driver-races, DNF rate {df['target'].mean():.1%}")

    everything = ["grid_and_qualifying", "driver_form", "team_form", "circuit_history", "weather", "context"]
    no_weather = [g for g in everything if g != "weather"]
    full = run_experiment(df, columns_for(everything))
    dry = run_experiment(df, columns_for(no_weather))
    reports = [describe("all features", full), describe("without weather", dry)]

    for report in reports:
        print(f"\n== {report['label']} (chosen model: {report['chosen_model']}) ==")
        print(f"test rows {report['test_rows']}, test DNF rate {report['test_dnf_rate']:.1%}")
        for key in ["model", "team_dnf_rate_baseline", "constant_baseline"]:
            print(f"{key:26s}", report[key])
        print("log loss gap vs constant (95% CI, negative is better):", report["log_loss_gap_vs_constant_95ci"])
        print("log loss gap vs team baseline (95% CI):", report["log_loss_gap_vs_team_baseline_95ci"])

    gap = reports[0]["model"]["log_loss"] - reports[1]["model"]["log_loss"]
    print(f"\nEffect of adding weather on test log loss: {gap:+.4f} (negative means weather helped)")

    features = columns_for(everything)
    importance = permutation_importance(
        full["model"], full["test"][features], full["test"]["target"],
        scoring="neg_log_loss", n_repeats=10, random_state=0,
    )
    ranked = sorted(zip(features, importance.importances_mean), key=lambda item: -item[1])
    print("\nMost useful features (drop in log loss when shuffled):")
    for name, value in ranked[:10]:
        print(f"  {name:40s} {value:.4f}")

    calibration_plot(full, REPORTS / "dnf_calibration.png")
    (REPORTS / "dnf_metrics.json").write_text(json.dumps(reports, indent=2))
    out = full["test"][["result_id", "race_id", "driver_id", "target"]].copy()
    out["p_dnf"] = full["p_model"]
    out.to_csv(PREDICTIONS / "dnf_test_predictions.csv", index=False)
    print(f"\nSaved metrics and a calibration plot to {REPORTS}, predictions to {PREDICTIONS}")


if __name__ == "__main__":
    main()
