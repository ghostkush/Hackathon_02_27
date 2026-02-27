"""
SQLite database connection and table creation helpers.
"""
import sqlite3
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from app.config import DB_PATH

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    """Get a new database connection with row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_cursor() -> Generator[sqlite3.Cursor, None, None]:
    """Context manager for database cursor with auto-commit."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        cursor.close()
        conn.close()


def init_database():
    """Create all required tables if they don't exist."""
    with get_cursor() as cursor:
        # Sampling sites table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sites (
                sample_site TEXT PRIMARY KEY,
                x_coord REAL,
                y_coord REAL,
                lat REAL,
                lon REAL
            )
        """)

        # ZIP codes table (NYC MODZCTA)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS zips (
                zip TEXT PRIMARY KEY,
                centroid_lat REAL,
                centroid_lon REAL
            )
        """)

        # ZIP to site mapping (K nearest sites per ZIP)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS zip_site_map (
                zip TEXT,
                sample_site TEXT,
                distance_km REAL,
                weight REAL,
                PRIMARY KEY (zip, sample_site)
            )
        """)

        # Water quality samples
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS water_samples (
                sample_number INTEGER,
                sample_date TEXT,
                sample_time TEXT,
                sample_site TEXT,
                sample_class TEXT,
                residual_free_chlorine REAL NULL,
                turbidity REAL NULL,
                fluoride REAL NULL,
                coliform_mpn REAL NULL,
                e_coli_mpn REAL NULL
            )
        """)

        # Create index on sample_site and date for efficient queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_water_samples_site_date 
            ON water_samples (sample_site, sample_date)
        """)

        # ZIP summary (precomputed scores)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS zip_summary (
                zip TEXT PRIMARY KEY,
                score INTEGER,
                confidence TEXT,
                used_days INTEGER,
                as_of_start TEXT,
                as_of_end TEXT,
                metrics_json TEXT,
                recommendations_json TEXT,
                sample_count_total INTEGER,
                updated_at TEXT
            )
        """)

    logger.info("Database tables initialized")


def clear_table(table_name: str):
    """Clear all rows from a table."""
    with get_cursor() as cursor:
        cursor.execute(f"DELETE FROM {table_name}")
    logger.info(f"Cleared table: {table_name}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_database()
    print(f"Database initialized at {DB_PATH}")
