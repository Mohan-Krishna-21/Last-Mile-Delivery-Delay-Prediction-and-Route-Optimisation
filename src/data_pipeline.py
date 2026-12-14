"""Load Olist CSVs into SQLite and execute analytical SQL queries + EDA plots."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.config import (
    ARTIFACTS_DIR,
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LNG_MAX,
    BRAZIL_LNG_MIN,
    DB_PATH,
    FIGURES_DIR,
    RAW_DATA_DIR,
    SQL_DIR,
)
from src.utils import load_named_queries

CSV_TABLE_MAP = {
    "olist_customers_dataset.csv": "customers",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "category_translation",
    "olist_products_dataset.csv": "products",
    "olist_orders_dataset.csv": "orders",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_geolocation_dataset.csv": "geolocation",
}


def verify_raw_files(raw_dir: Path = RAW_DATA_DIR) -> None:
    """Verify all expected Olist CSV files exist in data/raw/."""
    missing = [fname for fname in CSV_TABLE_MAP if not (raw_dir / fname).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing Olist CSV files in {raw_dir}: {missing}. "
            "See data/README.md for download instructions."
        )


def build_sqlite_db(raw_dir: Path = RAW_DATA_DIR, db_path: Path = DB_PATH) -> Dict[str, int]:
    """Create SQLite database from Olist CSVs and build deduplicated zip_geolocation lookup."""
    verify_raw_files(raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    row_counts: Dict[str, int] = {}

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)

        for csv_name, table_name in CSV_TABLE_MAP.items():
            encoding = "utf-8-sig" if csv_name == "product_category_name_translation.csv" else "utf-8"
            df = pd.read_csv(raw_dir / csv_name, encoding=encoding)
            # Clean column names in case of BOM remnants
            df.columns = [c.lstrip("\ufeff").strip() for c in df.columns]
            if table_name == "geolocation":
                geo_valid = df[
                    df["geolocation_lat"].between(BRAZIL_LAT_MIN, BRAZIL_LAT_MAX)
                    & df["geolocation_lng"].between(BRAZIL_LNG_MIN, BRAZIL_LNG_MAX)
                ].copy()
                zip_lookup = (
                    geo_valid.groupby("geolocation_zip_code_prefix", as_index=False)
                    .agg(
                        lat=("geolocation_lat", "median"),
                        lng=("geolocation_lng", "median"),
                        city=("geolocation_city", "first"),
                        state=("geolocation_state", "first"),
                    )
                    .rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"})
                )
                zip_lookup.to_sql("zip_geolocation", conn, if_exists="append", index=False)
                row_counts["zip_geolocation"] = len(zip_lookup)

            df.to_sql(table_name, conn, if_exists="append", index=False)
            row_counts[table_name] = len(df)

        conn.commit()
    return row_counts


def run_sql_analyses(db_path: Path = DB_PATH) -> Dict[str, pd.DataFrame]:
    """Execute named SQL analysis queries, persist CSV/JSON summaries, and generate EDA figures."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    queries = load_named_queries(SQL_DIR / "analysis_queries.sql")
    results: Dict[str, pd.DataFrame] = {}

    with sqlite3.connect(db_path) as conn:
        for name, sql in queries.items():
            df = pd.read_sql_query(sql, conn)
            results[name] = df
            df.to_csv(ARTIFACTS_DIR / f"sql_{name}.csv", index=False)

    summary_payload = {
        "overall_summary": results["overall_summary"].to_dict(orient="records")[0],
        "top_5_late_states": results["late_rate_by_state"].head(5).to_dict(orient="records"),
        "bottom_5_late_states": results["late_rate_by_state"].tail(5).to_dict(orient="records"),
        "top_5_late_sellers_min30": results["late_rate_by_seller"].head(5).to_dict(orient="records"),
        "seller_count_min30": int(len(results["late_rate_by_seller"])),
        "review_score_vs_delay": results["review_score_vs_delay"].to_dict(orient="records"),
        "months_analyzed": int(len(results["late_rate_by_month"])),
    }
    (ARTIFACTS_DIR / "sql_metrics.json").write_text(
        json.dumps(summary_payload, indent=2), encoding="utf-8"
    )

    _plot_sql_figures(results)
    return results


def _plot_sql_figures(results: Dict[str, pd.DataFrame]) -> None:
    """Create clear EDA charts from SQL query outputs."""
    sns.set_theme(style="whitegrid", context="notebook")

    # 1. Late-delivery rate by state
    state_df = results["late_rate_by_state"].sort_values("late_rate_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 6))
    bars = ax.barh(state_df["state"], state_df["late_rate_pct"], color="#2B5B84")
    ax.set_xlabel("Late Delivery Rate (%)")
    ax.set_ylabel("Customer State")
    ax.set_title("Late Delivery Rate by Brazilian State (Olist Delivered Orders)")
    for bar, (_, row) in zip(bars, state_df.iterrows()):
        ax.text(
            bar.get_width() + 0.3,
            bar.get_y() + bar.get_height() / 2,
            f"{row['late_rate_pct']:.1f}% (n={int(row['total_orders']):,})",
            va="center",
            fontsize=8,
        )
    ax.set_xlim(0, state_df["late_rate_pct"].max() * 1.28)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_late_rate_by_state.png", dpi=200)
    plt.close(fig)

    # 2. Late-delivery rate by purchase month
    month_df = results["late_rate_by_month"].copy()
    fig, ax1 = plt.subplots(figsize=(10, 4.8))
    ax2 = ax1.twinx()
    ax2.bar(
        month_df["purchase_month"],
        month_df["total_orders"],
        color="#D0DCE8",
        alpha=0.75,
        label="Order Volume",
    )
    ax1.plot(
        month_df["purchase_month"],
        month_df["late_rate_pct"],
        color="#C0392B",
        marker="o",
        linewidth=2.2,
        label="Late Rate (%)",
    )
    ax1.set_zorder(ax2.get_zorder() + 1)
    ax1.patch.set_visible(False)
    ax1.set_xlabel("Purchase Month")
    ax1.set_ylabel("Late Delivery Rate (%)", color="#C0392B")
    ax2.set_ylabel("Delivered Order Count", color="#4A6B82")
    ax1.set_title("Monthly Order Volume vs. Late Delivery Rate")
    ax1.tick_params(axis="x", rotation=45)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_late_rate_by_month.png", dpi=200)
    plt.close(fig)

    # 3. Review score vs. delivery delay bucket
    rev_df = results["review_score_vs_delay"].copy()
    order_map = {"On Time / Early": 0, "1-3 Days Late": 1, "4-7 Days Late": 2, ">7 Days Late": 3}
    rev_df["sort_key"] = rev_df["delay_bucket"].map(order_map)
    rev_df = rev_df.sort_values("sort_key")

    fig, ax = plt.subplots(figsize=(8, 4.8))
    palette = ["#2E86AB", "#F39C12", "#E67E22", "#C0392B"]
    bars = ax.bar(rev_df["delay_bucket"], rev_df["mean_review_score"], color=palette)
    ax.set_ylim(0, 5.2)
    ax.set_xlabel("Delivery Timeliness")
    ax.set_ylabel("Mean Customer Review Score (1–5)")
    ax.set_title("Impact of Delivery Delay on Customer Review Score")
    for bar, (_, row) in zip(bars, rev_df.iterrows()):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.1,
            f"{row['mean_review_score']:.2f}\n(n={int(row['order_count']):,})",
            ha="center",
            va="bottom",
            fontsize=9,
        )
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_review_score_vs_delay.png", dpi=200)
    plt.close(fig)


def main() -> None:
    print("Building SQLite database from raw Olist CSVs...")
    counts = build_sqlite_db()
    for tbl, cnt in counts.items():
        print(f"  Loaded {tbl}: {cnt:,} rows")

    print("Running analytical SQL queries and generating EDA figures...")
    results = run_sql_analyses()
    overall = results["overall_summary"].iloc[0]
    print(
        f"Overall delivered orders: {int(overall['total_delivered_orders']):,}, "
        f"Late orders: {int(overall['late_orders']):,} ({overall['late_rate_pct']:.2f}%)"
    )


if __name__ == "__main__":
    main()
