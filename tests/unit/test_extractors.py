"""Unit tests for multi-source extractors (CSV, REST API, Relational DB)."""

from pathlib import Path
import pandas as pd
import pytest
import responses
from sqlalchemy import create_engine, text
from etl.extractors.csv_extractor import CSVExtractor
from etl.extractors.api_extractor import RestApiExtractor
from etl.extractors.db_extractor import RelationalDbExtractor


class TestCSVExtractor:
    """Unit test suite for CSVExtractor."""

    def test_extract_valid_csv(self, tmp_path: Path):
        file = tmp_path / "valid.csv"
        file.write_text("sale_id,customer_id,quantity\n1,CUST-01,2\n2,CUST-02,5", encoding="utf-8")

        extractor = CSVExtractor(source_name="CSV_TEST")
        result = extractor.extract(file_path=file)

        assert result.is_successful is True
        assert result.records_extracted == 2
        assert len(result.dataframe) == 2
        assert "sale_id" in result.dataframe.columns
        assert "customer_id" in result.dataframe.columns

    def test_extract_nonexistent_file_raises_error(self):
        extractor = CSVExtractor()
        with pytest.raises(FileNotFoundError):
            extractor.extract(file_path="non_existent_file_123.csv")

    def test_extract_empty_csv(self, tmp_path: Path):
        file = tmp_path / "empty.csv"
        file.write_text("", encoding="utf-8")

        extractor = CSVExtractor()
        result = extractor.extract(file_path=file)

        assert result.records_extracted == 0
        assert result.dataframe.empty

    def test_extract_encoding_fallback(self, tmp_path: Path):
        file = tmp_path / "latin1.csv"
        # Write with latin-1 special characters (e.g. café)
        file.write_bytes("customer_id,customer_name\n1,Café René\n".encode("latin-1"))

        extractor = CSVExtractor()
        result = extractor.extract(file_path=file)

        assert result.records_extracted == 1
        assert "café" in result.dataframe["customer_name"].iloc[0].lower()


class TestRestApiExtractor:
    """Unit test suite for RestApiExtractor."""

    @responses.activate
    def test_fetch_paginated_records(self):
        base_url = "https://api.example.com/v1"
        responses.add(
            responses.GET,
            f"{base_url}/sales?page_size=2&page=1",
            json={"data": [{"id": 1, "val": "A"}, {"id": 2, "val": "B"}], "has_next": True},
            status=200,
        )
        responses.add(
            responses.GET,
            f"{base_url}/sales?page_size=2&page=2",
            json={"data": [{"id": 3, "val": "C"}], "has_next": False},
            status=200,
        )

        extractor = RestApiExtractor(base_url=base_url, source_name="TEST_API")
        result = extractor.extract(endpoint="sales", page_size=2)

        assert result.records_extracted == 3
        assert len(result.dataframe) == 3
        assert result.dataframe["id"].tolist() == [1, 2, 3]

    @responses.activate
    def test_api_http_error_handling(self):
        base_url = "https://api.example.com/v1"
        responses.add(
            responses.GET,
            f"{base_url}/sales?page_size=50&page=1",
            status=500,
            json={"error": "Internal Server Error"},
        )

        extractor = RestApiExtractor(base_url=base_url, max_retries=1)
        with pytest.raises(Exception):
            extractor.extract(endpoint="sales")


class TestRelationalDbExtractor:
    """Unit test suite for RelationalDbExtractor."""

    def test_extract_table_and_incremental_watermark(self, tmp_path: Path):
        db_file = tmp_path / "source.db"
        engine = create_engine(f"sqlite:///{db_file}")

        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE orders (id INT, item TEXT, last_modified_at TEXT)"))
            conn.execute(text("INSERT INTO orders VALUES (1, 'Desk', '2026-01-01 10:00:00')"))
            conn.execute(text("INSERT INTO orders VALUES (2, 'Chair', '2026-01-05 12:00:00')"))
            conn.execute(text("INSERT INTO orders VALUES (3, 'Lamp', '2026-01-10 15:00:00')"))

        extractor = RelationalDbExtractor(connection_url=f"sqlite:///{db_file}")

        # Initial full extraction
        res_full = extractor.extract(table_name="orders", watermark_column="last_modified_at")
        assert res_full.records_extracted == 3
        assert res_full.watermark_value == "2026-01-10 15:00:00"

        # Incremental extraction with watermark
        res_inc = extractor.extract(
            table_name="orders",
            watermark_column="last_modified_at",
            watermark_value="2026-01-05 12:00:00",
        )
        assert res_inc.records_extracted == 1
        assert res_inc.dataframe["item"].iloc[0] == "Lamp"
