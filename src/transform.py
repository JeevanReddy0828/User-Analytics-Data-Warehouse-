"""
Transform module for User Analytics Data Warehouse.
Handles data cleaning, validation, and transformation.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
import re
import logging
from collections import defaultdict

from config import pipeline_config

logging.basicConfig(level=pipeline_config.log_level)
logger = logging.getLogger(__name__)


@dataclass
class TransformationResult:
    """Result of a transformation operation."""
    input_count: int
    output_count: int
    invalid_count: int
    errors: List[Dict[str, Any]]
    
    @property
    def success_rate(self) -> float:
        if self.input_count == 0:
            return 0.0
        return (self.output_count / self.input_count) * 100


class DataTransformer:
    """Transform raw data into warehouse-ready format."""
    
    # Mapping for standardizing values
    COUNTRY_MAPPING = {
        "USA": "United States",
        "US": "United States",
        "UK": "United Kingdom",
        "GB": "United Kingdom",
    }
    
    PLATFORM_MAPPING = {
        "ios": "ios",
        "iphone": "ios",
        "ipad": "ios",
        "android": "android",
        "web": "web",
        "desktop": "web",
        "mobile_web": "web",
    }
    
    def __init__(self):
        self.errors = []
        self.stats = defaultdict(int)
    
    def transform_users(self, raw_users: List[Dict]) -> Tuple[List[Dict], TransformationResult]:
        """
        Transform raw user data.
        
        Args:
            raw_users: List of raw user dictionaries
            
        Returns:
            Tuple of (transformed users, transformation result)
        """
        transformed = []
        errors = []
        
        for user in raw_users:
            try:
                transformed_user = self._transform_user(user)
                if transformed_user:
                    transformed.append(transformed_user)
            except Exception as e:
                errors.append({
                    "record_id": user.get("user_id", "unknown"),
                    "error": str(e),
                    "record": user
                })
        
        result = TransformationResult(
            input_count=len(raw_users),
            output_count=len(transformed),
            invalid_count=len(errors),
            errors=errors
        )
        
        logger.info(f"Transformed {result.output_count}/{result.input_count} users ({result.success_rate:.1f}%)")
        return transformed, result
    
    def _transform_user(self, user: Dict) -> Optional[Dict]:
        """Transform a single user record."""
        # Validate required fields
        if not user.get("user_id"):
            raise ValueError("Missing user_id")
        
        if not user.get("signup_date"):
            raise ValueError("Missing signup_date")
        
        # Parse and validate signup date
        try:
            signup_date = datetime.strptime(user["signup_date"], "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"Invalid signup_date format: {user['signup_date']}")
        
        # Standardize country
        country = user.get("country", "Unknown")
        country = self.COUNTRY_MAPPING.get(country.upper(), country)
        
        # Standardize platform
        platform = user.get("platform", "web").lower()
        platform = self.PLATFORM_MAPPING.get(platform, platform)
        
        # Determine user segment based on signup date
        days_since_signup = (datetime.now() - signup_date).days
        if days_since_signup <= 7:
            user_segment = "new"
        elif days_since_signup <= 30:
            user_segment = "active"
        elif days_since_signup <= 90:
            user_segment = "established"
        else:
            user_segment = "mature"
        
        # Calculate date key (YYYYMMDD format)
        signup_date_key = int(signup_date.strftime("%Y%m%d"))
        
        return {
            "user_id": user["user_id"].strip(),
            "email": self._clean_email(user.get("email", "")),
            "signup_date": user["signup_date"],
            "signup_date_key": signup_date_key,
            "country": country,
            "region": user.get("region", "Unknown"),
            "city": user.get("city", "Unknown"),
            "platform": platform,
            "device_type": user.get("device_type", "unknown").lower(),
            "acquisition_source": user.get("acquisition_source", "unknown").lower(),
            "acquisition_campaign": user.get("acquisition_campaign", ""),
            "user_segment": user_segment,
            "is_premium": self._parse_bool(user.get("is_premium", False)),
            "lifetime_value": 0.0,
        }
    
    def transform_products(self, raw_products: List[Dict]) -> Tuple[List[Dict], TransformationResult]:
        """Transform raw product data."""
        transformed = []
        errors = []
        
        for product in raw_products:
            try:
                transformed_product = self._transform_product(product)
                if transformed_product:
                    transformed.append(transformed_product)
            except Exception as e:
                errors.append({
                    "record_id": product.get("product_id", "unknown"),
                    "error": str(e),
                    "record": product
                })
        
        result = TransformationResult(
            input_count=len(raw_products),
            output_count=len(transformed),
            invalid_count=len(errors),
            errors=errors
        )
        
        logger.info(f"Transformed {result.output_count}/{result.input_count} products")
        return transformed, result
    
    def _transform_product(self, product: Dict) -> Optional[Dict]:
        """Transform a single product record."""
        if not product.get("product_id"):
            raise ValueError("Missing product_id")
        
        # Parse price
        price = self._parse_decimal(product.get("price", 0))
        
        # Determine price tier if not provided
        price_tier = product.get("price_tier", "")
        if not price_tier:
            if price == 0:
                price_tier = "free"
            elif price < 25:
                price_tier = "low"
            elif price < 100:
                price_tier = "medium"
            elif price < 500:
                price_tier = "high"
            else:
                price_tier = "premium"
        
        return {
            "product_id": product["product_id"].strip(),
            "product_name": product.get("product_name", "Unknown Product"),
            "category": product.get("category", "Uncategorized"),
            "subcategory": product.get("subcategory", ""),
            "price": price,
            "price_tier": price_tier,
            "is_active": self._parse_bool(product.get("is_active", True)),
            "launch_date": product.get("launch_date"),
        }
    
    def transform_events(self, raw_events: List[Dict]) -> Tuple[List[Dict], TransformationResult]:
        """Transform raw event data."""
        transformed = []
        errors = []
        
        for event in raw_events:
            try:
                transformed_event = self._transform_event(event)
                if transformed_event:
                    transformed.append(transformed_event)
            except Exception as e:
                errors.append({
                    "record_id": event.get("event_id", "unknown"),
                    "error": str(e)
                })
        
        result = TransformationResult(
            input_count=len(raw_events),
            output_count=len(transformed),
            invalid_count=len(errors),
            errors=errors
        )
        
        if len(raw_events) > 0:
            logger.debug(f"Transformed batch: {result.output_count}/{result.input_count} events")
        
        return transformed, result
    
    def _transform_event(self, event: Dict) -> Optional[Dict]:
        """Transform a single event record."""
        # Validate required fields
        if not event.get("user_id"):
            raise ValueError("Missing user_id")
        if not event.get("event_type"):
            raise ValueError("Missing event_type")
        if not event.get("event_timestamp"):
            raise ValueError("Missing event_timestamp")
        
        # Parse timestamp
        try:
            event_time = datetime.strptime(event["event_timestamp"], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            raise ValueError(f"Invalid timestamp: {event['event_timestamp']}")
        
        # Calculate date key
        date_key = int(event_time.strftime("%Y%m%d"))
        
        # Parse numeric fields
        duration = self._parse_int(event.get("duration_seconds", 0))
        revenue = self._parse_decimal(event.get("revenue", 0))
        
        return {
            "event_id": event.get("event_id", ""),
            "event_timestamp": event["event_timestamp"],
            "date_key": date_key,
            "user_id": event["user_id"],
            "product_id": event.get("product_id", ""),
            "event_type": event["event_type"].lower().strip(),
            "session_id": event.get("session_id", ""),
            "page_url": event.get("page_url", ""),
            "duration_seconds": max(0, duration),  # No negative durations
            "revenue": max(0, revenue),  # No negative revenue
            "device_type": event.get("device_type", "unknown").lower(),
            "browser": event.get("browser", "unknown"),
            "os": event.get("os", "unknown"),
            "country": event.get("country", "Unknown"),
            "experiment_id": event.get("experiment_id", ""),
            "variant": event.get("variant", ""),
        }
    
    # Helper methods
    def _clean_email(self, email: str) -> str:
        """Clean and validate email address."""
        if not email:
            return ""
        email = email.strip().lower()
        # Basic email validation
        if re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", email):
            return email
        return ""
    
    def _parse_bool(self, value: Any) -> bool:
        """Parse various boolean representations."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("true", "1", "yes", "t")
        return bool(value)
    
    def _parse_int(self, value: Any) -> int:
        """Safely parse integer."""
        try:
            return int(float(value))
        except (ValueError, TypeError):
            return 0
    
    def _parse_decimal(self, value: Any) -> float:
        """Safely parse decimal/float."""
        try:
            return round(float(value), 2)
        except (ValueError, TypeError):
            return 0.0


class DateDimensionGenerator:
    """Generate date dimension table data."""
    
    @staticmethod
    def generate_date_range(start_date: str, end_date: str) -> List[Dict]:
        """
        Generate date dimension records for a date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            
        Returns:
            List of date dimension records
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        
        dates = []
        current = start
        
        while current <= end:
            date_key = int(current.strftime("%Y%m%d"))
            
            dates.append({
                "date_key": date_key,
                "full_date": current.strftime("%Y-%m-%d"),
                "year": current.year,
                "quarter": (current.month - 1) // 3 + 1,
                "month": current.month,
                "month_name": current.strftime("%B"),
                "week_of_year": current.isocalendar()[1],
                "day_of_month": current.day,
                "day_of_week": current.isoweekday(),
                "day_name": current.strftime("%A"),
                "is_weekend": current.isoweekday() >= 6,
                "is_holiday": False,  # Would need holiday calendar integration
            })
            
            current += timedelta(days=1)
        
        logger.info(f"Generated {len(dates)} date dimension records")
        return dates
