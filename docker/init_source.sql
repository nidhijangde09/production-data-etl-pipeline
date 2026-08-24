-- Legacy Relational Database Source Schema & Seed
CREATE TABLE IF NOT EXISTS legacy_customers (
    id VARCHAR(50) PRIMARY KEY,
    full_name VARCHAR(150),
    contact_email VARCHAR(150),
    registration_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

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
);

-- Seed initial legacy data
INSERT INTO legacy_customers (id, full_name, contact_email, registration_date) VALUES
('CUST-LEG-001', 'Alice Walker', 'alice.walker@example.com', '2025-01-10 09:00:00Z'),
('CUST-LEG-002', 'Brian O''Connor', 'brian.oc@example.com', '2025-01-12 11:30:00Z'),
('CUST-LEG-003', 'Chloe Bennett', 'chloe.b@example.com', '2025-01-15 14:20:00Z'),
('CUST-LEG-004', 'David Kim', 'david.kim@example.com', '2025-02-01 08:45:00Z')
ON CONFLICT (id) DO NOTHING;

INSERT INTO legacy_orders (order_id, customer_id, sku_code, item_title, order_qty, price_each, ordered_at, payment_type, last_modified_at) VALUES
('LEG-ORD-101', 'CUST-LEG-001', 'PROD-SKU-10', 'Ergonomic Office Chair', 2, 149.99, '2026-01-10 10:15:00Z', 'CREDIT_CARD', '2026-01-10 10:15:00Z'),
('LEG-ORD-102', 'CUST-LEG-002', 'PROD-SKU-20', '4K Ultra HD Monitor', 1, 329.50, '2026-01-11 12:30:00Z', 'DEBIT_CARD', '2026-01-11 12:30:00Z'),
('LEG-ORD-103', 'CUST-LEG-003', 'PROD-SKU-30', 'Mechanical Keyboard', 3, 89.00, '2026-01-12 15:45:00Z', 'PAYPAL', '2026-01-12 15:45:00Z'),
('LEG-ORD-104', 'CUST-LEG-004', 'PROD-SKU-40', 'Noise Canceling Headphones', 1, 199.95, '2026-01-15 09:00:00Z', 'BANK_TRANSFER', '2026-01-15 09:00:00Z'),
-- Dirty/Edge records in legacy DB for testing DQ checks
('LEG-ORD-105', 'CUST-LEG-001', 'PROD-SKU-10', 'Ergonomic Office Chair', -1, 149.99, '2026-01-16 14:00:00Z', 'CREDIT_CARD', '2026-01-16 14:00:00Z'), -- Invalid quantity (-1)
('LEG-ORD-106', NULL, 'PROD-SKU-50', 'Wireless Mouse', 2, 29.99, '2026-01-17 16:20:00Z', 'CREDIT_CARD', '2026-01-17 16:20:00Z') -- Missing customer_id
ON CONFLICT (order_id) DO NOTHING;
