"""Deterministic mock REST API server for testing Source B REST API ingestion."""

import argparse
import json
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from typing import Any, Dict, List

# Synthetic CRM Sales Dataset
SYNTHETIC_API_DATA: List[Dict[str, Any]] = [
    {
        "transaction_id": "API-TXN-201",
        "crm_cust_id": "CUST-API-001",
        "full_name": "Eleanor Vance",
        "email": "eleanor.v@example.com",
        "sku": "PROD-SKU-10",
        "item_name": "Ergonomic Office Chair",
        "qty": 1,
        "unit_cost": 149.99,
        "transaction_timestamp": "2026-02-01T10:00:00Z",
        "payment": "CREDIT_CARD",
        "updated_at": "2026-02-01T10:00:00Z",
    },
    {
        "transaction_id": "API-TXN-202",
        "crm_cust_id": "CUST-API-002",
        "full_name": "Franklin Wright",
        "email": "franklin.w@example.com",
        "sku": "PROD-SKU-60",
        "item_name": "Ultra-Wide Gaming Desk",
        "qty": 1,
        "unit_cost": 399.00,
        "transaction_timestamp": "2026-02-02T11:15:00Z",
        "payment": "DEBIT_CARD",
        "updated_at": "2026-02-02T11:15:00Z",
    },
    {
        "transaction_id": "API-TXN-203",
        "crm_cust_id": "CUST-API-003",
        "full_name": "Grace Hopper",
        "email": "grace.h@example.com",
        "sku": "PROD-SKU-30",
        "item_name": "Mechanical Keyboard",
        "qty": 2,
        "unit_cost": 89.00,
        "transaction_timestamp": "2026-02-03T14:30:00Z",
        "payment": "PAYPAL",
        "updated_at": "2026-02-03T14:30:00Z",
    },
    {
        "transaction_id": "API-TXN-204",
        "crm_cust_id": "CUST-API-004",
        "full_name": "Henry Ford",
        "email": "henry.f@example.com",
        "sku": "PROD-SKU-70",
        "item_name": "USB-C Dual Docking Station",
        "qty": 1,
        "unit_cost": 129.50,
        "transaction_timestamp": "2026-02-04T09:20:00Z",
        "payment": "APPLE_PAY",
        "updated_at": "2026-02-04T09:20:00Z",
    },
    # Dirty / Edge test records for quality checking
    {
        "transaction_id": "API-TXN-205",
        "crm_cust_id": "CUST-API-001",
        "full_name": "Eleanor Vance",
        "email": "eleanor.v@example.com",
        "sku": "PROD-SKU-10",
        "item_name": "Ergonomic Office Chair",
        "qty": 0,  # Invalid quantity (0)
        "unit_cost": 149.99,
        "transaction_timestamp": "2026-02-05T12:00:00Z",
        "payment": "CREDIT_CARD",
        "updated_at": "2026-02-05T12:00:00Z",
    },
    {
        "transaction_id": "API-TXN-206",
        "crm_cust_id": "CUST-API-005",
        "full_name": "Isabel Allende",
        "email": "isabel.a@example.com",
        "sku": "PROD-SKU-80",
        "item_name": "Noise Canceling Earbuds",
        "qty": 1,
        "unit_cost": 79.99,
        "transaction_timestamp": "2026-02-06T15:40:00Z",
        "payment": "CRYPTO_TOKEN",  # Disallowed payment method
        "updated_at": "2026-02-06T15:40:00Z",
    },
]


class MockApiHandler(BaseHTTPRequestHandler):
    """Handles mock API HTTP requests with pagination and query filtering."""

    def do_GET(self) -> None:
        parsed_url = urlparse(self.path)
        path = parsed_url.path.rstrip("/")
        query_params = parse_qs(parsed_url.query)

        if path in ("/api/v1/sales", "/api/v1/orders"):
            page = int(query_params.get("page", ["1"])[0])
            page_size = int(query_params.get("page_size", ["50"])[0])
            updated_since = query_params.get("updated_since", [None])[0]

            filtered = SYNTHETIC_API_DATA
            if updated_since:
                filtered = [
                    rec for rec in filtered
                    if rec.get("updated_at", "") > updated_since
                ]

            start_idx = (page - 1) * page_size
            end_idx = start_idx + page_size
            page_items = filtered[start_idx:end_idx]
            has_next = end_idx < len(filtered)

            response_body = {
                "status": "success",
                "page": page,
                "page_size": page_size,
                "total_records": len(filtered),
                "has_next": has_next,
                "data": page_items,
            }

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response_body).encode("utf-8"))

        elif path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "healthy"}).encode("utf-8"))

        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))

    def log_message(self, format: str, *args: Any) -> None:
        """Silence default HTTP server console logging."""
        pass


def run_mock_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start local mock API server."""
    server = HTTPServer((host, port), MockApiHandler)
    print(f"Mock API server listening at http://{host}:{port}/api/v1/sales")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Mock REST API Server")
    parser.add_argument("--host", default="127.0.0.1", help="Host address")
    parser.add_argument("--port", type=int, default=8000, help="Port number")
    args = parser.parse_args()
    run_mock_server(host=args.host, port=args.port)
