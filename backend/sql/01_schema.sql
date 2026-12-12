CREATE TABLE IF NOT EXISTS olist_customers (
    customer_id VARCHAR(64) PRIMARY KEY,
    customer_unique_id VARCHAR(64) NOT NULL,
    customer_zip_code_prefix VARCHAR(16),
    customer_city VARCHAR(128),
    customer_state VARCHAR(8)
);

CREATE TABLE IF NOT EXISTS olist_products (
    product_id VARCHAR(64) PRIMARY KEY,
    product_category_name VARCHAR(128),
    product_name_lenght NUMERIC,
    product_description_lenght NUMERIC,
    product_photos_qty NUMERIC,
    product_weight_g NUMERIC,
    product_length_cm NUMERIC,
    product_height_cm NUMERIC,
    product_width_cm NUMERIC
);

CREATE TABLE IF NOT EXISTS olist_orders (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) REFERENCES olist_customers(customer_id),
    order_status VARCHAR(32),
    order_purchase_timestamp TIMESTAMP,
    order_approved_at TIMESTAMP,
    order_delivered_carrier_date TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP
);

CREATE TABLE IF NOT EXISTS olist_order_items (
    order_id VARCHAR(64) REFERENCES olist_orders(order_id),
    order_item_id INTEGER NOT NULL,
    product_id VARCHAR(64) REFERENCES olist_products(product_id),
    seller_id VARCHAR(64),
    shipping_limit_date TIMESTAMP,
    price NUMERIC(12, 2),
    freight_value NUMERIC(12, 2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS olist_order_payments (
    order_id VARCHAR(64) REFERENCES olist_orders(order_id),
    payment_sequential INTEGER NOT NULL,
    payment_type VARCHAR(32),
    payment_installments INTEGER,
    payment_value NUMERIC(12, 2),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS olist_order_reviews (
    review_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) REFERENCES olist_orders(order_id),
    review_score INTEGER,
    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    PRIMARY KEY (review_id, order_id)
);

CREATE TABLE IF NOT EXISTS system_telemetry (
    id SERIAL PRIMARY KEY,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    service_name VARCHAR(64) NOT NULL,
    cpu_percent NUMERIC(5, 2),
    memory_percent NUMERIC(5, 2),
    latency_ms NUMERIC(10, 2),
    error_rate NUMERIC(6, 4)
);

CREATE INDEX IF NOT EXISTS idx_orders_purchase_ts ON olist_orders(order_purchase_timestamp);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON olist_order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_telemetry_service_ts ON system_telemetry(service_name, recorded_at);