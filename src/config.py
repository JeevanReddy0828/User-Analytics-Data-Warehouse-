"""
Configuration management for the User Analytics Data Warehouse.
Loads settings from environment variables with sensible defaults.
"""

import os
from dataclasses import dataclass
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


@dataclass
class DatabaseConfig:
    """Database connection configuration."""
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", "5432"))
    name: str = os.getenv("DB_NAME", "analytics")
    user: str = os.getenv("DB_USER", "postgres")
    password: str = os.getenv("DB_PASSWORD", "postgres")
    
    @property
    def connection_string(self) -> str:
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"
    
    @property
    def connection_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.name,
            "user": self.user,
            "password": self.password
        }


@dataclass
class PipelineConfig:
    """ETL pipeline configuration."""
    batch_size: int = int(os.getenv("BATCH_SIZE", "10000"))
    enable_quality_checks: bool = os.getenv("ENABLE_QUALITY_CHECKS", "true").lower() == "true"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    data_dir: str = os.getenv("DATA_DIR", "data")
    max_retries: int = int(os.getenv("MAX_RETRIES", "3"))
    retry_delay: int = int(os.getenv("RETRY_DELAY", "5"))


@dataclass
class DataGeneratorConfig:
    """Synthetic data generation configuration."""
    num_users: int = int(os.getenv("NUM_USERS", "10000"))
    num_events: int = int(os.getenv("NUM_EVENTS", "500000"))
    num_products: int = int(os.getenv("NUM_PRODUCTS", "100"))
    start_date: str = os.getenv("START_DATE", "2024-01-01")
    end_date: str = os.getenv("END_DATE", "2024-12-31")
    seed: Optional[int] = int(os.getenv("RANDOM_SEED", "42")) if os.getenv("RANDOM_SEED") else 42


# Global configuration instances
db_config = DatabaseConfig()
pipeline_config = PipelineConfig()
data_gen_config = DataGeneratorConfig()
