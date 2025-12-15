"""
Extract module for User Analytics Data Warehouse.
Handles data extraction from various sources (CSV, JSON, APIs).
"""

import csv
import json
from pathlib import Path
from typing import List, Dict, Any, Generator, Optional
from datetime import datetime
import logging
from dataclasses import dataclass

from config import pipeline_config

logging.basicConfig(level=pipeline_config.log_level)
logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Result of an extraction operation."""
    source: str
    records_count: int
    start_time: datetime
    end_time: datetime
    success: bool
    error_message: Optional[str] = None
    
    @property
    def duration_seconds(self) -> float:
        return (self.end_time - self.start_time).total_seconds()


class DataExtractor:
    """Extract data from various sources."""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
    
    def extract_csv(
        self, 
        filename: str, 
        batch_size: int = None
    ) -> Generator[List[Dict[str, Any]], None, None]:
        """
        Extract data from CSV file in batches.
        
        Args:
            filename: Name of the CSV file
            batch_size: Number of records per batch (None for all at once)
            
        Yields:
            List of dictionaries representing rows
        """
        filepath = self.data_dir / filename
        batch_size = batch_size or pipeline_config.batch_size
        
        logger.info(f"Extracting data from {filepath}")
        start_time = datetime.now()
        
        try:
            with open(filepath, 'r', newline='', encoding='utf-8', errors='replace') as f:
                reader = csv.DictReader(f)
                batch = []
                total_count = 0
                
                for row in reader:
                    batch.append(row)
                    total_count += 1
                    
                    if len(batch) >= batch_size:
                        yield batch
                        logger.debug(f"Yielded batch of {len(batch)} records")
                        batch = []
                
                # Yield remaining records
                if batch:
                    yield batch
                
                logger.info(f"Extracted {total_count} records from {filename}")
                
        except FileNotFoundError:
            logger.error(f"File not found: {filepath}")
            raise
        except Exception as e:
            logger.error(f"Error extracting from {filename}: {e}")
            raise
    
    def extract_json(self, filename: str) -> List[Dict[str, Any]]:
        """
        Extract data from JSON file.
        
        Args:
            filename: Name of the JSON file
            
        Returns:
            List of dictionaries
        """
        filepath = self.data_dir / filename
        logger.info(f"Extracting data from {filepath}")
        
        try:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                data = json.load(f)
                logger.info(f"Extracted {len(data)} records from {filename}")
                return data
        except FileNotFoundError:
            logger.error(f"File not found: {filepath}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {filename}: {e}")
            raise
    
    def extract_users(self, batch_size: int = None) -> Generator[List[Dict], None, None]:
        """Extract user data."""
        yield from self.extract_csv("users.csv", batch_size)
    
    def extract_products(self, batch_size: int = None) -> Generator[List[Dict], None, None]:
        """Extract product data."""
        yield from self.extract_csv("products.csv", batch_size)
    
    def extract_events(self, batch_size: int = None) -> Generator[List[Dict], None, None]:
        """Extract event data."""
        yield from self.extract_csv("events.csv", batch_size)
    
    def get_file_stats(self, filename: str) -> Dict[str, Any]:
        """Get statistics about a data file."""
        filepath = self.data_dir / filename
        
        if not filepath.exists():
            return {"exists": False, "filename": filename}
        
        stats = filepath.stat()
        
        # Count lines for CSV
        line_count = 0
        if filename.endswith('.csv'):
            with open(filepath, 'r') as f:
                line_count = sum(1 for _ in f) - 1  # Subtract header
        
        return {
            "exists": True,
            "filename": filename,
            "size_bytes": stats.st_size,
            "size_mb": round(stats.st_size / (1024 * 1024), 2),
            "modified": datetime.fromtimestamp(stats.st_mtime).isoformat(),
            "record_count": line_count if line_count else None
        }
    
    def validate_source_files(self) -> Dict[str, Any]:
        """Validate that all required source files exist."""
        required_files = ["users.csv", "products.csv", "events.csv"]
        results = {}
        
        for filename in required_files:
            results[filename] = self.get_file_stats(filename)
        
        all_exist = all(r["exists"] for r in results.values())
        results["all_files_present"] = all_exist
        
        return results


class IncrementalExtractor(DataExtractor):
    """
    Extract data incrementally based on timestamps.
    Useful for processing only new/updated records.
    """
    
    def __init__(self, data_dir: str = "data", state_file: str = "extraction_state.json"):
        super().__init__(data_dir)
        self.state_file = Path(data_dir) / state_file
        self.state = self._load_state()
    
    def _load_state(self) -> Dict[str, Any]:
        """Load extraction state from file."""
        if self.state_file.exists():
            with open(self.state_file, 'r') as f:
                return json.load(f)
        return {"last_extraction": {}}
    
    def _save_state(self):
        """Save extraction state to file."""
        with open(self.state_file, 'w') as f:
            json.dump(self.state, f, indent=2)
    
    def get_last_extraction_time(self, source: str) -> Optional[datetime]:
        """Get the last extraction timestamp for a source."""
        timestamp = self.state["last_extraction"].get(source)
        if timestamp:
            return datetime.fromisoformat(timestamp)
        return None
    
    def update_extraction_time(self, source: str, timestamp: datetime = None):
        """Update the last extraction timestamp for a source."""
        timestamp = timestamp or datetime.now()
        self.state["last_extraction"][source] = timestamp.isoformat()
        self._save_state()
    
    def extract_events_incremental(
        self, 
        batch_size: int = None
    ) -> Generator[List[Dict], None, None]:
        """
        Extract only events newer than last extraction.
        
        Yields:
            Batches of new event records
        """
        last_time = self.get_last_extraction_time("events")
        latest_time = None
        
        for batch in self.extract_csv("events.csv", batch_size):
            if last_time:
                # Filter to only new records
                filtered_batch = [
                    record for record in batch
                    if datetime.strptime(record["event_timestamp"], "%Y-%m-%d %H:%M:%S") > last_time
                ]
            else:
                filtered_batch = batch
            
            if filtered_batch:
                # Track the latest timestamp
                for record in filtered_batch:
                    record_time = datetime.strptime(record["event_timestamp"], "%Y-%m-%d %H:%M:%S")
                    if latest_time is None or record_time > latest_time:
                        latest_time = record_time
                
                yield filtered_batch
        
        # Update state with latest timestamp
        if latest_time:
            self.update_extraction_time("events", latest_time)
