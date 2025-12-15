"""
Synthetic Data Generator for User Analytics Data Warehouse.
Generates realistic user behavior data for testing and demonstration.
"""

import random
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Any, Generator
import json
import csv
from pathlib import Path
from dataclasses import dataclass, asdict
import argparse

from config import data_gen_config


@dataclass
class User:
    user_id: str
    email: str
    signup_date: str
    country: str
    region: str
    city: str
    platform: str
    device_type: str
    acquisition_source: str
    acquisition_campaign: str
    is_premium: bool


@dataclass
class Product:
    product_id: str
    product_name: str
    category: str
    subcategory: str
    price: float
    price_tier: str
    is_active: bool
    launch_date: str


@dataclass
class Event:
    event_id: str
    event_timestamp: str
    user_id: str
    product_id: str
    event_type: str
    session_id: str
    page_url: str
    duration_seconds: int
    revenue: float
    device_type: str
    browser: str
    os: str
    country: str
    experiment_id: str
    variant: str


class DataGenerator:
    """Generate synthetic user analytics data."""
    
    # Reference data for realistic generation
    COUNTRIES = [
        ("United States", "California", "San Francisco"),
        ("United States", "New York", "New York City"),
        ("United States", "Texas", "Austin"),
        ("United States", "Washington", "Seattle"),
        ("United Kingdom", "England", "London"),
        ("Germany", "Bavaria", "Munich"),
        ("France", "Île-de-France", "Paris"),
        ("Canada", "Ontario", "Toronto"),
        ("Australia", "New South Wales", "Sydney"),
        ("India", "Karnataka", "Bangalore"),
        ("Japan", "Tokyo", "Tokyo"),
        ("Brazil", "São Paulo", "São Paulo"),
    ]
    
    PLATFORMS = ["web", "ios", "android"]
    DEVICE_TYPES = ["mobile", "tablet", "desktop"]
    ACQUISITION_SOURCES = ["organic", "paid_search", "paid_social", "referral", "email", "direct"]
    CAMPAIGNS = ["summer_promo", "black_friday", "new_year", "product_launch", "retargeting", None]
    
    BROWSERS = ["Chrome", "Safari", "Firefox", "Edge", "Opera"]
    OS_LIST = ["Windows", "macOS", "iOS", "Android", "Linux"]
    
    CATEGORIES = {
        "Electronics": ["Phones", "Laptops", "Tablets", "Accessories"],
        "Clothing": ["Men", "Women", "Kids", "Accessories"],
        "Home": ["Furniture", "Decor", "Kitchen", "Garden"],
        "Sports": ["Fitness", "Outdoor", "Team Sports", "Water Sports"],
    }
    
    EVENT_TYPES = [
        "page_view", "signup_started", "signup_completed",
        "onboarding_started", "onboarding_completed", "first_action",
        "login", "feature_used", "content_viewed", "content_created",
        "share", "comment", "like",
        "add_to_cart", "checkout_started", "purchase", "subscription_started",
        "notification_clicked", "email_opened", "app_opened"
    ]
    
    EVENT_WEIGHTS = {
        "page_view": 30, "login": 20, "feature_used": 15,
        "content_viewed": 10, "like": 8, "comment": 5,
        "share": 3, "add_to_cart": 4, "purchase": 2,
        "signup_completed": 1, "subscription_started": 1
    }
    
    def __init__(self, seed: int = None):
        if seed:
            random.seed(seed)
        self.users: List[User] = []
        self.products: List[Product] = []
        
    def generate_users(self, num_users: int) -> List[User]:
        """Generate synthetic user data."""
        users = []
        start_date = datetime.strptime(data_gen_config.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(data_gen_config.end_date, "%Y-%m-%d")
        
        for i in range(num_users):
            country, region, city = random.choice(self.COUNTRIES)
            signup_date = start_date + timedelta(
                days=random.randint(0, (end_date - start_date).days)
            )
            
            user = User(
                user_id=f"user_{uuid.uuid4().hex[:12]}",
                email=f"user_{i}@example.com",
                signup_date=signup_date.strftime("%Y-%m-%d"),
                country=country,
                region=region,
                city=city,
                platform=random.choice(self.PLATFORMS),
                device_type=random.choice(self.DEVICE_TYPES),
                acquisition_source=random.choice(self.ACQUISITION_SOURCES),
                acquisition_campaign=random.choice(self.CAMPAIGNS) or "",
                is_premium=random.random() < 0.15  # 15% premium users
            )
            users.append(user)
        
        self.users = users
        return users
    
    def generate_products(self, num_products: int) -> List[Product]:
        """Generate synthetic product data."""
        products = []
        
        for i in range(num_products):
            category = random.choice(list(self.CATEGORIES.keys()))
            subcategory = random.choice(self.CATEGORIES[category])
            price = round(random.uniform(9.99, 999.99), 2)
            
            if price < 25:
                price_tier = "low"
            elif price < 100:
                price_tier = "medium"
            elif price < 500:
                price_tier = "high"
            else:
                price_tier = "premium"
            
            product = Product(
                product_id=f"prod_{uuid.uuid4().hex[:8]}",
                product_name=f"{subcategory} Item {i}",
                category=category,
                subcategory=subcategory,
                price=price,
                price_tier=price_tier,
                is_active=random.random() < 0.9,
                launch_date=(datetime.now() - timedelta(days=random.randint(30, 365))).strftime("%Y-%m-%d")
            )
            products.append(product)
        
        self.products = products
        return products
    
    def generate_events(self, num_events: int) -> Generator[Event, None, None]:
        """Generate synthetic event data as a generator for memory efficiency."""
        if not self.users:
            raise ValueError("Generate users first")
        if not self.products:
            raise ValueError("Generate products first")
        
        start_date = datetime.strptime(data_gen_config.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(data_gen_config.end_date, "%Y-%m-%d")
        
        # Create weighted event type list
        weighted_events = []
        for event_type, weight in self.EVENT_WEIGHTS.items():
            weighted_events.extend([event_type] * weight)
        
        # Active experiments
        experiments = [
            ("exp_checkout_flow", ["control", "variant_a", "variant_b"]),
            ("exp_homepage_redesign", ["control", "new_design"]),
            ("exp_pricing_test", ["control", "discount_10", "discount_20"]),
            (None, [None])  # No experiment
        ]
        
        session_id = None
        session_user = None
        session_start = None
        
        for i in range(num_events):
            # Select user (power law distribution - some users more active)
            user_idx = int(abs(random.gauss(0, len(self.users) / 4))) % len(self.users)
            user = self.users[user_idx]
            
            # Generate timestamp after user signup
            user_signup = datetime.strptime(user.signup_date, "%Y-%m-%d")
            min_date = max(start_date, user_signup)
            if min_date >= end_date:
                min_date = end_date - timedelta(days=1)
            
            event_date = min_date + timedelta(
                days=random.randint(0, (end_date - min_date).days),
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )
            
            # Session management
            if session_user != user.user_id or (session_start and (event_date - session_start).seconds > 1800):
                session_id = f"sess_{uuid.uuid4().hex[:16]}"
                session_user = user.user_id
                session_start = event_date
            
            # Select event type
            event_type = random.choice(weighted_events)
            
            # Select product (if applicable)
            product = random.choice(self.products) if random.random() < 0.7 else None
            
            # Calculate revenue for purchase events
            revenue = 0.0
            if event_type == "purchase" and product:
                revenue = product.price * random.randint(1, 3)
            elif event_type == "subscription_started":
                revenue = random.choice([9.99, 19.99, 49.99])
            
            # A/B test assignment
            exp_id, variants = random.choice(experiments)
            variant = random.choice(variants) if exp_id else None
            
            event = Event(
                event_id=f"evt_{uuid.uuid4().hex}",
                event_timestamp=event_date.strftime("%Y-%m-%d %H:%M:%S"),
                user_id=user.user_id,
                product_id=product.product_id if product else "",
                event_type=event_type,
                session_id=session_id,
                page_url=f"/page/{event_type.replace('_', '-')}",
                duration_seconds=random.randint(5, 300),
                revenue=round(revenue, 2),
                device_type=user.device_type,
                browser=random.choice(self.BROWSERS),
                os=random.choice(self.OS_LIST),
                country=user.country,
                experiment_id=exp_id or "",
                variant=variant or ""
            )
            
            yield event
    
    def save_to_csv(self, output_dir: str = "data"):
        """Save generated data to CSV files."""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Save users
        with open(output_path / "users.csv", "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(asdict(self.users[0]).keys()))
            writer.writeheader()
            for user in self.users:
                writer.writerow(asdict(user))
        print(f"Saved {len(self.users)} users to {output_path / 'users.csv'}")
        
        # Save products
        with open(output_path / "products.csv", "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(asdict(self.products[0]).keys()))
            writer.writeheader()
            for product in self.products:
                writer.writerow(asdict(product))
        print(f"Saved {len(self.products)} products to {output_path / 'products.csv'}")
        
        # Save events (streaming to handle large volumes)
        events_count = 0
        with open(output_path / "events.csv", "w", newline="") as f:
            writer = None
            for event in self.generate_events(data_gen_config.num_events):
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(asdict(event).keys()))
                    writer.writeheader()
                writer.writerow(asdict(event))
                events_count += 1
                if events_count % 100000 == 0:
                    print(f"Generated {events_count} events...")
        
        print(f"Saved {events_count} events to {output_path / 'events.csv'}")
    
    def save_to_json(self, output_dir: str = "data"):
        """Save generated data to JSON files."""
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        with open(output_path / "users.json", "w") as f:
            json.dump([asdict(u) for u in self.users], f, indent=2)
        
        with open(output_path / "products.json", "w") as f:
            json.dump([asdict(p) for p in self.products], f, indent=2)
        
        print(f"Saved data to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic analytics data")
    parser.add_argument("--users", type=int, default=10000, help="Number of users")
    parser.add_argument("--events", type=int, default=500000, help="Number of events")
    parser.add_argument("--products", type=int, default=100, help="Number of products")
    parser.add_argument("--output", type=str, default="data", help="Output directory")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()
    
    print(f"Generating synthetic data...")
    print(f"  Users: {args.users}")
    print(f"  Products: {args.products}")
    print(f"  Events: {args.events}")
    
    generator = DataGenerator(seed=args.seed)
    generator.generate_users(args.users)
    generator.generate_products(args.products)
    
    # Update config for events
    data_gen_config.num_events = args.events
    
    generator.save_to_csv(args.output)
    print("Data generation complete!")


if __name__ == "__main__":
    main()
