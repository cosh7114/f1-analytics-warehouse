import json
import pathlib
import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="F1 Analytics Warehouse",
    page_icon="🏎️",
    layout="wide"
)

DB_PATH = "f1.duckdb"
REPORTS_DIR = pathlib.Path("ml/reports")
PREDICTIONS_CSV = pathlib.Path("data/predictions/results_test_predictions.csv")


@st.cache_data
def query_df(sql: str) -> pd.DataFrame:
    with duckdb.connect(DB_PATH, read_only=True) as con:
        return con.execute(sql).df()


st.title("🏎️ F1 Analytics Warehouse")
st.caption("Live interactive analytics on DuckDB marts & ML predictions (2018–2025)")

tab_season, tab_race, tab_driver, tab_ml = st.tabs(
    ["Season Overview", "Race Report", "Driver Profile", "ML Predictions"]
)

# ============================================================
# SEASON OVERVIEW
# ============================================================

with tab_season:
    seasons = query_df(
        "select distinct season from marts.rpt_race_summary order by season desc"
    )["season"].tolist()

    season = st.selectbox("Select Season", seasons, index=0)

    races = query_df(
        f"""
        select *
        from marts.rpt_race_summary
        where season = {season}
        order by round
        """
    )

    d_standings = query_df(f"""
        select
            r.round,
            r.race_name,
            d.full_name as driver,
            s.points,
            s.championship_position
        from marts.fct_driver_standings s
        join marts.dim_driver d on s.driver_id = d.driver_id
        join marts.dim_race r on s.race_id = r.race_id
        where r.season = {season}
        order by r.round, s.championship_position
    """)

    c_standings = query_df(f"""
        select
            r.round,
            c.constructor_name as team,
            s.points
        from marts.fct_constructor_standings s
        join marts.dim_constructor c on s.constructor_id = c.constructor_id
        join marts.dim_race r on s.race_id = r.race_id
        where r.season = {season}
        order by r.round, s.points desc
    """)

    last_round = d_standings["round"].max()

    final_d = d_standings[
        d_standings["round"] == last_round
    ].sort_values("points", ascending=False)

    final_c = c_standings[
        c_standings["round"] == last_round
    ].sort_values("points", ascending=False)

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Drivers' Champion",
        final_d.iloc[0]["driver"],
        f"{final_d.iloc[0]['points']:.0f} pts"
    )

    c2.metric(
        "Constructors' Champion",
        final_c.iloc[0]["team"],
        f"{final_c.iloc[0]['points']:.0f} pts"
    )

    c3.metric(
        "Total Races",
        len(races),
        f"{int(races['had_rain'].fillna(False).sum())} wet races"
    )

    c4.metric(
        "Safety Car Races",
        int((races["safety_car_periods"].fillna(0) > 0).sum())
    )

    top_drivers = final_d.head(10)["driver"].tolist()

    fig_d = px.line(
        d_standings[d_standings["driver"].isin(top_drivers)],
        x="round",
        y="points",
        color="driver",
        markers=True,
        title=f"{season} Drivers' Championship Progression (Top 10)"
    )

    st.plotly_chart(fig_d, use_container_width=True)

    fig_c = px.line(
        c_standings,
        x="round",
        y="points",
        color="team",
        markers=True,
        title=f"{season} Constructors' Championship Progression"
    )

    st.plotly_chart(fig_c, use_container_width=True)

    st.subheader("Race Calendar & Winners")

    st.dataframe(
        races[
            [
                "round",
                "race_name",
                "race_date",
                "winner_name",
                "winner_team",
                "pole_sitter_name",
                "dnf_count",
                "safety_car_periods",
                "had_rain",
            ]
        ],
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# RACE REPORT
# ============================================================

with tab_race:
    col_s, col_r = st.columns([1, 3])

    with col_s:
        r_season = st.selectbox(
            "Season",
            seasons,
            key="race_season"
        )

    season_races = query_df(
        f"""
        select race_id, round, race_name
        from marts.rpt_race_summary
        where season = {r_season}
        order by round
        """
    )

    with col_r:
        race_labels = season_races.apply(
            lambda x: f"Round {x['round']}: {x['race_name']}",
            axis=1
        ).tolist()

        race_label = st.selectbox("Grand Prix", race_labels)

    race_id = int(
        season_races.iloc[race_labels.index(race_label)]["race_id"]
    )

    results = query_df(f"""
        select
            f.finish_position as pos,
            d.full_name as driver,
            coalesce(
                d.driver_code,
                upper(left(d.family_name, 3))
            ) as code,
            c.constructor_name as team,
            f.grid_position as grid,
            f.positions_gained as gained,
            f.points,
            s.finish_status as status
        from marts.fct_race_results f
        join marts.dim_driver d on f.driver_id = d.driver_id
        join marts.dim_constructor c on f.constructor_id = c.constructor_id
        join staging.stg_results s on f.result_id = s.result_id
        where f.race_id = {race_id}
        order by coalesce(f.finish_position, 99)
    """)

    laps = query_df(f"""
        select
            coalesce(
                d.driver_code,
                upper(left(d.family_name, 3))
            ) as code,
            l.lap_number,
            l.running_position,
            l.lap_time_seconds,
            l.is_clean_lap
        from marts.fct_laps l
        join marts.dim_driver d on l.driver_id = d.driver_id
        where l.race_id = {race_id}
        order by l.lap_number
    """)

    if not laps.empty:
        fig_pos = px.line(
            laps,
            x="lap_number",
            y="running_position",
            color="code",
            title="Lap-by-Lap Running Position"
        )

        fig_pos.update_yaxes(
            autorange="reversed",
            dtick=2
        )

        st.plotly_chart(fig_pos, use_container_width=True)

        clean_laps = laps[laps["is_clean_lap"] == True].copy()

        selected_codes = st.multiselect(
            "Compare Clean Lap Pace (Drivers)",
            options=results["code"].tolist(),
            default=results["code"].head(5).tolist()
        )

        if selected_codes:
            fig_pace = px.scatter(
                clean_laps[
                    clean_laps["code"].isin(selected_codes)
                ],
                x="lap_number",
                y="lap_time_seconds",
                color="code",
                title="Clean Lap Times (seconds)"
            )

            st.plotly_chart(fig_pace, use_container_width=True)

    else:
        st.info("Lap-by-lap telemetry is unavailable for this race.")

    st.subheader("Classification")

    st.dataframe(
        results,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# DRIVER PROFILE
# ============================================================

with tab_driver:
    drivers = query_df(
        """
        select driver_id, full_name
        from marts.dim_driver
        order by full_name
        """
    )

    default_idx = (
        int(
            drivers[
                drivers["driver_id"] == "max_verstappen"
            ].index[0]
        )
        if "max_verstappen" in drivers["driver_id"].values
        else 0
    )

    selected_driver = st.selectbox(
        "Driver",
        drivers["full_name"].tolist(),
        index=default_idx
    )

    driver_id = drivers[
        drivers["full_name"] == selected_driver
    ].iloc[0]["driver_id"]

    d_stats = query_df(f"""
        select
            r.season,
            max(c.constructor_name) as team,
            count(*) as starts,
            count(*) filter (where f.is_win) as wins,
            count(*) filter (where f.is_podium) as podiums,
            sum(f.points) as points,
            count(*) filter (where f.is_dnf) as dnfs
        from marts.fct_race_results f
        join marts.dim_race r on f.race_id = r.race_id
        join marts.dim_constructor c on f.constructor_id = c.constructor_id
        where f.driver_id = '{driver_id}'
        group by r.season
        order by r.season
    """)

    k1, k2, k3, k4 = st.columns(4)

    k1.metric("Starts", int(d_stats["starts"].sum()))
    k2.metric("Wins", int(d_stats["wins"].sum()))
    k3.metric("Podiums", int(d_stats["podiums"].sum()))
    k4.metric("Total Points", f"{d_stats['points'].sum():.1f}")

    st.plotly_chart(
        px.bar(
            d_stats,
            x="season",
            y="points",
            text="wins",
            title=f"{selected_driver} — Points per Season (bar label = wins)"
        ),
        use_container_width=True
    )

    st.dataframe(
        d_stats,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# ML PREDICTIONS
# ============================================================

with tab_ml:
    st.subheader("Holdout Evaluation Summary (2024–2025 Seasons)")

    res_json = REPORTS_DIR / "results_metrics.json"
    dnf_json = REPORTS_DIR / "dnf_metrics.json"

    summary_rows = []

    if res_json.exists():
        res_data = json.loads(res_json.read_text())

        for item in res_data:
            target = item.get("target")
            chosen = item.get("chosen_model", "")
            m = item.get("model", {})
            b = (
                item.get("grid_only_baseline")
                or item.get("grid_baseline")
                or {}
            )

            if target in ("is_win", "is_podium"):
                summary_rows.append(
                    {
                        "Target": (
                            "Race Win"
                            if target == "is_win"
                            else "Podium Finish"
                        ),
                        "Chosen Model": chosen.replace("_", " ").title(),
                        "Primary Metric": f"Log Loss: {m.get('log_loss'):.4f}",
                        "Grid Baseline": f"Log Loss: {b.get('log_loss'):.4f}",
                        "Secondary Metric": f"ROC AUC: {m.get('roc_auc'):.4f}",
                    }
                )

            elif target == "finish_position":
                summary_rows.append(
                    {
                        "Target": "Finishing Position",
                        "Chosen Model": chosen.replace("_", " ").title(),
                        "Primary Metric": f"MAE: {m.get('mae'):.3f} pos",
                        "Grid Baseline": f"MAE: {b.get('mae'):.3f} pos",
                        "Secondary Metric": (
                            f"Spearman: {m.get('mean_race_spearman'):.3f}"
                        ),
                    }
                )

    if dnf_json.exists():
        dnf_data = json.loads(dnf_json.read_text())

        all_feat = dnf_data[0] if isinstance(dnf_data, list) else dnf_data.get("all_features", dnf_data)
        m = all_feat.get("model", {})
        b = all_feat.get("constant_baseline", {})

        if m:
            summary_rows.append(
                {
                    "Target": "DNF Risk (Experimental)",
                    "Chosen Model": (
                        all_feat.get("chosen_model", "logistic")
                        .replace("_", " ")
                        .title()
                    ),
                    "Primary Metric": f"Log Loss: {m.get('log_loss'):.4f}",
                    "Grid Baseline": f"Constant: {b.get('log_loss', 0):.4f}",
                    "Secondary Metric": f"ROC AUC: {m.get('roc_auc'):.4f}",
                }
            )

    if summary_rows:
        st.dataframe(
            pd.DataFrame(summary_rows),
            use_container_width=True,
            hide_index=True
        )

    col_cal1, col_cal2 = st.columns(2)

    podium_cal = REPORTS_DIR / "podium_calibration.png"
    dnf_cal = REPORTS_DIR / "dnf_calibration.png"

    if podium_cal.exists():
        col_cal1.image(
            str(podium_cal),
            caption="Podium Model Calibration",
            use_container_width=True
        )

    if dnf_cal.exists():
        col_cal2.image(
            str(dnf_cal),
            caption="DNF Model Calibration",
            use_container_width=True
        )

    st.divider()

    st.subheader("Race-by-Race Predictions vs. Actual Results")

    if PREDICTIONS_CSV.exists():
        preds = pd.read_csv(PREDICTIONS_CSV)

        races_lookup = query_df(
            """
            select race_id, season, round, race_name
            from marts.dim_race
            """
        )

        drivers_lookup = query_df(
            """
            select driver_id, full_name
            from marts.dim_driver
            """
        )

        preds = preds.merge(
            races_lookup,
            on="race_id"
        ).merge(
            drivers_lookup,
            on="driver_id"
        )

        preds = preds.sort_values(
            ["season", "round"],
            ascending=[False, True]
        )

        race_options = (
            preds.apply(
                lambda x: (
                    f"{x['season']} R{x['round']:02d} — {x['race_name']}"
                ),
                axis=1
            )
            .unique()
            .tolist()
        )

        pred_race = st.selectbox(
            "Select Holdout Race",
            race_options
        )

        sub = preds[
            preds.apply(
                lambda x: (
                    f"{x['season']} R{x['round']:02d} — {x['race_name']}"
                ),
                axis=1
            ) == pred_race
        ].copy()

        sub = sub.sort_values(
            "p_podium",
            ascending=False
        )

        display_cols = pd.DataFrame(
            {
                "Driver": sub["full_name"],
                "Grid": sub["grid_position"],
                "Actual Finish": sub["finish_position"],
                "Predicted Finish": sub["predicted_finish"].round(1),
                "Win Prob (%)": (sub["p_win"] * 100).round(1),
                "Podium Prob (%)": (sub["p_podium"] * 100).round(1),
            }
        )

        st.dataframe(
            display_cols,
            use_container_width=True,
            hide_index=True
        )

        fig_prob = px.bar(
            display_cols.head(10),
            x="Driver",
            y=["Podium Prob (%)", "Win Prob (%)"],
            barmode="group",
            title=f"Top 10 Predicted Contenders — {pred_race}"
        )

        st.plotly_chart(
            fig_prob,
            use_container_width=True
        )

    else:
        st.info("Prediction results CSV not found.")
