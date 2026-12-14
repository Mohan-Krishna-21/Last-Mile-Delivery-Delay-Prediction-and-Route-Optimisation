"""City-level CVRP route optimisation using Google OR-Tools vs. Nearest-Neighbour baseline."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from src.config import (
    ARTIFACTS_DIR,
    DB_PATH,
    DEPOT_LAT,
    DEPOT_LNG,
    DEPOT_NAME,
    FIGURES_DIR,
    FLEET_SIZE,
    ORTOOLS_TIME_LIMIT_SEC,
    RANDOM_SEED,
    ROUTING_CITY,
    ROUTING_STATE,
    SAMPLE_ORDER_COUNT,
    SP_LAT_MAX,
    SP_LAT_MIN,
    SP_LNG_MAX,
    SP_LNG_MIN,
    VEHICLE_CAPACITY_ORDERS,
)
from src.utils import haversine_km


def sample_city_orders(
    db_path: Path = DB_PATH,
    city: str = ROUTING_CITY,
    state: str = ROUTING_STATE,
    n_orders: int = SAMPLE_ORDER_COUNT,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Sample delivered orders with valid ZIP coordinates in a single city."""
    query = """
    SELECT
        o.order_id,
        o.order_purchase_timestamp,
        c.customer_city,
        c.customer_state,
        c.customer_zip_code_prefix,
        z.lat,
        z.lng,
        COUNT(oi.order_item_id) AS item_count,
        COALESCE(SUM(p.product_weight_g), 500.0) AS total_weight_g
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN zip_geolocation z ON c.customer_zip_code_prefix = z.zip_code_prefix
    JOIN order_items oi ON o.order_id = oi.order_id
    LEFT JOIN products p ON oi.product_id = p.product_id
    WHERE o.order_status = 'delivered'
      AND LOWER(c.customer_city) = LOWER(?)
      AND c.customer_state = ?
      AND z.lat BETWEEN ? AND ?
      AND z.lng BETWEEN ? AND ?
    GROUP BY o.order_id
    ORDER BY o.order_purchase_timestamp
    """
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(
            query,
            conn,
            params=(city, state, SP_LAT_MIN, SP_LAT_MAX, SP_LNG_MIN, SP_LNG_MAX),
        )

    if len(df) < n_orders:
        raise ValueError(f"Requested {n_orders} orders in {city}, but found only {len(df)}.")

    # Deduplicate exact ZIP coordinates? Keep distinct orders (multiple deliveries can share a ZIP)
    sampled = df.sample(n=n_orders, random_state=seed).reset_index(drop=True)
    sampled["node_id"] = np.arange(1, len(sampled) + 1)
    return sampled


def build_distance_matrix_km(coords: List[Tuple[float, float]]) -> np.ndarray:
    """Build pairwise Haversine straight-line distance matrix (km) for depot + stops."""
    n = len(coords)
    mat = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            d = haversine_km(coords[i][0], coords[i][1], coords[j][0], coords[j][1])
            mat[i, j] = d
            mat[j, i] = d
    return mat


def solve_nearest_neighbour_cvrp(
    dist_km: np.ndarray,
    fleet_size: int = FLEET_SIZE,
    capacity: int = VEHICLE_CAPACITY_ORDERS,
) -> Dict[str, Any]:
    """Greedy capacity-constrained Nearest-Neighbour baseline starting from depot (node 0)."""
    n_nodes = dist_km.shape[0]
    unvisited = set(range(1, n_nodes))
    routes: List[List[int]] = []
    route_distances: List[float] = []

    for _ in range(fleet_size):
        if not unvisited:
            routes.append([0, 0])
            route_distances.append(0.0)
            continue

        route = [0]
        curr = 0
        load = 0
        total_km = 0.0

        while unvisited and load < capacity:
            nxt = min(unvisited, key=lambda j: dist_km[curr, j])
            total_km += float(dist_km[curr, nxt])
            route.append(nxt)
            unvisited.remove(nxt)
            curr = nxt
            load += 1

        total_km += float(dist_km[curr, 0])
        route.append(0)
        routes.append(route)
        route_distances.append(round(total_km, 3))

    if unvisited:
        raise RuntimeError(
            f"Nearest-Neighbour could not serve {len(unvisited)} stops within fleet capacity."
        )

    return {
        "method": "Nearest-Neighbour Baseline",
        "routes": routes,
        "route_distances_km": route_distances,
        "total_distance_km": round(float(sum(route_distances)), 3),
        "vehicles_used": sum(1 for r in routes if len(r) > 2),
    }


def solve_ortools_cvrp(
    dist_km: np.ndarray,
    fleet_size: int = FLEET_SIZE,
    capacity: int = VEHICLE_CAPACITY_ORDERS,
    time_limit_sec: int = ORTOOLS_TIME_LIMIT_SEC,
) -> Dict[str, Any]:
    """Solve Capacitated Vehicle Routing Problem (CVRP) using Google OR-Tools."""
    n_nodes = dist_km.shape[0]
    # Scale km -> meters as integers for OR-Tools solver
    dist_m = np.rint(dist_km * 1000.0).astype(int)
    demands = [0] + [1] * (n_nodes - 1)

    manager = pywrapcp.RoutingIndexManager(n_nodes, fleet_size, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return int(dist_m[from_node, to_node])

    transit_cb_idx = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_cb_idx)

    def demand_callback(from_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        return demands[from_node]

    demand_cb_idx = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_cb_idx,
        0,  # null capacity slack
        [capacity] * fleet_size,
        True,
        "Capacity",
    )

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.seconds = time_limit_sec

    solution = routing.SolveWithParameters(search_params)
    if solution is None:
        raise RuntimeError("OR-Tools failed to find a feasible CVRP solution.")

    routes: List[List[int]] = []
    route_distances: List[float] = []

    for vehicle_id in range(fleet_size):
        index = routing.Start(vehicle_id)
        route = [manager.IndexToNode(index)]
        route_km = 0.0
        while not routing.IsEnd(index):
            prev_node = manager.IndexToNode(index)
            index = solution.Value(routing.NextVar(index))
            next_node = manager.IndexToNode(index)
            route.append(next_node)
            route_km += float(dist_km[prev_node, next_node])
        routes.append(route)
        route_distances.append(round(route_km, 3))

    return {
        "method": "Google OR-Tools CVRP (GLS)",
        "routes": routes,
        "route_distances_km": route_distances,
        "total_distance_km": round(float(sum(route_distances)), 3),
        "vehicles_used": sum(1 for r in routes if len(r) > 2),
    }


def run_route_optimization(
    db_path: Path = DB_PATH,
    n_orders: int = SAMPLE_ORDER_COUNT,
    fleet_size: int = FLEET_SIZE,
    capacity: int = VEHICLE_CAPACITY_ORDERS,
    seed: int = RANDOM_SEED,
) -> Tuple[Dict[str, Any], pd.DataFrame]:
    """Run OR-Tools CVRP vs. Nearest-Neighbour on sampled São Paulo orders and save outputs."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    orders_df = sample_city_orders(db_path=db_path, n_orders=n_orders, seed=seed)
    coords = [(DEPOT_LAT, DEPOT_LNG)] + list(zip(orders_df["lat"], orders_df["lng"]))
    dist_km = build_distance_matrix_km(coords)

    nn_res = solve_nearest_neighbour_cvrp(dist_km, fleet_size=fleet_size, capacity=capacity)
    or_res = solve_ortools_cvrp(dist_km, fleet_size=fleet_size, capacity=capacity)

    savings_km = round(nn_res["total_distance_km"] - or_res["total_distance_km"], 3)
    savings_pct = round(
        100.0 * savings_km / max(nn_res["total_distance_km"], 1e-6), 2
    )

    summary = {
        "assumptions": {
            "city": ROUTING_CITY,
            "state": ROUTING_STATE,
            "depot_name": DEPOT_NAME,
            "depot_lat": DEPOT_LAT,
            "depot_lng": DEPOT_LNG,
            "sample_order_count": n_orders,
            "fleet_size": fleet_size,
            "vehicle_capacity_orders": capacity,
            "distance_metric": "Straight-line Haversine (no road network or traffic data in Olist)",
            "random_seed": seed,
        },
        "nearest_neighbour": nn_res,
        "ortools_cvrp": or_res,
        "distance_saved_km": savings_km,
        "distance_saved_pct": savings_pct,
    }

    (ARTIFACTS_DIR / "routing_metrics.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    orders_df.to_csv(ARTIFACTS_DIR / "routing_sample_orders.csv", index=False)

    _plot_route_comparison(coords, nn_res, or_res, summary)
    return summary, orders_df


def _plot_route_comparison(
    coords: List[Tuple[float, float]],
    nn_res: Dict[str, Any],
    or_res: Dict[str, Any],
    summary: Dict[str, Any],
) -> None:
    """Plot side-by-side spatial comparison of Nearest-Neighbour vs OR-Tools routes."""
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.5), sharex=True, sharey=True)
    vehicle_colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b", "#e377c2"]

    for ax, res in zip(axes, [nn_res, or_res]):
        for v_idx, route in enumerate(res["routes"]):
            if len(route) <= 2:
                continue
            lats = [coords[node][0] for node in route]
            lngs = [coords[node][1] for node in route]
            color = vehicle_colors[v_idx % len(vehicle_colors)]
            ax.plot(
                lngs,
                lats,
                marker="o",
                markersize=4.5,
                linewidth=1.6,
                color=color,
                label=f"Veh {v_idx + 1} ({len(route) - 2} stops, {res['route_distances_km'][v_idx]:.1f} km)",
            )
        ax.scatter(
            [coords[0][1]],
            [coords[0][0]],
            marker="*",
            s=220,
            color="#C0392B",
            zorder=10,
            label="Assumed Depot",
        )
        ax.set_title(f"{res['method']}\nTotal Haversine Distance: {res['total_distance_km']:.2f} km")
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
        ax.legend(fontsize=7.5, loc="best")
        ax.grid(True, alpha=0.3)

    fig.suptitle(
        f"São Paulo Last-Mile Route Comparison ({summary['assumptions']['sample_order_count']} Orders, "
        f"{summary['distance_saved_pct']:.1f}% Distance Saved by OR-Tools)",
        fontsize=12,
        fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_route_comparison.png", dpi=200)
    plt.close(fig)


def main() -> None:
    summary, _ = run_route_optimization()
    print(
        f"Nearest-Neighbour total: {summary['nearest_neighbour']['total_distance_km']:.2f} km | "
        f"OR-Tools total: {summary['ortools_cvrp']['total_distance_km']:.2f} km | "
        f"Saved: {summary['distance_saved_km']:.2f} km ({summary['distance_saved_pct']:.2f}%)"
    )


if __name__ == "__main__":
    main()
