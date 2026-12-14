"""Streamlit dashboard for Order-Time Delivery Delay Risk & OR-Tools Route Optimisation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import folium
import joblib
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    ARTIFACTS_DIR,
    DB_PATH,
    DEPOT_LAT,
    DEPOT_LNG,
    DEPOT_NAME,
    FIGURES_DIR,
    FLEET_SIZE,
    RANDOM_SEED,
    SAMPLE_ORDER_COUNT,
    VEHICLE_CAPACITY_ORDERS,
)
from src.route_optimizer import (  # noqa: E402
    build_distance_matrix_km,
    sample_city_orders,
    solve_nearest_neighbour_cvrp,
    solve_ortools_cvrp,
)


st.set_page_config(
    page_title="Last-Mile Delay Prediction & Route Optimisation",
    layout="wide",
)


@st.cache_resource
def load_model_bundle():
    model_path = ARTIFACTS_DIR / "delay_model.joblib"
    if not model_path.exists():
        return None
    return joblib.load(model_path)


@st.cache_data
def load_json_artifact(filename: str):
    path = ARTIFACTS_DIR / filename
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data
def compute_routes_cached(n_orders: int, fleet_size: int, capacity: int):
    orders_df = sample_city_orders(db_path=DB_PATH, n_orders=n_orders, seed=RANDOM_SEED)
    coords = [(DEPOT_LAT, DEPOT_LNG)] + list(zip(orders_df["lat"], orders_df["lng"]))
    dist_km = build_distance_matrix_km(coords)
    nn_res = solve_nearest_neighbour_cvrp(dist_km, fleet_size=fleet_size, capacity=capacity)
    or_res = solve_ortools_cvrp(dist_km, fleet_size=fleet_size, capacity=capacity, time_limit_sec=3)
    return orders_df, coords, nn_res, or_res


def build_route_folium_map(
    coords: list[tuple[float, float]],
    orders_df: pd.DataFrame,
    routes: list[list[int]],
    route_distances: list[float],
    title: str,
) -> folium.Map:
    """Create an interactive Folium map of depot, delivery stops, and vehicle routes."""
    m = folium.Map(location=[DEPOT_LAT, DEPOT_LNG], zoom_start=11, tiles="OpenStreetMap")
    folium.Marker(
        location=[DEPOT_LAT, DEPOT_LNG],
        popup=f"<b>{DEPOT_NAME}</b><br>(Assumed Depot)",
        tooltip="Assumed Central Depot",
        icon=folium.Icon(color="red", icon="home", prefix="fa"),
    ).add_to(m)

    colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22"]
    for v_idx, route in enumerate(routes):
        if len(route) <= 2:
            continue
        color = colors[v_idx % len(colors)]
        pts = [[coords[node][0], coords[node][1]] for node in route]
        folium.PolyLine(
            locations=pts,
            color=color,
            weight=3.5,
            opacity=0.85,
            tooltip=f"Vehicle {v_idx + 1}: {len(route) - 2} stops | {route_distances[v_idx]:.2f} km",
        ).add_to(m)

        for seq, node in enumerate(route[1:-1], start=1):
            row = orders_df.iloc[node - 1]
            folium.CircleMarker(
                location=[coords[node][0], coords[node][1]],
                radius=5,
                color=color,
                fill=True,
                fill_opacity=0.9,
                popup=(
                    f"<b>Vehicle {v_idx + 1} — Stop #{seq}</b><br>"
                    f"Order: {row['order_id'][:10]}...<br>"
                    f"ZIP Prefix: {int(row['customer_zip_code_prefix'])}<br>"
                    f"Weight: {row['total_weight_g']:.0f} g"
                ),
            ).add_to(m)

    title_html = f"<h4 style='margin:6px 10px;font-family:sans-serif'>{title}</h4>"
    m.get_root().html.add_child(folium.Element(title_html))
    return m


def main() -> None:
    st.title("Last-Mile Delivery Delay Prediction & Route Optimisation")
    st.caption(
        "Built on the Olist Brazilian E-Commerce dataset (SQLite + Order-Time ML + Google OR-Tools CVRP)."
    )

    bundle = load_model_bundle()
    model_metrics = load_json_artifact("model_metrics.json")
    sql_metrics = load_json_artifact("sql_metrics.json")

    if bundle is None or model_metrics is None:
        st.error(
            "Trained model artifacts not found. Run `python -m src.run_all` from the project root first."
        )
        return

    tab_predict, tab_route, tab_insights = st.tabs(
        ["Order-Time Delay Predictor", "Route Optimisation Map", "SQL & Model Analytics"]
    )

    # ------------------------------------------------------------------
    # Tab 1: Order-Time Delay Risk Prediction
    # ------------------------------------------------------------------
    with tab_predict:
        st.subheader("Predict Late-Delivery Risk at Order Checkout")
        st.info(
            "Only features available at order placement are used (no post-purchase carrier or "
            "approval timestamps). Model was trained and tested chronologically."
        )

        ref = bundle["train_reference"]
        col1, col2, col3 = st.columns(3)

        with col1:
            customer_state = st.selectbox(
                "Customer State",
                ref["known_states"],
                index=ref["known_states"].index("SP") if "SP" in ref["known_states"] else 0,
            )
            seller_state = st.selectbox(
                "Seller State",
                ref["known_states"],
                index=ref["known_states"].index("SP") if "SP" in ref["known_states"] else 0,
            )
            primary_category = st.selectbox(
                "Product Category",
                ref["known_categories"],
                index=0,
            )
            primary_payment_type = st.selectbox(
                "Payment Type",
                ref["known_payment_types"],
                index=0,
            )

        with col2:
            estimated_lead_days = st.slider("Estimated Delivery Window (days)", 2.0, 60.0, 21.0, 0.5)
            haversine_distance_km = st.slider(
                "Seller-to-Customer Straight-Line Distance (km)", 1.0, 3500.0, 350.0, 10.0
            )
            total_price = st.number_input("Total Order Price (BRL)", min_value=1.0, value=120.0, step=10.0)
            total_freight = st.number_input("Total Freight Cost (BRL)", min_value=0.0, value=22.0, step=2.0)

        with col3:
            item_count = st.number_input("Items in Order", min_value=1, max_value=20, value=1)
            total_weight_g = st.number_input("Total Package Weight (g)", min_value=50.0, value=800.0, step=100.0)
            purchase_month = st.slider("Purchase Month", 1, 12, 5)
            purchase_dayofweek = st.slider("Day of Week (0=Mon, 6=Sun)", 0, 6, 2)
            purchase_hour = st.slider("Purchase Hour (0–23)", 0, 23, 14)

        input_row = pd.DataFrame(
            [
                {
                    "estimated_lead_days": estimated_lead_days,
                    "purchase_hour": purchase_hour,
                    "purchase_dayofweek": purchase_dayofweek,
                    "purchase_month": purchase_month,
                    "is_weekend": int(purchase_dayofweek >= 5),
                    "item_count": item_count,
                    "unique_product_count": item_count,
                    "unique_seller_count": 1,
                    "total_price": total_price,
                    "total_freight": total_freight,
                    "freight_ratio": total_freight / (total_price + 1e-6),
                    "total_weight_g": total_weight_g,
                    "max_weight_g": total_weight_g / max(item_count, 1),
                    "total_volume_cm3": 4000.0 * item_count,
                    "avg_photos_qty": 2.0,
                    "payment_value": total_price + total_freight,
                    "max_installments": 3,
                    "payment_count": 1,
                    "haversine_distance_km": haversine_distance_km,
                    "same_state": int(customer_state == seller_state),
                    "customer_lat": -23.55 if customer_state == "SP" else -15.79,
                    "customer_lng": -46.63 if customer_state == "SP" else -47.88,
                    "primary_payment_type": primary_payment_type,
                    "customer_state": customer_state,
                    "primary_seller_state": seller_state,
                    "primary_category": primary_category,
                    "primary_seller_id": "unknown_seller",
                }
            ]
        )

        prob = float(bundle["model"].predict_proba(input_row)[0, 1])
        thr = float(bundle["tuned_threshold"])
        risk_label = "HIGH DELAY RISK" if prob >= thr else ("MODERATE RISK" if prob >= thr * 0.65 else "LOW RISK")

        m1, m2, m3 = st.columns(3)
        m1.metric("Predicted Late Probability", f"{prob:.1%}")
        m2.metric("Alert Threshold (Balanced)", f"{thr:.1%}")
        m3.metric("Risk Classification", risk_label)

        with st.expander("Held-Out Chronological Test Metrics"):
            best_name = model_metrics["best_model_name"]
            st.write(
                f"**Selected Model:** {best_name} | "
                f"Train rows: {model_metrics['train_rows']:,} | Test rows: {model_metrics['test_rows']:,} "
                f"(split `{model_metrics['split_date']}`)"
            )
            rows = []
            for mname, mvals in model_metrics["models"].items():
                d = mvals["default_0_5"]
                rows.append(
                    {
                        "Model": mname,
                        "Precision": d["precision"],
                        "Recall": d["recall"],
                        "F1": d["f1"],
                        "PR-AUC": d["pr_auc"],
                        "Threshold": d["threshold"],
                    }
                )
            st.dataframe(pd.DataFrame(rows), use_container_width=True)

    # ------------------------------------------------------------------
    # Tab 2: City Route Optimisation (OR-Tools vs Nearest-Neighbour)
    # ------------------------------------------------------------------
    with tab_route:
        st.subheader("São Paulo Last-Mile Route Optimisation (OR-Tools CVRP vs. Nearest-Neighbour)")
        st.warning(
            "**Honest Scope & Assumptions:** The Olist dataset contains no vehicle fleet, depot, driver, "
            "or road-network travel-time information. Therefore, this module assumes:\n"
            f"- **Depot:** {DEPOT_NAME} (`{DEPOT_LAT}, {DEPOT_LNG}`)\n"
            "- **Distance Metric:** Straight-line Haversine distance (km) from 5-digit ZIP centroids\n"
            "- **Fleet & Capacity:** Configurable homogeneous vehicles (`1 order = 1 capacity unit`)"
        )

        c1, c2, c3, c4 = st.columns(4)
        n_orders = c1.slider("Sampled City Orders", 20, 75, SAMPLE_ORDER_COUNT, 5)
        fleet_size = c2.slider("Assumed Fleet Size", 3, 8, FLEET_SIZE, 1)
        capacity = c3.slider("Vehicle Capacity (orders)", 8, 25, VEHICLE_CAPACITY_ORDERS, 1)
        view_choice = c4.selectbox("Map View", ["OR-Tools CVRP", "Nearest-Neighbour Baseline"])

        if fleet_size * capacity < n_orders:
            st.error("Total fleet capacity (`fleet_size × capacity`) must be >= number of orders.")
        elif DB_PATH.exists():
            orders_df, coords, nn_res, or_res = compute_routes_cached(n_orders, fleet_size, capacity)

            saved_km = nn_res["total_distance_km"] - or_res["total_distance_km"]
            saved_pct = 100.0 * saved_km / max(nn_res["total_distance_km"], 1e-6)

            k1, k2, k3 = st.columns(3)
            k1.metric("Nearest-Neighbour Distance", f"{nn_res['total_distance_km']:.2f} km")
            k2.metric("OR-Tools CVRP Distance", f"{or_res['total_distance_km']:.2f} km")
            k3.metric("Distance Saved", f"{saved_km:.2f} km ({saved_pct:.1f}%)")

            active = or_res if view_choice == "OR-Tools CVRP" else nn_res
            fmap = build_route_folium_map(
                coords,
                orders_df,
                active["routes"],
                active["route_distances_km"],
                f"{active['method']} — Total {active['total_distance_km']:.2f} km",
            )
            components.html(fmap._repr_html_(), height=540)

    # ------------------------------------------------------------------
    # Tab 3: SQL & Model Analytics
    # ------------------------------------------------------------------
    with tab_insights:
        st.subheader("SQL Exploratory Findings & Evaluation Charts")
        if sql_metrics:
            ov = sql_metrics["overall_summary"]
            a1, a2, a3, a4 = st.columns(4)
            a1.metric("Delivered Orders", f"{int(ov['total_delivered_orders']):,}")
            a2.metric("Late Orders", f"{int(ov['late_orders']):,}")
            a3.metric("Overall Late Rate", f"{ov['late_rate_pct']:.2f}%")
            a4.metric("Avg Actual vs Est. Days", f"{ov['avg_actual_days']}d vs {ov['avg_estimated_days']}d")

        fig_pairs = [
            ("fig_late_rate_by_state.png", "Late Delivery Rate by Customer State"),
            ("fig_late_rate_by_month.png", "Monthly Order Volume vs. Late Rate"),
            ("fig_review_score_vs_delay.png", "Customer Review Score by Delivery Timeliness"),
            ("fig_pr_curve.png", "Precision-Recall Curve (Chronological Test Split)"),
            ("fig_feature_importance.png", "Top Order-Time Feature Importances (PR-AUC Drop)"),
            ("fig_route_comparison.png", "Nearest-Neighbour vs. OR-Tools Spatial Routes"),
        ]
        for fname, caption in fig_pairs:
            fpath = FIGURES_DIR / fname
            if fpath.exists():
                st.image(str(fpath), caption=caption, use_container_width=True)


if __name__ == "__main__":
    main()
