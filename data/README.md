# Olist Brazilian E-Commerce Dataset

This project uses the **Olist Brazilian E-Commerce Public Dataset** from Kaggle. Raw CSV files are **not** committed to Git (`.gitignore` excludes `data/raw/` and `data/*.db`).

## Download Instructions

### Option A: Manual Download (Recommended)
1. Visit the Kaggle dataset page: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. Sign in to Kaggle and click **Download** (`archive.zip`).
3. Extract all CSV files into `data/raw/` so the folder contains:
   - `olist_customers_dataset.csv`
   - `olist_geolocation_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_order_payments_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_orders_dataset.csv`
   - `olist_products_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `product_category_name_translation.csv`

### Option B: Kaggle CLI
Ensure your Kaggle API token (`~/.kaggle/kaggle.json`) is configured locally (never commit credentials to this repository), then run:
```bash
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
```
