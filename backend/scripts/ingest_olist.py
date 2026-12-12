import os
from pathlib import Path
import pandas as pd
import psycopg
from dotenv import load_dotenv


def get_db_url() -> str:
    load_dotenv(dotenv_path=".env")
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        raise RuntimeError("DATABASE_URL is missing in .env")
    return raw_url.replace("postgresql+psycopg://", "postgresql://", 1)


def clean_records(df: pd.DataFrame) -> list[tuple]:
    df_clean = df.where(pd.notna(df), None)
    return [tuple(row) for row in df_clean.itertuples(index=False, name=None)]


def ingest_table(
    conn: psycopg.Connection,
    csv_path: Path,
    sql: str,
    columns: list[str],
    chunksize: int = 5000,
) -> int:
    if not csv_path.exists():
        print(f"[SKIP] Missing CSV: {csv_path}")
        return 0

    total_rows_read = 0
    for chunk in pd.read_csv(csv_path, chunksize=chunksize, low_memory=False):
        missing = [c for c in columns if c not in chunk.columns]
        if missing:
            raise ValueError(f"{csv_path.name} missing columns: {missing}")

        subset = chunk[columns]
        rows = clean_records(subset)
        with conn.cursor() as cur:
            cur.executemany(sql, rows)
        total_rows_read += len(rows)

    conn.commit()
    print(f"[OK] Processed {total_rows_read} rows from {csv_path.name}")
    return total_rows_read


def seed_telemetry_if_empty(conn: psycopg.Connection) -> None:
    count = conn.execute("SELECT COUNT(*) FROM system_telemetry").fetchone()[0]
    if count > 0:
        print(f"[SKIP] system_telemetry already has {count} rows")
        return

    sample_rows = [
        ("api-gateway", 42.5, 61.2, 118.4, 0.002),
        ("order-service", 58.1, 68.7, 195.0, 0.008),
        ("ml-scoring", 74.3, 79.0, 310.6, 0.015),
    ]
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO system_telemetry
                (service_name, cpu_percent, memory_percent, latency_ms, error_rate)
            VALUES (%s, %s, %s, %s, %s)
            """,
            sample_rows,
        )
    conn.commit()
    print(f"[OK] Seeded {len(sample_rows)} baseline rows into system_telemetry")


def main() -> None:
    data_dir = Path("data/raw/olist")
    db_url = get_db_url()

    with psycopg.connect(db_url) as conn:
        ingest_table(
            conn,
            data_dir / "olist_customers_dataset.csv",
            """
            INSERT INTO olist_customers
                (customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (customer_id) DO NOTHING
            """,
            [
                "customer_id",
                "customer_unique_id",
                "customer_zip_code_prefix",
                "customer_city",
                "customer_state",
            ],
        )

        ingest_table(
            conn,
            data_dir / "olist_products_dataset.csv",
            """
            INSERT INTO olist_products
                (product_id, product_category_name, product_name_lenght,
                 product_description_lenght, product_photos_qty, product_weight_g,
                 product_length_cm, product_height_cm, product_width_cm)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (product_id) DO NOTHING
            """,
            [
                "product_id",
                "product_category_name",
                "product_name_lenght",
                "product_description_lenght",
                "product_photos_qty",
                "product_weight_g",
                "product_length_cm",
                "product_height_cm",
                "product_width_cm",
            ],
        )

        ingest_table(
            conn,
            data_dir / "olist_orders_dataset.csv",
            """
            INSERT INTO olist_orders
                (order_id, customer_id, order_status, order_purchase_timestamp,
                 order_approved_at, order_delivered_carrier_date,
                 order_delivered_customer_date, order_estimated_delivery_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id) DO NOTHING
            """,
            [
                "order_id",
                "customer_id",
                "order_status",
                "order_purchase_timestamp",
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
            ],
        )

        ingest_table(
            conn,
            data_dir / "olist_order_items_dataset.csv",
            """
            INSERT INTO olist_order_items
                (order_id, order_item_id, product_id, seller_id,
                 shipping_limit_date, price, freight_value)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (order_id, order_item_id) DO NOTHING
            """,
            [
                "order_id",
                "order_item_id",
                "product_id",
                "seller_id",
                "shipping_limit_date",
                "price",
                "freight_value",
            ],
        )

        ingest_table(
            conn,
            data_dir / "olist_order_payments_dataset.csv",
            """
            INSERT INTO olist_order_payments
                (order_id, payment_sequential, payment_type,
                 payment_installments, payment_value)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (order_id, payment_sequential) DO NOTHING
            """,
            [
                "order_id",
                "payment_sequential",
                "payment_type",
                "payment_installments",
                "payment_value",
            ],
        )

        ingest_table(
            conn,
            data_dir / "olist_order_reviews_dataset.csv",
            """
            INSERT INTO olist_order_reviews
                (review_id, order_id, review_score, review_comment_title,
                 review_comment_message, review_creation_date, review_answer_timestamp)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (review_id, order_id) DO NOTHING
            """,
            [
                "review_id",
                "order_id",
                "review_score",
                "review_comment_title",
                "review_comment_message",
                "review_creation_date",
                "review_answer_timestamp",
            ],
        )

        seed_telemetry_if_empty(conn)


if __name__ == "__main__":
    main()