# Prediction Models: Plan and Rules

_Last updated: 5 December 2026._ This is the design for the machine learning layer. The data lives in the `ml` schema of the warehouse (`ml.ml_pre_race_features` first, with in-race lap snapshots to follow).

## 1. The most important rule: when is the prediction made?

A model can only use information that exists at the moment of the prediction. Tyre choices and pit strategy are only known **during** the race, so they cannot honestly predict a race from before it starts. They are legitimate inputs for a model that predicts **during** the race. So there are three prediction moments, each with its own table and model.

| Moment | Known at that moment | Used for |
|---|---|---|
| **A. After qualifying** | Grid, qualifying gap, driver and team form, circuit history, championship situation, era | Win, podium, finishing position, DNF |
| **B. At the start of the race** | Everything in A, plus starting tyres and (a stand-in for) weather | Same targets, slightly sharper |
| **C. During the race (lap N)** | Everything in B, plus current position, gaps, tyre compound and age, stops made so far, safety car status, rain now, laps remaining | Final finishing position and podium chance, updated lap by lap |

Table A and B features are built in `ml_pre_race_features`. Table C (`ml_in_race_snapshots`) comes later.

**Weather caveat:** the warehouse holds the weather that actually happened. A real pre-race model would only have a forecast, which is less precise. So any score from a model using weather is optimistic, and we say so in the write-up.

## 2. The models

| # | Model | Target | Moment | Baseline to beat | Main metrics |
|---|---|---|---|---|---|
| M1 | **DNF probability** | `is_dnf` (also mechanical vs incident) | A or B | Team DNF rate | Log loss, Brier score, calibration plot, PR-AUC |
| M2 | **Win and podium probability** | `is_win`, `is_podium` | A or B | Grid order; pole wins | Log loss, Brier, top-3 hit rate per race |
| M3 | **Expected finishing position** | `finish_position` | A or B | Grid position | MAE, Spearman rank correlation per race |
| M4 | **In-race finish prediction** | `finish_position`, `is_podium` | C | Current position | Error by lap checkpoint (should shrink as the race goes on) |
| M5 | **Pit strategy effect** | Places gained by number of stops and compound order | Analysis, not a forecast | Grid-adjusted comparison | Effect sizes with uncertainty; do not claim cause |
| M6 | **Safety car probability** | At least one safety car in the race | Race level | Circuit base rate | Brier score, with uncertainty (only about 170 races) |
| M7 | **Tyre degradation model** | `degradation_seconds_per_lap` per stint | Analysis | Compound average | MAE; feeds a simple strategy simulator |
| M8 | **Pit stop duration** | `duration_seconds` | Analysis | Team median | MAE |

Build order: **M1, then M2 and M3, then M4**, then the analysis models.

## 3. Validation protocol

1. **Split by time, and by race.** Train on 2018 to 2022, tune on 2023, and report the final score once on 2024 and 2025. Never put rows of the same race in both train and test. Also run an expanding-window check (train 2018 to N, test N+1) to see how stable the results are.
2. **Baselines first.** A model that cannot beat "grid order" or "team DNF rate" is not worth showing. Report the baseline next to every model.
3. **Calibration.** For probability models, check that "20 percent" events happen about 20 percent of the time. Plot it.
4. **Uncertainty.** With about 3,400 driver-races and a few hundred DNFs, scores wobble. Resample whole races (bootstrap) to put an interval on every metric.
5. **Explain it.** Use SHAP values or simple coefficients to show what drives each prediction.
6. **Track experiments** in MLflow, and keep a one-page model card per model: purpose, data, moment, metrics, limits.

## 4. Known traps

- **Lookahead leakage.** Form features use window frames that stop one row before the current race. The test `assert_no_lookahead_in_driver_form` guards this.
- **Era change in 2022.** New regulations changed pace and reliability, so `is_ground_effect_era` is included, and we should compare train and test performance inside each era.
- **Grid versus qualifying.** Grid position includes penalties, qualifying position does not. Both are included on purpose.
- **Small, noisy outcomes.** Incident DNFs (crashes) are largely random. Mechanical DNFs are far more predictable from team reliability. Model them separately and expect modest skill.
- **Survivorship in tyre data.** Long stints exist because the car was fast. Compare within a stint, never by pooling laps.
- **2020** was a shortened season and **2021 Belgium** barely ran. Check both before drawing conclusions.

## 5. Tools

scikit-learn (logistic regression, gradient boosting), XGBoost or LightGBM, SHAP, MLflow. Snowpark and Snowflake ML are an option once the warehouse moves to Snowflake.
