"""
Unit tests for data transformation module.
"""

import pytest
from datetime import datetime
import sys
sys.path.insert(0, 'src')

from transform import DataTransformer, DateDimensionGenerator


class TestDataTransformer:
    """Tests for DataTransformer class."""
    
    def setup_method(self):
        self.transformer = DataTransformer()
    
    def test_transform_user_valid(self):
        """Test transforming a valid user record."""
        raw_user = {
            "user_id": "user_123",
            "email": "test@example.com",
            "signup_date": "2024-06-15",
            "country": "United States",
            "region": "California",
            "city": "San Francisco",
            "platform": "ios",
            "device_type": "mobile",
            "acquisition_source": "organic",
            "acquisition_campaign": "",
            "is_premium": "false"
        }
        
        transformed, result = self.transformer.transform_users([raw_user])
        
        assert result.output_count == 1
        assert result.invalid_count == 0
        assert transformed[0]["user_id"] == "user_123"
        assert transformed[0]["platform"] == "ios"
        assert transformed[0]["is_premium"] == False
        assert transformed[0]["signup_date_key"] == 20240615
    
    def test_transform_user_missing_id(self):
        """Test that missing user_id raises error."""
        raw_user = {
            "email": "test@example.com",
            "signup_date": "2024-06-15"
        }
        
        transformed, result = self.transformer.transform_users([raw_user])
        
        assert result.output_count == 0
        assert result.invalid_count == 1
    
    def test_transform_user_standardize_country(self):
        """Test country name standardization."""
        raw_user = {
            "user_id": "user_123",
            "signup_date": "2024-06-15",
            "country": "USA"
        }
        
        transformed, result = self.transformer.transform_users([raw_user])
        
        assert transformed[0]["country"] == "United States"
    
    def test_transform_event_valid(self):
        """Test transforming a valid event record."""
        raw_event = {
            "event_id": "evt_123",
            "event_timestamp": "2024-06-15 10:30:00",
            "user_id": "user_123",
            "product_id": "prod_456",
            "event_type": "page_view",
            "session_id": "sess_789",
            "duration_seconds": "120",
            "revenue": "0"
        }
        
        transformed, result = self.transformer.transform_events([raw_event])
        
        assert result.output_count == 1
        assert transformed[0]["date_key"] == 20240615
        assert transformed[0]["duration_seconds"] == 120
        assert transformed[0]["event_type"] == "page_view"
    
    def test_transform_event_invalid_timestamp(self):
        """Test that invalid timestamp raises error."""
        raw_event = {
            "event_id": "evt_123",
            "event_timestamp": "invalid-date",
            "user_id": "user_123",
            "event_type": "page_view"
        }
        
        transformed, result = self.transformer.transform_events([raw_event])
        
        assert result.output_count == 0
        assert result.invalid_count == 1
    
    def test_transform_product_price_tier(self):
        """Test automatic price tier calculation."""
        raw_product = {
            "product_id": "prod_123",
            "product_name": "Test Product",
            "price": "75.00"
        }
        
        transformed, result = self.transformer.transform_products([raw_product])
        
        assert transformed[0]["price_tier"] == "medium"
        assert transformed[0]["price"] == 75.0
    
    def test_parse_bool_variations(self):
        """Test boolean parsing with various inputs."""
        assert self.transformer._parse_bool(True) == True
        assert self.transformer._parse_bool(False) == False
        assert self.transformer._parse_bool("true") == True
        assert self.transformer._parse_bool("false") == False
        assert self.transformer._parse_bool("1") == True
        assert self.transformer._parse_bool("0") == False
        assert self.transformer._parse_bool("yes") == True


class TestDateDimensionGenerator:
    """Tests for DateDimensionGenerator class."""
    
    def test_generate_date_range(self):
        """Test generating date dimension records."""
        dates = DateDimensionGenerator.generate_date_range("2024-01-01", "2024-01-07")
        
        assert len(dates) == 7
        assert dates[0]["date_key"] == 20240101
        assert dates[0]["day_name"] == "Monday"
        assert dates[6]["date_key"] == 20240107
    
    def test_weekend_detection(self):
        """Test weekend flag is set correctly."""
        dates = DateDimensionGenerator.generate_date_range("2024-01-06", "2024-01-07")
        
        # Jan 6, 2024 is Saturday, Jan 7 is Sunday
        assert dates[0]["is_weekend"] == True
        assert dates[1]["is_weekend"] == True
    
    def test_quarter_calculation(self):
        """Test quarter is calculated correctly."""
        dates = DateDimensionGenerator.generate_date_range("2024-04-15", "2024-04-15")
        
        assert dates[0]["quarter"] == 2
        assert dates[0]["month"] == 4


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
