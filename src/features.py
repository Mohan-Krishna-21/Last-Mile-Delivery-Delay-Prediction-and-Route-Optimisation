"""Strictly order-time feature engineering for Olist last-mile delay prediction."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import List, Tuple

import numpy as np
import pandas as pd

from src.config import DB_PATH
from src.utils import haversine_km_vectorized

NUMERIC_FEATURES: List[str] = [
    "estimated_lead_days",
    "purchase_hour",
    "purchase_dayofweek",
    "purchase_month",
    "is_weekend",
    "item_count",
    "unique_product_count",
    "unique_seller_count",
    "total_price",
    "total_freight",
    "freight_ratio",
    "total_weight_g",
    "max_weight_g",
    "total_volume_cm3",
    "avg_photos_qty",
    "payment_value",
    "max_installments",
    "payment_count",
    "haversine_distance_km",
    "same_state",
    "customer_lat",
    "customer_lng",
]

LOW_CARD_CAT_FEATURES: List[str] = [
    "primary_payment_type",
]

HIGH_CARD_CAT_FEATURES: List[str] = [
    "customer_state",
    "primary_seller_state",
    "primary_category",
    "primary_seller_id",
]

ALL_FEATURE_COLUMNS: List[str] = (
    NUMERIC_FEATURES + LOW_CARD_CAT_FEATURES + HIGH_CARD_CAT_FEATURES
)


def build_order_level_dataset(db_path: Path = DB_PATH) -> pd.DataFrame:
    """
    Query SQLite and assemble an order-level DataFrame containing strictly
    order-time features, purchase timestamp (for chronological split), and `is_late` target.

    Post-order columns (carrier handoff, actual delivery timestamp, approval lag,
    review score) are intentionally excluded from features to prevent data leakage.
    """
    query = """
    WITH item_enriched AS (
        SELECT
            oi.order_id,
            oi.order_item_id,
            oi.product_id,
            oi.seller_id,
            oi.price,
            oi.freight_value,
            COALESCE(ct.product_category_name_english, p.product_category_name, 'unknown') AS category_en,
            p.product_weight_g,
            p.product_length_cm,
            p.product_height_cm,
            p.product_width_cm,
            p.product_photos_qty,
            s.seller_state,
            sz.lat AS seller_lat,
            sz.lng AS seller_lng
        FROM order_items oi
        LEFT JOIN products p ON oi.product_id = p.product_id
        LEFT JOIN category_translation ct ON p.product_category_name = ct.product_category_name
        LEFT JOIN sellers s ON oi.seller_id = s.seller_id
        LEFT JOIN zip_geolocation sz ON s.seller_zip_code_prefix = sz.zip_code_prefix
    ),
    payment_agg AS (
        SELECT
            order_id,
            SUM(payment_value) AS payment_value,
            MAX(payment_installments) AS max_installments,
            COUNT(*) AS payment_count,
            MAX(CASE WHEN payment_sequential = 1 THEN payment_type END) AS primary_payment_type
        FROM order_payments
        GROUP BY order_id
    )
    SELECT
        o.order_id,
        o.order_purchase_timestamp,
        o.order_estimated_delivery_date,
        o.order_delivered_customer_date,
        c.customer_state,
        cz.lat AS customer_lat,
        cz.lng AS customer_lng,
        ie.order_item_id,
        ie.product_id,
        ie.seller_id,
        ie.price,
        ie.freight_value,
        ie.category_en,
        ie.product_weight_g,
        ie.product_length_cm,
        ie.product_height_cm,
        ie.product_width_cm,
        ie.product_photos_qty,
        ie.seller_state,
        ie.seller_lat,
        ie.seller_lng,
        pa.payment_value,
        pa.max_installments,
        pa.payment_count,
        pa.primary_payment_type
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    LEFT JOIN zip_geolocation cz ON c.customer_zip_code_prefix = cz.zip_code_prefix
    JOIN item_enriched ie ON o.order_id = ie.order_id
    LEFT JOIN payment_agg pa ON o.order_id = pa.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
      AND o.order_purchase_timestamp IS NOT NULL
    """

    with sqlite3.connect(db_path) as conn:
        raw = pd.read_sql_query(query, conn)

    raw["volume_cm3"] = (
        raw["product_length_cm"].fillna(0)
        * raw["product_height_cm"].fillna(0)
        * raw["product_width_cm"].fillna(0)
    )
    raw["item_distance_km"] = haversine_km_vectorized(
        raw["seller_lat"].to_numpy(dtype=float),
        raw["seller_lng"].to_numpy(dtype=float),
        raw["customer_lat"].to_numpy(dtype=float),
        raw["customer_lng"].to_numpy(dtype=float),
    )

    # Sort so the highest-priced item comes first for primary category / seller selection
    raw = raw.sort_values(["order_id", "price", "order_item_id"], ascending=[True, False, True])

    grouped = raw.groupby("order_id", sort=False).agg(
        order_purchase_timestamp=("order_purchase_timestamp", "first"),
        order_estimated_delivery_date=("order_estimated_delivery_date", "first"),
        order_delivered_customer_date=("order_delivered_customer_date", "first"),
        customer_state=("customer_state", "first"),
        customer_lat=("customer_lat", "first"),
        customer_lng=("customer_lng", "first"),
        item_count=("order_item_id", "count"),
        unique_product_count=("product_id", "nunique"),
        unique_seller_count=("seller_id", "nunique"),
        total_price=("price", "sum"),
        total_freight=("freight_value", "sum"),
        total_weight_g=("product_weight_g", "sum"),
        max_weight_g=("product_weight_g", "max"),
        total_volume_cm3=("volume_cm3", "sum"),
        avg_photos_qty=("product_photos_qty", "mean"),
        primary_category=("category_en", "first"),
        primary_seller_id=("seller_id", "first"),
        primary_seller_state=("seller_state", "first"),
        haversine_distance_km=("item_distance_km", "max"),
        payment_value=("payment_value", "first"),
        max_installments=("max_installments", "first"),
        payment_count=("payment_count", "first"),
        primary_payment_type=("primary_payment_type", "first"),
    ).reset_index()

    purchase_dt = pd.to_datetime(grouped["order_purchase_timestamp"])
    estimated_dt = pd.to_datetime(grouped["order_estimated_delivery_date"])
    delivered_dt = pd.to_datetime(grouped["order_delivered_customer_date"])

    grouped["is_late"] = (delivered_dt > estimated_dt).astype(int)
    grouped["estimated_lead_days"] = (estimated_dt - purchase_dt).dt.total_seconds() / 86400.0
    grouped["purchase_hour"] = purchase_dt.dt.hour
    grouped["purchase_dayofweek"] = purchase_dt.dt.dayofweek
    grouped["purchase_month"] = purchase_dt.dt.month
    grouped["is_weekend"] = (purchase_dt.dt.dayofweek >= 5).astype(int)
    grouped["freight_ratio"] = grouped["total_freight"] / (grouped["total_price"] + 1e-6)
    grouped["same_state"] = (
        grouped["customer_state"] == grouped["primary_seller_state"]
    ).astype(int)
    grouped["primary_payment_type"] = grouped["primary_payment_type"].fillna("unknown")

    grouped["purchase_dt"] = purchase_dt
    return grouped.sort_values("purchase_dt").reset_index(drop=True)


def chronological_train_test_split(
    df: pd.DataFrame, split_date: str
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split order-level dataset chronologically by order_purchase_timestamp."""
    cutoff = pd.Timestamp(split_date)
    train_df = df[df["purchase_dt"] < cutoff].copy().reset_index(drop=True)
    test_df = df[df["purchase_dt"] >= cutoff].copy().reset_index(drop=True)
    if train_df.empty or test_df.empty:
        raise ValueError(
            f"Split date {split_date} produced empty split: "
            f"train={len(train_df)}, test={len(test_df)}"
        )
    return train_df, test_df
