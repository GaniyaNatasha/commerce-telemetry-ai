from pathlib import Path
from backend.app.sentiment import train_and_evaluate_models

CSV_PATH = Path("data/raw/olist/olist_order_reviews_dataset.csv")


def main() -> None:
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Dataset not found at {CSV_PATH}")

    metrics = train_and_evaluate_models(CSV_PATH)
    print(f"Total rows in CSV : {metrics['total_rows_in_csv']}")
    print(f"Rows with text    : {metrics['rows_with_text']}")
    print(f"Train / Test split: {metrics['train_samples']} / {metrics['test_samples']}")
    print("\n--- Sentiment (negative / neutral / positive) ---")
    print(f"Macro F1   : {metrics['sentiment_macro_f1']}")
    print(f"Weighted F1: {metrics['sentiment_weighted_f1']}")
    print(metrics["sentiment_report"])

    print("--- Star Rating (1-5) ---")
    print(f"Macro F1   : {metrics['rating_macro_f1']}")
    print(f"Weighted F1: {metrics['rating_weighted_f1']}")
    print(metrics["rating_report"])
    print(f"Saved artifacts to: {metrics['artifacts_dir']}")


if __name__ == "__main__":
    main()