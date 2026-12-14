# Last-Mile Delivery Delay Prediction & Route Optimisation

An end-to-end data analytics, order-time delay prediction, and capacitated vehicle routing project built on the **Olist Brazilian E-Commerce Public Dataset**.

## Business Problem

Last-mile delivery delays hurt customer retention and brand ratings on e-commerce and quick-commerce platforms (Amazon, Flipkart, Swiggy). Across **96,470** delivered Olist orders, **7,826 (8.11%)** arrived after the promised date, causing mean customer review scores to drop from **4.29** (on-time) to **1.73** (>7 days late). At the same time, inefficient multi-stop delivery sequences inflate fleet travel distance and operating costs.

This project solves both halves:
1. **SQL Operational Audit:** Loads all 9 CSVs into SQLite and quantifies late-delivery rates by state, seller, and month, plus their link to `review_score`.
2. **Order-Time Delay Risk Classification:** Uses strictly checkout-time features (zero post-order leakage) on a chronological split (`2018-05-01`) to compare Naive Baselines, Logistic Regression, and Histogram Gradient Boosting (`PR-AUC`, `Precision`, `Recall`, `F1`).
3. **City Route Optimisation:** Solves a Capacitated Vehicle Routing Problem (CVRP) on 50 sampled São Paulo orders using **Google OR-Tools** (Guided Local Search) and compares total distance against a Nearest-Neighbour baseline.
4. **Interactive Streamlit App:** Provides an order-time delay risk scorer, interactive Folium route map, and SQL/model analytics.

---

## Architecture Diagram

![System Architecture](reports/figures/fig_architecture.png)

---

## Repository Structure

```text
last-mile-delivery-delay-routing/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── README.md               # Kaggle download instructions (raw data excluded from Git)
│   └── raw/                    # Place the 9 Olist CSVs here
├── sql/
│   ├── schema.sql              # SQLite schema, indexes, and zip_geolocation table
│   └── analysis_queries.sql    # Named SQL queries for state, seller, month & reviews
├── src/
│   ├── config.py               # Paths, seed (42), split date, explicit CVRP assumptions
│   ├── utils.py                # Haversine distance & SQL loader
│   ├── data_pipeline.py        # CSV -> SQLite loader + SQL summary & EDA figures
│   ├── features.py             # Strictly order-time feature engineering
│   ├── train_delay_model.py    # Chronological training & evaluation (PR-AUC, F1)
│   ├── route_optimizer.py      # Google OR-Tools CVRP vs. Nearest-Neighbour
│   ├── generate_diagrams.py    # Architecture & methodology diagrams
│   ├── build_report.py         # Generates reports/report.docx & reports/report.pdf
│   └── run_all.py              # Single command end-to-end pipeline
├── notebooks/
│   └── 01_olist_eda.ipynb      # Clean EDA notebook
├── app/
│   └── streamlit_app.py        # Streamlit web application
├── tests/
│   └── test_pipeline.py        # Pytest suite (leakage, Haversine, CVRP, artifacts)
└── reports/
    ├── report.docx
    ├── report.pdf
    └── figures/
```

---

## Setup & Reproduction (Fresh Clone)

### 1. Download Data
Follow [data/README.md](data/README.md) to download the Olist CSVs from Kaggle and extract them into `data/raw/`.

### 2. Create Virtual Environment & Install Dependencies
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Run the Full Pipeline
```bash
python -m src.generate_diagrams
python -m src.run_all
```
This builds `data/olist.db`, executes SQL analyses, trains and evaluates all delay models, solves the São Paulo CVRP, and saves artifacts and charts under `artifacts/` and `reports/figures/`.

### 4. Run Tests
```bash
pytest -v
```

### 5. Launch the Streamlit Dashboard
```bash
streamlit run app/streamlit_app.py
```

---

## Key Results (Verified from Executed Code)

### 1. SQL Delivery Timeliness Audit (`96,470` delivered orders)
* **Overall Late-Delivery Rate:** **8.11%** (`7,826` late orders); average actual delivery `12.56` days vs. average estimated `23.74` days.
* **Worst States:** `AL` (`23.93%`), `MA` (`19.67%`), `PI` (`15.97%`), `CE` (`15.32%`), `SE` (`15.22%`).
* **Customer Rating Impact:**

| Delivery Timeliness | Orders | Mean Review Score | Low Review (≤ 2★) | High Review (≥ 4.5★) |
| :--- | ---: | ---: | ---: | ---: |
| On Time / Early | 88,163 | 4.294 | 9.19% | 62.44% |
| 1–3 Days Late | 2,636 | 3.767 | 19.08% | 43.21% |
| 4–7 Days Late | 1,773 | 2.317 | 61.25% | 18.10% |
| >7 Days Late | 3,252 | 1.729 | 78.32% | 7.47% |

### 2. Order-Time Delay Prediction (Chronological Split: `2018-05-01`)
* **Train:** `71,118` orders (`2016-09-15` to `2018-04-30`, `8.79%` late)
* **Test:** `25,352` orders (`2018-05-01` to `2018-08-29`, `6.21%` late)

| Model (`threshold = 0.50`) | Precision | Recall | F1 | PR-AUC | ROC-AUC |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Naive Baseline (Majority Class) | 0.0000 | 0.0000 | 0.0000 | 0.0621 | 0.5000 |
| Naive Baseline (Stratified) | 0.0679 | 0.0971 | 0.0800 | 0.0627 | 0.5044 |
| Logistic Regression (`balanced`) | 0.1018 | **0.7403** | 0.1789 | 0.1200 | 0.7015 |
| Gradient Boosting (`HistGB`, `balanced`) | **0.1431** | 0.3105 | **0.1959** | **0.1237** | **0.7110** |

*Note on threshold tuning:* Tuning the decision threshold on the last 15% of training orders (Feb–Mar 2018, which suffered a 21.36% late-rate spike) shifted thresholds upward (`0.7269` for HistGB) and reduced test F1 (`0.0580`), illustrating concept drift when Olist widened delivery estimates mid-2018.

### 3. São Paulo Route Optimisation (`50` orders, `5` vehicles, capacity `12`)
* **Nearest-Neighbour Baseline:** **274.26 km**
* **Google OR-Tools CVRP (GLS):** **209.07 km**
* **Distance Saved:** **65.19 km (23.77% reduction)**

---

## Visual Outputs

| Delay vs. Review Score | Precision-Recall Curve | Route Comparison |
| :---: | :---: | :---: |
| ![Review Score](reports/figures/fig_review_score_vs_delay.png) | ![PR Curve](reports/figures/fig_pr_curve.png) | ![Routes](reports/figures/fig_route_comparison.png) |

---

## Honest Limitations & Assumptions

1. **No Vehicle, Depot, or Road-Network Data:** Olist provides 5-digit ZIP centroids only—no courier fleet records, depot locations, road graphs, traffic speeds, or service time windows. All routing uses an assumed central São Paulo depot (`Praça da Sé: -23.5505, -46.6333`), assumed fleet (`5` homogeneous vehicles, capacity `12` orders each), and **straight-line Haversine distances**.
2. **Order-Time Predictability Ceiling:** Excluding post-order timestamps prevents leakage, which honestly bounds PR-AUC at `0.1237` (2× base rate) because most fulfillment failures (carrier strikes, transit bottlenecks, seller handling lag) occur *after* purchase.
3. **ZIP-Centroid Approximation:** Multiple orders sharing a 5-digit ZIP prefix map to the same median coordinate.
