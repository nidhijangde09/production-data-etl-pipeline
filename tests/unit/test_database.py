"""Unit tests for DatabaseManager and connection lifecycles."""

from pathlib import Path
import pytest
from sqlalchemy import text
from etl.config.database import DatabaseManager, get_db_manager
from etl.models.schema import Customer


class TestDatabaseManager:
    """Tests for DatabaseManager lifecycle, connection checking, and session scope."""

    def test_database_manager_sqlite(self, tmp_path: Path):
        db_path = tmp_path / "test.db"
        manager = DatabaseManager(db_url=f"sqlite:///{db_path}")

        assert manager.check_connection() is True
        manager.create_all_tables()

        with manager.session_scope() as session:
            session.add(Customer(customer_id="CUST-DB-1", customer_name="Test Customer"))

        with manager.session_scope() as session:
            cust = session.query(Customer).filter_by(customer_id="CUST-DB-1").first()
            assert cust is not None
            assert cust.customer_name == "Test Customer"

        manager.drop_all_tables()

    def test_session_scope_rollback_on_error(self, tmp_path: Path):
        db_path = tmp_path / "test_rollback.db"
        manager = DatabaseManager(db_url=f"sqlite:///{db_path}")
        manager.create_all_tables()

        with pytest.raises(RuntimeError):
            with manager.session_scope() as session:
                session.add(Customer(customer_id="CUST-ROLLBACK", customer_name="Rollback Test"))
                raise RuntimeError("Simulated transaction crash")

        with manager.session_scope() as session:
            cust = session.query(Customer).filter_by(customer_id="CUST-ROLLBACK").first()
            assert cust is None
