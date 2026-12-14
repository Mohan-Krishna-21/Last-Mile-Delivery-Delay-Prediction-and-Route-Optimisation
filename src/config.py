"""Project-wide configuration, paths, random seeds, and explicit routing assumptions."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "olist.db"
SQL_DIR = PROJECT_ROOT / "sql"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

RANDOM_SEED = 42

# Chronological train/test split cutoff (orders strictly before -> train, on/after -> test)
# Verified against Olist delivered order timeline (Jan 2017 - Aug 2018).
SPLIT_DATE = "2018-05-01"

# Brazil geographic bounding box used to filter corrupted ZIP coordinates in Olist geolocation
BRAZIL_LAT_MIN, BRAZIL_LAT_MAX = -34.0, 6.0
BRAZIL_LNG_MIN, BRAZIL_LNG_MAX = -74.5, -34.0

# Route optimisation assumptions (clearly documented in README, app, and report)
ROUTING_CITY = "sao paulo"
ROUTING_STATE = "SP"
DEPOT_NAME = "Assumed Central Depot (Praça da Sé, São Paulo)"
DEPOT_LAT = -23.5505
DEPOT_LNG = -46.6333
# São Paulo metropolitan bounding box for clean city-level sampling
SP_LAT_MIN, SP_LAT_MAX = -23.85, -23.35
SP_LNG_MIN, SP_LNG_MAX = -46.85, -46.35
SAMPLE_ORDER_COUNT = 50
FLEET_SIZE = 5
VEHICLE_CAPACITY_ORDERS = 12
ORTOOLS_TIME_LIMIT_SEC = 10
