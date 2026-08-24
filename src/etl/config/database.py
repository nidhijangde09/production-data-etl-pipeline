"""Database connection and session management using SQLAlchemy 2.0."""

import contextlib
import logging
from typing import Generator
from sqlalchemy import create_engine, text, Engine
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from etl.config.settings import get_settings

logger = logging.getLogger(__name__)
Base = declarative_base()


class DatabaseManager:
    """Manages database connection lifecycles, connection pooling, and health checks."""

    def __init__(self, db_url: str | None = None, echo: bool = False):
        settings = get_settings()
        self.db_url = db_url or settings.DATABASE_URL
        self.engine: Engine = create_engine(
            self.db_url,
            echo=echo,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
        )
        self.SessionFactory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def check_connection(self) -> bool:
        """Verify database connectivity."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            logger.error("Database connection check failed: %s", exc)
            return False

    @contextlib.contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations."""
        session = self.SessionFactory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def create_all_tables(self) -> None:
        """Create all tables registered with SQLAlchemy Base."""
        Base.metadata.create_all(bind=self.engine)

    def drop_all_tables(self) -> None:
        """Drop all tables (used in clean resets and testing)."""
        Base.metadata.drop_all(bind=self.engine)


_db_manager_instance: DatabaseManager | None = None


def get_db_manager(db_url: str | None = None, force_new: bool = False) -> DatabaseManager:
    """Singleton getter for DatabaseManager."""
    global _db_manager_instance
    if _db_manager_instance is None or force_new or db_url is not None:
        _db_manager_instance = DatabaseManager(db_url=db_url)
    return _db_manager_instance
