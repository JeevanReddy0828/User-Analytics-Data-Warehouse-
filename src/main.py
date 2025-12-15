"""
Main ETL Pipeline for User Analytics Data Warehouse.
Orchestrates the full Extract-Transform-Load process.
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path
import logging

from config import pipeline_config, data_gen_config
from data_generator import DataGenerator
from extract import DataExtractor
from transform import DataTransformer, DateDimensionGenerator
from load import DataLoader
from data_quality import DataQualityChecker
from analytics import AnalyticsGenerator

logging.basicConfig(
    level=pipeline_config.log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Pipeline:
    """Main ETL pipeline orchestrator."""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir
        self.extractor = DataExtractor(data_dir)
        self.transformer = DataTransformer()
        self.loader = DataLoader()
        self.quality_checker = DataQualityChecker()
        self.analytics = AnalyticsGenerator()
        
        self.stats = {
            "start_time": None,
            "end_time": None,
            "users_loaded": 0,
            "products_loaded": 0,
            "events_loaded": 0,
            "quality_checks_passed": 0,
            "quality_checks_failed": 0
        }
    
    def generate_sample_data(self, num_users: int = 10000, num_events: int = 500000):
        """Generate synthetic sample data."""
        logger.info(f"Generating sample data: {num_users} users, {num_events} events")
        
        generator = DataGenerator(seed=data_gen_config.seed)
        generator.generate_users(num_users)
        generator.generate_products(data_gen_config.num_products)
        
        data_gen_config.num_events = num_events
        generator.save_to_csv(self.data_dir)
        
        logger.info("Sample data generation complete")
    
    def setup_schema(self, schema_file: str = "sql/schema.sql"):
        """Initialize database schema."""
        logger.info("Setting up database schema...")
        self.loader.execute_schema(schema_file)
        logger.info("Schema setup complete")
    
    def load_date_dimension(self):
        """Load date dimension table."""
        logger.info("Loading date dimension...")
        dates = DateDimensionGenerator.generate_date_range(
            data_gen_config.start_date,
            data_gen_config.end_date
        )
        result = self.loader.load_date_dimension(dates)
        logger.info(f"Loaded {result.records_loaded} dates")
        return result
    
    def run_etl(self):
        """Run the full ETL pipeline."""
        self.stats["start_time"] = datetime.now()
        logger.info("="*60)
        logger.info("Starting ETL Pipeline")
        logger.info("="*60)
        
        # 1. Load date dimension
        self.load_date_dimension()
        
        # 2. Extract and load users
        logger.info("\n--- Processing Users ---")
        for batch in self.extractor.extract_users():
            transformed, result = self.transformer.transform_users(batch)
            if transformed:
                load_result = self.loader.load_users(transformed)
                self.stats["users_loaded"] += load_result.records_loaded
        logger.info(f"Total users loaded: {self.stats['users_loaded']}")
        
        # 3. Extract and load products
        logger.info("\n--- Processing Products ---")
        for batch in self.extractor.extract_products():
            transformed, result = self.transformer.transform_products(batch)
            if transformed:
                load_result = self.loader.load_products(transformed)
                self.stats["products_loaded"] += load_result.records_loaded
        logger.info(f"Total products loaded: {self.stats['products_loaded']}")
        
        # 4. Extract and load events
        logger.info("\n--- Processing Events ---")
        batch_count = 0
        for batch in self.extractor.extract_events():
            transformed, result = self.transformer.transform_events(batch)
            if transformed:
                load_result = self.loader.load_events(transformed)
                self.stats["events_loaded"] += load_result.records_loaded
                batch_count += 1
                if batch_count % 10 == 0:
                    logger.info(f"Processed {self.stats['events_loaded']} events...")
        logger.info(f"Total events loaded: {self.stats['events_loaded']}")
        
        self.stats["end_time"] = datetime.now()
        duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
        
        logger.info("\n" + "="*60)
        logger.info("ETL Pipeline Complete")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info(f"Users: {self.stats['users_loaded']}")
        logger.info(f"Products: {self.stats['products_loaded']}")
        logger.info(f"Events: {self.stats['events_loaded']}")
        logger.info("="*60)
    
    def run_quality_checks(self) -> bool:
        """Run data quality checks."""
        logger.info("\n--- Running Data Quality Checks ---")
        report = self.quality_checker.run_all_checks()
        
        self.stats["quality_checks_passed"] = report.checks_passed
        self.stats["quality_checks_failed"] = report.checks_failed
        
        return report.success
    
    def generate_analytics(self):
        """Generate analytics tables."""
        logger.info("\n--- Generating Analytics ---")
        metrics = self.analytics.run_all()
        return metrics
    
    def run_full_pipeline(self, skip_data_gen: bool = False, skip_quality: bool = False):
        """Run the complete pipeline end-to-end."""
        try:
            # Generate data if needed
            if not skip_data_gen:
                self.generate_sample_data()
            
            # Setup schema
            self.setup_schema()
            
            # Run ETL
            self.run_etl()
            
            # Quality checks
            if not skip_quality and pipeline_config.enable_quality_checks:
                quality_passed = self.run_quality_checks()
                if not quality_passed:
                    logger.warning("Data quality checks failed!")
            
            # Generate analytics
            metrics = self.generate_analytics()
            
            # Final summary
            self.print_summary(metrics)
            
            return True
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            raise
    
    def print_summary(self, metrics: dict = None):
        """Print pipeline execution summary."""
        print("\n" + "="*60)
        print("PIPELINE EXECUTION SUMMARY")
        print("="*60)
        
        if self.stats["start_time"] and self.stats["end_time"]:
            duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()
            print(f"Duration: {duration:.2f} seconds")
        
        print(f"\nData Loaded:")
        print(f"  Users:    {self.stats['users_loaded']:,}")
        print(f"  Products: {self.stats['products_loaded']:,}")
        print(f"  Events:   {self.stats['events_loaded']:,}")
        
        print(f"\nQuality Checks:")
        print(f"  Passed: {self.stats['quality_checks_passed']}")
        print(f"  Failed: {self.stats['quality_checks_failed']}")
        
        if metrics:
            print(f"\nKey Metrics:")
            print(f"  DAU:      {metrics.get('latest_dau', 0):,}")
            print(f"  Revenue:  ${metrics.get('total_revenue', 0):,.2f}")
        
        print("="*60)


def main():
    parser = argparse.ArgumentParser(description="User Analytics Data Warehouse Pipeline")
    parser.add_argument("--generate-data", action="store_true", help="Generate sample data")
    parser.add_argument("--users", type=int, default=10000, help="Number of users to generate")
    parser.add_argument("--events", type=int, default=500000, help="Number of events to generate")
    parser.add_argument("--skip-quality", action="store_true", help="Skip quality checks")
    parser.add_argument("--etl-only", action="store_true", help="Run ETL only (skip data gen)")
    parser.add_argument("--analytics-only", action="store_true", help="Run analytics only")
    args = parser.parse_args()
    
    pipeline = Pipeline()
    
    if args.generate_data:
        pipeline.generate_sample_data(args.users, args.events)
    elif args.analytics_only:
        metrics = pipeline.generate_analytics()
        pipeline.print_summary(metrics)
    else:
        pipeline.run_full_pipeline(
            skip_data_gen=args.etl_only,
            skip_quality=args.skip_quality
        )


if __name__ == "__main__":
    main()
