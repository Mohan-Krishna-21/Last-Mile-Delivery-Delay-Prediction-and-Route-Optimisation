"""Train and evaluate order-time late-delivery classifiers with chronological splitting."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, TargetEncoder

from src.config import ARTIFACTS_DIR, DB_PATH, FIGURES_DIR, RANDOM_SEED, SPLIT_DATE
from src.features import (
    ALL_FEATURE_COLUMNS,
    HIGH_CARD_CAT_FEATURES,
    LOW_CARD_CAT_FEATURES,
    NUMERIC_FEATURES,
    build_order_level_dataset,
    chronological_train_test_split,
)
from src.utils import set_global_seed


def build_preprocessor() -> ColumnTransformer:
    """Create preprocessing transformer for numeric, low-card, and high-card order-time features."""
    num_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    low_cat_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown")),
            ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    high_cat_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="unknown")),
            (
                "target_enc",
                TargetEncoder(
                    cv=5,
                    smooth="auto",
                    target_type="binary",
                    random_state=RANDOM_SEED,
                ),
            ),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, NUMERIC_FEATURES),
            ("low_cat", low_cat_pipe, LOW_CARD_CAT_FEATURES),
            ("high_cat", high_cat_pipe, HIGH_CARD_CAT_FEATURES),
        ],
        remainder="drop",
    )


def find_best_f1_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Pick the probability threshold that maximizes F1 on a validation slice."""
    precisions, recalls, thresholds = precision_recall_curve(y_true, y_prob)
    if len(thresholds) == 0:
        return 0.5
    f1_scores = (2 * precisions[:-1] * recalls[:-1]) / np.maximum(
        precisions[:-1] + recalls[:-1], 1e-12
    )
    best_idx = int(np.argmax(f1_scores))
    return float(thresholds[best_idx])


def compute_metrics(
    y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5
) -> Dict[str, Any]:
    """Compute minority-class classification metrics (Precision, Recall, F1, PR-AUC)."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    return {
        "threshold": round(float(threshold), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "confusion_matrix": cm.tolist(),
        "predicted_late_count": int(y_pred.sum()),
    }


def train_and_evaluate(
    db_path: Path = DB_PATH, split_date: str = SPLIT_DATE
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Train Naive Baseline, Logistic Regression, and Gradient Boosting on chronological splits."""
    set_global_seed(RANDOM_SEED)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    df = build_order_level_dataset(db_path)
    train_df, test_df = chronological_train_test_split(df, split_date)

    X_train_full = train_df[ALL_FEATURE_COLUMNS]
    y_train_full = train_df["is_late"].to_numpy()
    X_test = test_df[ALL_FEATURE_COLUMNS]
    y_test = test_df["is_late"].to_numpy()

    # Chronological validation slice (last 15% of training orders) used only to tune threshold
    val_start = int(len(train_df) * 0.85)
    X_tr, y_tr = X_train_full.iloc[:val_start], y_train_full[:val_start]
    X_val, y_val = X_train_full.iloc[val_start:], y_train_full[val_start:]

    models = {
        "Naive Baseline (Majority Class)": DummyClassifier(strategy="most_frequent"),
        "Naive Baseline (Stratified)": DummyClassifier(
            strategy="stratified", random_state=RANDOM_SEED
        ),
        "Logistic Regression": Pipeline(
            steps=[
                ("prep", build_preprocessor()),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        C=1.0,
                        class_weight="balanced",
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "Gradient Boosting (HistGB)": Pipeline(
            steps=[
                ("prep", build_preprocessor()),
                (
                    "clf",
                    HistGradientBoostingClassifier(
                        max_iter=300,
                        learning_rate=0.05,
                        max_leaf_nodes=31,
                        min_samples_leaf=50,
                        l2_regularization=1.0,
                        class_weight="balanced",
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
    }

    results: Dict[str, Any] = {
        "split_date": split_date,
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "train_date_min": str(train_df["purchase_dt"].min()),
        "train_date_max": str(train_df["purchase_dt"].max()),
        "test_date_min": str(test_df["purchase_dt"].min()),
        "test_date_max": str(test_df["purchase_dt"].max()),
        "train_late_rate": round(float(y_train_full.mean()), 4),
        "test_late_rate": round(float(y_test.mean()), 4),
        "models": {},
    }

    test_probs: Dict[str, np.ndarray] = {}
    fitted_models: Dict[str, Any] = {}

    for name, model in models.items():
        if "Naive Baseline" in name:
            model.fit(X_train_full, y_train_full)
            probs = model.predict_proba(X_test)[:, 1]
            metrics_default = compute_metrics(y_test, probs, threshold=0.5)
            results["models"][name] = {
                "default_0_5": metrics_default,
                "tuned_threshold": metrics_default,
            }
        else:
            # Step 1: tune threshold on chronological validation slice of train
            model.fit(X_tr, y_tr)
            val_probs = model.predict_proba(X_val)[:, 1]
            best_thr = find_best_f1_threshold(y_val, val_probs)

            # Step 2: refit on full training window before evaluating on held-out test window
            model.fit(X_train_full, y_train_full)
            probs = model.predict_proba(X_test)[:, 1]
            results["models"][name] = {
                "default_0_5": compute_metrics(y_test, probs, threshold=0.5),
                "tuned_threshold": compute_metrics(y_test, probs, threshold=best_thr),
            }

        test_probs[name] = probs
        fitted_models[name] = model

    # Persist the best ML model by PR-AUC
    ml_candidates = ["Logistic Regression", "Gradient Boosting (HistGB)"]
    best_name = max(
        ml_candidates, key=lambda n: results["models"][n]["default_0_5"]["pr_auc"]
    )
    results["best_model_name"] = best_name
    best_model = fitted_models[best_name]
    joblib.dump(
        {
            "model": best_model,
            "model_name": best_name,
            "feature_columns": ALL_FEATURE_COLUMNS,
            "tuned_threshold": 0.5,
            "val_tuned_threshold": results["models"][best_name]["tuned_threshold"]["threshold"],
            "train_reference": {
                "median_lead_days": float(train_df["estimated_lead_days"].median()),
                "median_distance_km": float(train_df["haversine_distance_km"].median()),
                "known_states": sorted(train_df["customer_state"].dropna().unique().tolist()),
                "known_categories": sorted(
                    train_df["primary_category"].dropna().unique().tolist()
                ),
                "known_payment_types": sorted(
                    train_df["primary_payment_type"].dropna().unique().tolist()
                ),
            },
        },
        ARTIFACTS_DIR / "delay_model.joblib",
    )

    # Save test predictions for inspection
    pred_df = pd.DataFrame(
        {
            "order_id": test_df["order_id"],
            "purchase_dt": test_df["purchase_dt"].astype(str),
            "is_late_actual": y_test,
            "prob_logreg": np.round(test_probs["Logistic Regression"], 5),
            "prob_gb": np.round(test_probs["Gradient Boosting (HistGB)"], 5),
        }
    )
    pred_df.to_csv(ARTIFACTS_DIR / "test_predictions.csv", index=False)

    # Permutation feature importance on held-out test set (capped at 10,000 rows for speed)
    sample_n = min(10000, len(X_test))
    rng = np.random.default_rng(RANDOM_SEED)
    idx = rng.choice(len(X_test), size=sample_n, replace=False)
    perm = permutation_importance(
        best_model,
        X_test.iloc[idx],
        y_test[idx],
        scoring="average_precision",
        n_repeats=5,
        random_state=RANDOM_SEED,
    )
    imp_df = pd.DataFrame(
        {
            "feature": ALL_FEATURE_COLUMNS,
            "importance_mean": perm.importances_mean,
            "importance_std": perm.importances_std,
        }
    ).sort_values("importance_mean", ascending=False)
    imp_df.to_csv(ARTIFACTS_DIR / "feature_importance.csv", index=False)

    (ARTIFACTS_DIR / "model_metrics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )

    _plot_model_figures(y_test, test_probs, results, imp_df)
    return results, fitted_models


def _plot_model_figures(
    y_test: np.ndarray,
    test_probs: Dict[str, np.ndarray],
    results: Dict[str, Any],
    imp_df: pd.DataFrame,
) -> None:
    """Save PR curve, confusion matrix comparison, and feature importance charts."""
    sns.set_theme(style="whitegrid", context="notebook")

    # 1. Precision-Recall Curves
    fig, ax = plt.subplots(figsize=(7.8, 5.5))
    prevalence = float(y_test.mean())
    ax.axhline(
        prevalence,
        linestyle="--",
        color="#7F8C8D",
        label=f"No-Skill / Prior Baseline (PR-AUC = {prevalence:.3f})",
    )
    colors = {
        "Logistic Regression": "#2980B9",
        "Gradient Boosting (HistGB)": "#C0392B",
    }
    for name in ["Logistic Regression", "Gradient Boosting (HistGB)"]:
        p, r, _ = precision_recall_curve(y_test, test_probs[name])
        ap = results["models"][name]["default_0_5"]["pr_auc"]
        ax.plot(r, p, linewidth=2.2, color=colors[name], label=f"{name} (PR-AUC = {ap:.3f})")

    ax.set_xlabel("Recall (Late Orders Caught)")
    ax.set_ylabel("Precision (True Late Among Flagged)")
    ax.set_title("Precision-Recall Curve on Chronological Test Split")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_pr_curve.png", dpi=200)
    plt.close(fig)

    # 2. Confusion Matrices (Balanced 0.50 operating threshold)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    panels = [
        ("Naive Majority", results["models"]["Naive Baseline (Majority Class)"]["default_0_5"]),
        ("Logistic Regression\n(thr=0.50, balanced)", results["models"]["Logistic Regression"]["default_0_5"]),
        ("Gradient Boosting\n(thr=0.50, balanced)", results["models"]["Gradient Boosting (HistGB)"]["default_0_5"]),
    ]
    for ax, (title, m) in zip(axes, panels):
        cm = np.array(m["confusion_matrix"])
        sns.heatmap(
            cm,
            annot=True,
            fmt=",d",
            cmap="Blues",
            cbar=False,
            ax=ax,
            xticklabels=["Pred On-Time", "Pred Late"],
            yticklabels=["Actual On-Time", "Actual Late"],
        )
        ax.set_title(f"{title}\nP={m['precision']:.2f}, R={m['recall']:.2f}, F1={m['f1']:.2f}")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_confusion_matrices.png", dpi=200)
    plt.close(fig)

    # 3. Top 12 Permutation Feature Importances (PR-AUC drop)
    top_imp = imp_df.head(12).sort_values("importance_mean", ascending=True)
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    ax.barh(top_imp["feature"], top_imp["importance_mean"], xerr=top_imp["importance_std"], color="#2E86AB")
    ax.set_xlabel("Mean Decrease in PR-AUC (Permutation Importance)")
    ax.set_title(f"Top Order-Time Features — {results['best_model_name']}")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "fig_feature_importance.png", dpi=200)
    plt.close(fig)


def main() -> None:
    results, _ = train_and_evaluate()
    print(
        f"Chronological split at {results['split_date']}: "
        f"train={results['train_rows']:,} (late={results['train_late_rate']:.2%}), "
        f"test={results['test_rows']:,} (late={results['test_late_rate']:.2%})"
    )
    for name, m in results["models"].items():
        d = m["default_0_5"]
        t = m["tuned_threshold"]
        print(
            f"  {name}: "
            f"[thr=0.5] P={d['precision']:.4f} R={d['recall']:.4f} F1={d['f1']:.4f} PR-AUC={d['pr_auc']:.4f} | "
            f"[tuned thr={t['threshold']}] P={t['precision']:.4f} R={t['recall']:.4f} F1={t['f1']:.4f}"
        )


if __name__ == "__main__":
    main()
