"""Generate realistic synthetic demo data across CSV files and Legacy Relational DB."""

import os
import sys
from pathlib import Path

# Add src to python path
src_dir = Path(__file__).resolve().parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

import pandas as pd
from sqlalchemy import create_engine, text
from etl.config.settings import get_settings

# Synthetic CSV Data with deliberately injected quality anomalies for validation
CSV_BATCH_1_DATA = [
    # 1. Valid Records
    {
        "sale_id": "CSV-ORD-001",
        "customer_id": "CUST-001",
        "customer_name": "John Doe",
        "customer_email": "john.doe@example.com",
        "product_id": "PROD-101",
        "product_name": "Standing Desk",
        "quantity": 1,
        "unit_price": 299.99,
        "sale_date": "2026-01-05 10:30:00",
        "payment_method": "credit_card",
    },
    {
        "sale_id": "CSV-ORD-002",
        "customer_id": "CUST-002",
        "customer_name": "Jane Smith",
        "customer_email": "jane.smith@example.com",
        "product_id": "PROD-102",
        "product_name": "Dual Monitor Arm",
        "quantity": 2,
        "unit_price": 49.50,
        "sale_date": "2026-01-06 14:15:00",
        "payment_method": "paypal",
    },
    {
        "sale_id": "CSV-ORD-003",
        "customer_id": "CUST-003",
        "customer_name": "Robert Johnson",
        "customer_email": "robert.j@example.com",
        "product_id": "PROD-103",
        "product_name": "Wireless Mechanical Numpad",
        "quantity": 1,
        "unit_price": 35.00,
        "sale_date": "2026-01-07 09:00:00",
        "payment_method": "debit_card",
    },
    # 2. Duplicate Record (same sale_id / source_record_id as CSV-ORD-001)
    {
        "sale_id": "CSV-ORD-001",
        "customer_id": "CUST-001",
        "customer_name": "John Doe",
        "customer_email": "john.doe@example.com",
        "product_id": "PROD-101",
        "product_name": "Standing Desk",
        "quantity": 1,
        "unit_price": 299.99,
        "sale_date": "2026-01-05 10:30:00",
        "payment_method": "credit_card",
    },
    # 3. Missing Value (missing customer_id)
    {
        "sale_id": "CSV-ORD-004",
        "customer_id": "",
        "customer_name": "Anonymous Buyer",
        "customer_email": "anon@example.com",
        "product_id": "PROD-104",
        "product_name": "LED Desk Lamp",
        "quantity": 1,
        "unit_price": 24.99,
        "sale_date": "2026-01-08 11:20:00",
        "payment_method": "credit_card",
    },
    # 4. Invalid Numeric Value (negative quantity)
    {
        "sale_id": "CSV-ORD-005",
        "customer_id": "CUST-004",
        "customer_name": "Emily Davis",
        "customer_email": "emily.d@example.com",
        "product_id": "PROD-105",
        "product_name": "Webcam Cover",
        "quantity": -5,
        "unit_price": 9.99,
        "sale_date": "2026-01-09 16:45:00",
        "payment_method": "apple_pay",
    },
    # 5. Invalid Date (Far in future year 2099)
    {
        "sale_id": "CSV-ORD-006",
        "customer_id": "CUST-005",
        "customer_name": "Michael Brown",
        "customer_email": "michael.b@example.com",
        "product_id": "PROD-106",
        "product_name": "USB Hub",
        "quantity": 2,
        "unit_price": 19.99,
        "sale_date": "2099-12-31 23:59:59",
        "payment_method": "credit_card",
    },
    # 6. Business-Rule Violation (invalid payment method)
    {
        "sale_id": "CSV-ORD-007",
        "customer_id": "CUST-006",
        "customer_name": "Sarah Wilson",
        "customer_email": "sarah.w@example.com",
        "product_id": "PROD-107",
        "product_name": "Cable Management Clips",
        "quantity": 4,
        "unit_price": 5.00,
        "sale_date": "2026-01-10 13:10:00",
        "payment_method": "GOLD_BARTER",
    },
]

CSV_BATCH_2_DATA = [
    {
        "sale_id": "CSV-ORD-008",
        "customer_id": "CUST-007",
        "customer_name": "William Taylor",
        "customer_email": "william.t@example.com",
        "product_id": "PROD-108",
        "product_name": "Laptop Stand",
        "quantity": 1,
        "unit_price": 45.00,
        "sale_date": "2026-01-11 10:00:00",
        "payment_method": "bank_transfer",
    },
    {
        "sale_id": "CSV-ORD-009",
        "customer_id": "CUST-008",
        "customer_name": "Olivia Martinez",
        "customer_email": "olivia.m@example.com",
        "product_id": "PROD-109",
        "product_name": "Desk Mat XXL",
        "quantity": 1,
        "unit_price": 28.00,
        "sale_date": "2026-01-12 12:30:00",
        "payment_method": "credit_card",
    },
]


def seed_csv_files(target_dir: str | Path = "./data/raw") -> None:
    """Generate synthetic CSV files with realistic variations."""
    dir_path = Path(target_dir)
    dir_path.mkdir(parents=True, exist_ok=True)

    df1 = pd.DataFrame(CSV_BATCH_1_DATA)
    file1 = dir_path / "sales_batch_1.csv"
    df1.to_csv(file1, index=False, encoding="utf-8")
    print(f"Generated synthetic CSV: {file1} ({len(df1)} rows)")

    df2 = pd.DataFrame(CSV_BATCH_2_DATA)
    file2 = dir_path / "sales_batch_2.csv"
    df2.to_csv(file2, index=False, encoding="utf-8")
    print(f"Generated synthetic CSV: {file2} ({len(df2)} rows)")


def seed_legacy_database(db_url: str | None = None) -> None:
    """Initialize schema and seed synthetic data in Source C Legacy Database."""
    settings = get_settings()
    url = db_url or settings.SOURCE_DB_URL
    print(f"Seeding legacy relational database at {url}...")

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS legacy_customers (
                id VARCHAR(50) PRIMARY KEY,
                full_name VARCHAR(150),
                contact_email VARCHAR(150),
                registration_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS legacy_orders (
                order_id VARCHAR(50) PRIMARY KEY,
                customer_id VARCHAR(50),
                sku_code VARCHAR(50),
                item_title VARCHAR(150),
                order_qty INTEGER,
                price_each NUMERIC(10,2),
                ordered_at TIMESTAMP WITH TIME ZONE,
                payment_type VARCHAR(50),
                last_modified_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            )
        """))

        # Seed Customers
        conn.execute(text("""
            INSERT INTO legacy_customers (id, full_name, contact_email, registration_date) VALUES
            ('CUST-LEG-001', 'Alice Walker', 'alice.walker@example.com', '2025-01-10 09:00:00+00'),
            ('CUST-LEG-002', 'Brian O''Connor', 'brian.oc@example.com', '2025-01-12 11:30:00+00'),
            ('CUST-LEG-003', 'Chloe Bennett', 'chloe.b@example.com', '2025-01-15 14:20:00+00'),
            ('CUST-LEG-004', 'David Kim', 'david.kim@example.com', '2025-02-01 08:45:00+00')
            ON CONFLICT (id) DO NOTHING
        """))

        # Seed Orders (including valid and quality failure test rows)
        conn.execute(text("""
            INSERT INTO legacy_orders (order_id, customer_id, sku_code, item_title, order_qty, price_each, ordered_at, payment_type, last_modified_at) VALUES
            ('LEG-ORD-101', 'CUST-LEG-001', 'PROD-SKU-10', 'Ergonomic Office Chair', 2, 149.99, '2026-01-10 10:15:00+00', 'CREDIT_CARD', '2026-01-10 10:15:00+00'),
            ('LEG-ORD-102', 'CUST-LEG-002', 'PROD-SKU-20', '4K Ultra HD Monitor', 1, 329.50, '2026-01-11 12:30:00+00', 'DEBIT_CARD', '2026-01-11 12:30:00+00'),
            ('LEG-ORD-103', 'CUST-LEG-003', 'PROD-SKU-30', 'Mechanical Keyboard', 3, 89.00, '2026-01-12 15:45:00+00', 'PAYPAL', '2026-01-12 15:45:00+00'),
            ('LEG-ORD-104', 'CUST-LEG-004', 'PROD-SKU-40', 'Noise Canceling Headphones', 1, 199.95, '2026-01-15 09:00:00+00', 'BANK_TRANSFER', '2026-01-15 09:00:00+00'),
            ('LEG-ORD-105', 'CUST-LEG-001', 'PROD-SKU-10', 'Ergonomic Office Chair', -1, 149.99, '2026-01-16 14:00:00+00', 'CREDIT_CARD', '2026-01-16 14:00:00+00'),
            ('LEG-ORD-106', NULL, 'PROD-SKU-50', 'Wireless Mouse', 2, 29.99, '2026-01-17 16:20:00+00', 'CREDIT_CARD', '2026-01-17 16:20:00+00')
            ON CONFLICT (order_id) DO NOTHING
        """))
    print("Successfully seeded legacy relational source database.")


def seed_all() -> None:
    """Seed all synthetic test datasets."""
    seed_csv_files()
    try:
        seed_legacy_database()
    except Exception as exc:
        print(f"Warning: Could not connect to PostgreSQL to seed legacy DB: {exc}")


if __name__ == "__main__":
    seed_all()
