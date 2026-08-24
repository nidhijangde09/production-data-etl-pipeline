"""Unified sales transformer aligning CSV, REST API, and Relational DB into canonical model."""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional
import numpy as np
import pandas as pd
from etl.transformers.base import BaseTransformer
from etl.transformers.cleaner import DataCleaner
from etl.transformers.normalizer import DataNormalizer


class UnifiedSalesTransformer(BaseTransformer):
    """Normalizes heterogeneous source schemas into canonical sales/customer/product records."""

    def __init__(self):
        self.cleaner = DataCleaner()
        self.normalizer = DataNormalizer()

    def _map_columns(self, df: pd.DataFrame, source_system: str) -> pd.DataFrame:
        """Map source-specific column nomenclature to canonical names."""
        df_mapped = df.copy()

        # CSV Column standard mappings
        # (customer_id, customer_name, customer_email, product_id, product_name, quantity, unit_price, sale_date, payment_method)
        if "csv" in source_system.lower():
            if "sale_id" in df_mapped.columns and "source_record_id" not in df_mapped.columns:
                df_mapped["source_record_id"] = df_mapped["sale_id"]
            elif "source_record_id" not in df_mapped.columns and "id" in df_mapped.columns:
                df_mapped["source_record_id"] = df_mapped["id"]

        # REST API CRM mappings
        # (crm_cust_id, full_name, email, sku, item_name, qty, unit_cost, transaction_timestamp, payment)
        elif "api" in source_system.lower() or "crm" in source_system.lower():
            rename_map = {
                "transaction_id": "source_record_id",
                "txn_id": "source_record_id",
                "crm_cust_id": "customer_id",
                "full_name": "customer_name",
                "email": "customer_email",
                "sku": "product_id",
                "item_name": "product_name",
                "qty": "quantity",
                "unit_cost": "unit_price",
                "transaction_timestamp": "sale_date",
                "payment": "payment_method",
            }
            df_mapped = df_mapped.rename(columns={k: v for k, v in rename_map.items() if k in df_mapped.columns})

        # Legacy Relational DB mappings
        # (order_id, customer_id, sku_code, item_title, order_qty, price_each, ordered_at, payment_type)
        elif "db" in source_system.lower() or "legacy" in source_system.lower() or "rdbms" in source_system.lower():
            rename_map = {
                "order_id": "source_record_id",
                "sku_code": "product_id",
                "item_title": "product_name",
                "order_qty": "quantity",
                "price_each": "unit_price",
                "ordered_at": "sale_date",
                "payment_type": "payment_method",
            }
            df_mapped = df_mapped.rename(columns={k: v for k, v in rename_map.items() if k in df_mapped.columns})

        return df_mapped

    def transform(self, df: pd.DataFrame, source_system: str = "CSV", **kwargs: Any) -> pd.DataFrame:
        """Transform raw extracted dataframe into canonical sales format with calculated metrics."""
        if df.empty:
            return pd.DataFrame()

        # Step 1: Clean raw whitespace and standardized missing string tokens
        df_clean = self.cleaner.transform(df)

        # Step 2: Harmonize source column names to canonical schema
        df_clean = self._map_columns(df_clean, source_system=source_system)

        # Step 3: Normalize types, timestamps, and categorical fields
        df_norm = self.normalizer.transform(df_clean)

        # Ensure required metadata columns exist
        if "source_system" not in df_norm.columns:
            df_norm["source_system"] = source_system

        if "source_record_id" not in df_norm.columns:
            if "sale_id" in df_norm.columns:
                df_norm["source_record_id"] = df_norm["sale_id"]
            else:
                # Generate synthetic surrogate key if absent
                df_norm["source_record_id"] = [f"REC-{uuid.uuid4().hex[:8]}" for _ in range(len(df_norm))]

        # Step 4: Calculate total_amount = quantity * unit_price where valid
        if "total_amount" not in df_norm.columns or df_norm["total_amount"].isna().all():
            df_norm["total_amount"] = df_norm["quantity"] * df_norm["unit_price"]
        else:
            # Recompute total amount if missing or null in individual rows
            calc_total = df_norm["quantity"] * df_norm["unit_price"]
            df_norm["total_amount"] = df_norm["total_amount"].fillna(calc_total)

        if "category" not in df_norm.columns:
            df_norm["category"] = "General"

        if "customer_name" not in df_norm.columns:
            df_norm["customer_name"] = df_norm["customer_id"].apply(
                lambda cid: f"Customer {cid}" if pd.notna(cid) else None
            )

        if "product_name" not in df_norm.columns:
            df_norm["product_name"] = df_norm["product_id"].apply(
                lambda pid: f"Product {pid}" if pd.notna(pid) else None
            )

        # Step 5: Assign deterministic sale_id if not present
        if "sale_id" not in df_norm.columns or df_norm["sale_id"].isna().any():
            df_norm["sale_id"] = df_norm.apply(
                lambda row: f"{source_system}_{row['source_record_id']}"
                if pd.notna(row.get("source_record_id"))
                else str(uuid.uuid4()),
                axis=1,
            )

        return df_norm
