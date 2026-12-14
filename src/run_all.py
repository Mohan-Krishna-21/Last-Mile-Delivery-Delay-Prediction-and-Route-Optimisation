"""End-to-end pipeline entrypoint: SQLite ingestion, SQL analysis, ML training, and CVRP routing."""

from src.data_pipeline import main as run_data_pipeline
from src.route_optimizer import main as run_route_optimization
from src.train_delay_model import main as run_delay_training


def main() -> None:
    print("=== Step 1: Data Ingestion & SQL Analysis ===")
    run_data_pipeline()
    print("\n=== Step 2: Order-Time Delay Prediction ===")
    run_delay_training()
    print("\n=== Step 3: OR-Tools CVRP Route Optimisation ===")
    run_route_optimization()
    print("\nPipeline complete. Artifacts and figures saved.")


if __name__ == "__main__":
    main()
