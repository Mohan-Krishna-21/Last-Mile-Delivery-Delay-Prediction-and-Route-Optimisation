"""Meaningful unit and integration tests for Project 1."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import ARTIFACTS_DIR, DB_PATH, SQL_DIR  # noqa: E402
from src.features import ALL_FEATURE_COLUMNS  # noqa: E402
from src.route_optimizer import (  # noqa: E402
    build_distance_matrix_km,
    solve_nearest_neighbour_cvrp,
    solve_ortools_cvrp,
)
from src.utils import haversine_km, load_named_queries  # noqa: E402


def test_haversine_known_distance() -> None:
    """Haversine distance between São Paulo and Rio de Janeiro should be ~355–365 km."""
    sp = (-23.5505, -46.6333)
    rio = (-22.9068, -43.1729)
    dist = haversine_km(sp[0], sp[1], rio[0], rio[1])
    assert 350.0 <= dist <= 370.0
    assert haversine_km(sp[0], sp[1], sp[0], sp[1]) == 0.0


def test_no_post_order_leakage_in_features() -> None:
    """Ensure post-order timestamps and review scores are never in model features."""
    forbidden = {
        "order_delivered_customer_date",
        "order_delivered_carrier_date",
        "order_approved_at",
        "review_score",
        "is_late",
    }
    assert forbidden.isdisjoint(set(ALL_FEATURE_COLUMNS))


def test_sql_queries_parsed() -> None:
    """All five analytical SQL queries must load cleanly from sql/analysis_queries.sql."""
    queries = load_named_queries(SQL_DIR / "analysis_queries.sql")
    expected = {
        "overall_summary",
        "late_rate_by_state",
        "late_rate_by_seller",
        "late_rate_by_month",
        "review_score_vs_delay",
    }
    assert expected.issubset(queries.keys())


def test_cvrp_respects_capacity_and_beats_or_matches_baseline() -> None:
    """OR-Tools CVRP must visit every node once, respect vehicle capacity, and be <= NN."""
    coords = [
        (-23.5505, -46.6333),
        (-23.5600, -46.6500),
        (-23.5800, -46.6700),
        (-23.5200, -46.6100),
        (-23.5100, -46.5900),
        (-23.6000, -46.6400),
        (-23.6100, -46.6200),
    ]
    dist = build_distance_matrix_km(coords)
    nn = solve_nearest_neighbour_cvrp(dist, fleet_size=2, capacity=4)
    ort = solve_ortools_cvrp(dist, fleet_size=2, capacity=4, time_limit_sec=2)

    visited = [node for route in ort["routes"] for node in route[1:-1]]
    assert sorted(visited) == [1, 2, 3, 4, 5, 6]
    assert all(len(r) - 2 <= 4 for r in ort["routes"])
    assert ort["total_distance_km"] <= nn["total_distance_km"] + 1e-6


def test_generated_artifacts_exist_and_valid() -> None:
    """If pipeline has run, verify DB and JSON artifacts contain expected keys."""
    if not DB_PATH.exists():
        return
    model_metrics = json.loads((ARTIFACTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    routing_metrics = json.loads((ARTIFACTS_DIR / "routing_metrics.json").read_text(encoding="utf-8"))
    assert model_metrics["train_rows"] > 0 and model_metrics["test_rows"] > 0
    assert "pr_auc" in model_metrics["models"]["Logistic Regression"]["default_0_5"]
    assert routing_metrics["ortools_cvrp"]["total_distance_km"] > 0
