"""
Load module for User Analytics Data Warehouse.
Handles loading transformed data into PostgreSQL.
"""

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values, execute_batch
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from contextlib import contextmanager
import logging
from dataclasses import dataclass

from config import db_config, pipeline_config

logging.basicConfig(level=pipeline_config.log_level)
logger = logging.getLogger(__name__)


@dataclass
class LoadResult:
    """Result of a load operation."""
    table_name: str
    records_loaded: int
    records_failed: int
    start_time: datetime
    end_time: datetime
    success: bool
    error_message: Optional[str] = None
    
    @property
    def duration_seconds(self) -> float:
        return (self.end_time - self.start_time).total_seconds()


class DataLoader:
    """Load data into PostgreSQL data warehouse."""
    
    def __init__(self):
        self.connection = None
        self.cursor = None
    
    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = None
        try:
            conn = psycopg2.connect(**db_config.connection_dict)
            yield conn
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    def execute_schema(self, schema_file: str):
        """Execute schema SQL file."""
        logger.info(f"Executing schema from {schema_file}")
        
        with open(schema_file, 'r') as f:
            schema_sql = f.read()
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(schema_sql)
            logger.info("Schema executed successfully")
    
    def load_date_dimension(self, dates: List[Dict]) -> LoadResult:
        """Load date dimension data."""
        start_time = datetime.now()
        
        insert_sql = """
            INSERT INTO dim_dates (
                date_key, full_date, year, quarter, month, month_name,
                week_of_year, day_of_month, day_of_week, day_name, is_weekend, is_holiday
            ) VALUES %s
            ON CONFLICT (date_key) DO NOTHING
        """
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                values = [
                    (
                        d["date_key"], d["full_date"], d["year"], d["quarter"],
                        d["month"], d["month_name"], d["week_of_year"],
                        d["day_of_month"], d["day_of_week"], d["day_name"],
                        d["is_weekend"], d["is_holiday"]
                    )
                    for d in dates
                ]
                
                execute_values(cursor, insert_sql, values, page_size=1000)
                loaded = cursor.rowcount if cursor.rowcount > 0 else len(dates)
                
                return LoadResult(
                    table_name="dim_dates",
                    records_loaded=loaded,
                    records_failed=0,
                    start_time=start_time,
                    end_time=datetime.now(),
                    success=True
                )
        except Exception as e:
            logger.error(f"Error loading dates: {e}")
            return LoadResult(
                table_name="dim_dates",
                records_loaded=0,
                records_failed=len(dates),
                start_time=start_time,
                end_time=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    def load_users(self, users: List[Dict]) -> LoadResult:
        """Load user dimension data."""
        start_time = datetime.now()
        
        insert_sql = """
            INSERT INTO dim_users (
                user_id, email, signup_date, signup_date_key, country, region, city,
                platform, device_type, acquisition_source, acquisition_campaign,
                user_segment, is_premium, lifetime_value
            ) VALUES %s
            ON CONFLICT (user_id) DO UPDATE SET
                user_segment = EXCLUDED.user_segment,
                is_premium = EXCLUDED.is_premium,
                updated_at = CURRENT_TIMESTAMP
        """
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                values = [
                    (
                        u["user_id"], u["email"], u["signup_date"], u["signup_date_key"],
                        u["country"], u["region"], u["city"], u["platform"],
                        u["device_type"], u["acquisition_source"], u["acquisition_campaign"],
                        u["user_segment"], u["is_premium"], u["lifetime_value"]
                    )
                    for u in users
                ]
                
                execute_values(cursor, insert_sql, values, page_size=1000)
                
                return LoadResult(
                    table_name="dim_users",
                    records_loaded=len(users),
                    records_failed=0,
                    start_time=start_time,
                    end_time=datetime.now(),
                    success=True
                )
        except Exception as e:
            logger.error(f"Error loading users: {e}")
            return LoadResult(
                table_name="dim_users",
                records_loaded=0,
                records_failed=len(users),
                start_time=start_time,
                end_time=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    def load_products(self, products: List[Dict]) -> LoadResult:
        """Load product dimension data."""
        start_time = datetime.now()
        
        insert_sql = """
            INSERT INTO dim_products (
                product_id, product_name, category, subcategory,
                price, price_tier, is_active, launch_date
            ) VALUES %s
            ON CONFLICT (product_id) DO UPDATE SET
                price = EXCLUDED.price,
                is_active = EXCLUDED.is_active
        """
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                values = [
                    (
                        p["product_id"], p["product_name"], p["category"],
                        p["subcategory"], p["price"], p["price_tier"],
                        p["is_active"], p["launch_date"]
                    )
                    for p in products
                ]
                
                execute_values(cursor, insert_sql, values, page_size=1000)
                
                return LoadResult(
                    table_name="dim_products",
                    records_loaded=len(products),
                    records_failed=0,
                    start_time=start_time,
                    end_time=datetime.now(),
                    success=True
                )
        except Exception as e:
            logger.error(f"Error loading products: {e}")
            return LoadResult(
                table_name="dim_products",
                records_loaded=0,
                records_failed=len(products),
                start_time=start_time,
                end_time=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    def load_events(self, events: List[Dict]) -> LoadResult:
        """Load event fact data."""
        start_time = datetime.now()
        loaded_count = 0
        failed_count = 0
        
        insert_sql = """
            INSERT INTO fact_user_events (
                event_timestamp, date_key, user_key, product_key, event_type_key,
                session_id, page_url, duration_seconds, revenue,
                device_type, browser, os, country, experiment_id, variant
            )
            SELECT 
                %s::timestamp, %s,
                u.user_key, p.product_key, et.event_type_key,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            FROM dim_users u
            LEFT JOIN dim_products p ON p.product_id = %s
            LEFT JOIN dim_event_types et ON et.event_type = %s
            WHERE u.user_id = %s
        """
        
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                
                batch = []
                for event in events:
                    batch.append((
                        event["event_timestamp"],
                        event["date_key"],
                        event["session_id"],
                        event["page_url"],
                        event["duration_seconds"],
                        event["revenue"],
                        event["device_type"],
                        event["browser"],
                        event["os"],
                        event["country"],
                        event["experiment_id"],
                        event["variant"],
                        event["product_id"] if event["product_id"] else None,
                        event["event_type"],
                        event["user_id"]
                    ))
                    
                    if len(batch) >= pipeline_config.batch_size:
                        execute_batch(cursor, insert_sql, batch, page_size=1000)
                        loaded_count += len(batch)
                        batch = []
                
                # Load remaining
                if batch:
                    execute_batch(cursor, insert_sql, batch, page_size=1000)
                    loaded_count += len(batch)
                
                return LoadResult(
                    table_name="fact_user_events",
                    records_loaded=loaded_count,
                    records_failed=failed_count,
                    start_time=start_time,
                    end_time=datetime.now(),
                    success=True
                )
        except Exception as e:
            logger.error(f"Error loading events: {e}")
            return LoadResult(
                table_name="fact_user_events",
                records_loaded=loaded_count,
                records_failed=len(events) - loaded_count,
                start_time=start_time,
                end_time=datetime.now(),
                success=False,
                error_message=str(e)
            )
    
    def get_table_counts(self) -> Dict[str, int]:
        """Get record counts for all tables."""
        tables = [
            "dim_dates", "dim_users", "dim_products", 
            "dim_event_types", "fact_user_events"
        ]
        
        counts = {}
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for table in tables:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    counts[table] = cursor.fetchone()[0]
                except Exception as e:
                    counts[table] = -1
                    logger.warning(f"Could not count {table}: {e}")
        
        return counts
    
    def truncate_table(self, table_name: str):
        """Truncate a table (for full refresh)."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"TRUNCATE TABLE {table_name} CASCADE")
            logger.info(f"Truncated table {table_name}")
    
    def vacuum_analyze(self, table_name: str = None):
        """Run VACUUM ANALYZE on table(s)."""
        with self.get_connection() as conn:
            conn.autocommit = True
            cursor = conn.cursor()
            if table_name:
                cursor.execute(f"VACUUM ANALYZE {table_name}")
            else:
                cursor.execute("VACUUM ANALYZE")
            logger.info(f"VACUUM ANALYZE completed for {table_name or 'all tables'}")
