import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss, log_loss, mean_absolute_error, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import common as C

REPORTS = pathlib.Path("ml/reports")
PREDICTIONS = pathlib.Path("data/predictions")


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Keep drivers who started the race and make the targets plain numbers."""
    df = df[df["finish_class"] != "did_not_start"]
    df = df[df["finish_position"].notna()]
    df = C.add_basic_columns(df)
    df["is_win"] = df["is_win"].astype(int)
    df["is_podium"] = df["is_podium"].astype(int)
    return df


def make_classifiers() -> dict:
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


def make_regressors() -> dict:
    return {
        "ridge": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
            Ridge(alpha=10.0),
        ),
        "gradient_boosting": HistGradientBoostingRegressor(
            max_depth=3, learning_rate=0.05, max_iter=200,
            min_samples_leaf=40, l2_regularization=1.0, random_state=0,
        ),
    }


def normalise_within_race(frame: pd.DataFrame, p: np.ndarray, total: float) -> np.ndarray:
    """Rescale so each race's probabilities add up to the number of winners (1) or podium places (3)."""
    race_sum = pd.Series(p, index=frame.index).groupby(frame["race_id"]).transform("sum").to_numpy()
    return C.clip(np.minimum(p / race_sum * total, 0.999))


def classify(df: pd.DataFrame, features: list, target: str, total: float) -> dict:
    train, valid, test = C.split_by_season(df)
    train_valid = pd.concat([train, valid])

    validation = {}
    for name, model in make_classifiers().items():
        model.fit(train[features], train[target])
        p = normalise_within_race(valid, model.predict_proba(valid[features])[:, 1], total)
        validation[name] = log_loss(valid[target], p)
    best = min(validation, key=validation.get)

    final = make_classifiers()[best].fit(train_valid[features], train_valid[target])
    p_model = normalise_within_race(test, final.predict_proba(test[features])[:, 1], total)

    grid_only = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    grid_only.fit(train_valid[["grid_position"]], train_valid[target])
    p_grid = normalise_within_race(test, grid_only.predict_proba(test[["grid_position"]])[:, 1], total)

    return {"target": target, "total": total, "chosen_model": best, "validation_log_loss": validation,
            "model": final, "features": features, "test": test, "p_model": p_model, "p_grid": p_grid,
            "p_constant": np.full(len(test), train_valid[target].mean())}


def top_k_hit_rate(test: pd.DataFrame, p: np.ndarray, target: str, k: int) -> float:
    """For each race take the k drivers we rate highest and count how many really achieved the target."""
    shares = []
    for _, group in test.assign(p=p).groupby("race_id"):
        shares.append(group.nlargest(k, "p")[target].sum() / k)
    return float(np.mean(shares))


def describe_classifier(result: dict) -> dict:
    target, test = result["target"], result["test"]
    y = test[target].to_numpy()
    k = 1 if target == "is_win" else 3
    out = {"target": target, "chosen_model": result["chosen_model"], "test_rows": int(len(y)),
           "test_positive_rate": float(y.mean()),
           "validation_log_loss": {k_: round(v, 4) for k_, v in result["validation_log_loss"].items()}}
    for name, p in [("model", result["p_model"]), ("grid_only_baseline", result["p_grid"]),
                    ("constant_baseline", result["p_constant"])]:
        out[name] = {"log_loss": round(log_loss(y, C.clip(p)), 4), "brier": round(brier_score_loss(y, p), 4),
                     "roc_auc": round(roc_auc_score(y, p), 4)}
    out[f"top_{k}_hit_rate"] = {
        "model": round(top_k_hit_rate(test, result["p_model"], target, k), 4),
        "grid_only_baseline": round(top_k_hit_rate(test, result["p_grid"], target, k), 4),
    }
    out["log_loss_gap_vs_grid_95ci"] = C.race_bootstrap(
        test["race_id"].to_numpy(),
        lambda idx: log_loss(y[idx], C.clip(result["p_model"][idx])) - log_loss(y[idx], C.clip(result["p_grid"][idx])),
    )
    return out


def regress(df: pd.DataFrame, features: list) -> dict:
    train, valid, test = C.split_by_season(df)
    train_valid = pd.concat([train, valid])
    validation = {}
    for name, model in make_regressors().items():
        model.fit(train[features], train["finish_position"])
        validation[name] = mean_absolute_error(valid["finish_position"], model.predict(valid[features]))
    best = min(validation, key=validation.get)
    final = make_regressors()[best].fit(train_valid[features], train_valid["finish_position"])
    return {"chosen_model": best, "validation_mae": validation, "model": final, "test": test,
            "pred": final.predict(test[features])}


def mean_rank_correlation(test: pd.DataFrame, pred: np.ndarray) -> float:
    """Spearman correlation between predicted and actual order, averaged over races."""
    values = []
    for _, group in test.assign(pred=pred).groupby("race_id"):
        if group["pred"].nunique() > 1:
            values.append(group["pred"].corr(group["finish_position"], method="spearman"))
    return float(np.nanmean(values))


def describe_regression(result: dict) -> dict:
    test = result["test"]
    y = test["finish_position"].to_numpy()
    grid = test["grid_position"].to_numpy()
    form = test["driver_avg_finish_last5"].fillna(10.5).to_numpy()
    out = {"chosen_model": result["chosen_model"], "test_rows": int(len(y)),
           "validation_mae": {k: round(v, 3) for k, v in result["validation_mae"].items()}}
    for name, pred in [("model", result["pred"]), ("grid_baseline", grid), ("recent_form_baseline", form)]:
        out[name] = {"mae": round(mean_absolute_error(y, pred), 3),
                     "mean_race_spearman": round(mean_rank_correlation(test, pred), 3)}
    out["mae_gap_vs_grid_95ci"] = C.race_bootstrap(
        test["race_id"].to_numpy(),
        lambda idx: mean_absolute_error(y[idx], result["pred"][idx]) - mean_absolute_error(y[idx], grid[idx]),
    )
    return out


def calibration_plot(result: dict, path: pathlib.Path) -> None:
    frac, mean_pred = calibration_curve(result["test"][result["target"]], result["p_model"], n_bins=6, strategy="quantile")
    top = max(mean_pred.max(), frac.max())
    plt.figure(figsize=(5, 5))
    plt.plot([0, top], [0, top], "--", color="grey", label="perfect")
    plt.plot(mean_pred, frac, "o-", label="model")
    plt.xlabel("Predicted podium probability")
    plt.ylabel("Observed podium rate")
    plt.title("Podium model calibration (2024-2025 test)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()


def print_classifier(report: dict) -> None:
    print(f"\n== {report['target']} (chosen model: {report['chosen_model']}) ==")
    print(f"test rows {report['test_rows']}, positive rate {report['test_positive_rate']:.1%}")
    for key in ["model", "grid_only_baseline", "constant_baseline"]:
        print(f"{key:20s}", report[key])
    hit_key = [k for k in report if k.startswith("top_")][0]
    print(f"{hit_key}:", report[hit_key])
    print("log loss gap vs grid-only baseline (95% CI, negative is better):", report["log_loss_gap_vs_grid_95ci"])


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    PREDICTIONS.mkdir(parents=True, exist_ok=True)
    df = prepare(C.load_data())
    features = C.columns_for(C.ALL_GROUPS)
    print(f"{len(df)} driver-races from {df['race_id'].nunique()} races")

    win = classify(df, features, "is_win", total=1)
    podium = classify(df, features, "is_podium", total=3)
    position = regress(df, features)
    win_report, podium_report = describe_classifier(win), describe_classifier(podium)
    position_report = describe_regression(position)

    print_classifier(win_report)
    print_classifier(podium_report)
    print(f"\n== finishing position (chosen model: {position_report['chosen_model']}) ==")
    for key in ["model", "grid_baseline", "recent_form_baseline"]:
        print(f"{key:22s}", position_report[key])
    print("MAE gap vs grid baseline (95% CI, negative is better):", position_report["mae_gap_vs_grid_95ci"])

    importance = permutation_importance(
        podium["model"], podium["test"][features], podium["test"]["is_podium"],
        scoring="neg_log_loss", n_repeats=10, random_state=0,
    )
    print("\nWhat drives the podium model (drop in log loss when shuffled):")
    for name, value in sorted(zip(features, importance.importances_mean), key=lambda item: -item[1])[:10]:
        print(f"  {name:40s} {value:.4f}")

    calibration_plot(podium, REPORTS / "podium_calibration.png")
    (REPORTS / "results_metrics.json").write_text(json.dumps([win_report, podium_report, position_report], indent=2))
    out = win["test"][["result_id", "race_id", "driver_id", "grid_position", "finish_position"]].copy()
    out["p_win"] = win["p_model"]
    out["p_podium"] = podium["p_model"]
    out["predicted_finish"] = position["pred"]
    out.to_csv(PREDICTIONS / "results_test_predictions.csv", index=False)
    print(f"\nSaved metrics and a calibration plot to {REPORTS}, predictions to {PREDICTIONS}")


if __name__ == "__main__":
    main()
