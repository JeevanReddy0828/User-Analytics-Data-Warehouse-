# Data Dictionary

## Overview
This document describes all tables in the User Analytics Data Warehouse.

---

## Dimension Tables

### dim_dates
Date dimension for time-based analysis.

| Column | Type | Description |
|--------|------|-------------|
| date_key | INTEGER | Primary key (YYYYMMDD format) |
| full_date | DATE | Full date value |
| year | INTEGER | Year (e.g., 2024) |
| quarter | INTEGER | Quarter (1-4) |
| month | INTEGER | Month (1-12) |
| month_name | VARCHAR(20) | Month name (e.g., "January") |
| week_of_year | INTEGER | Week number (1-52) |
| day_of_month | INTEGER | Day (1-31) |
| day_of_week | INTEGER | Day of week (1=Monday, 7=Sunday) |
| day_name | VARCHAR(20) | Day name (e.g., "Monday") |
| is_weekend | BOOLEAN | True if Saturday or Sunday |
| is_holiday | BOOLEAN | True if holiday |

### dim_users
User dimension containing user attributes.

| Column | Type | Description |
|--------|------|-------------|
| user_key | SERIAL | Surrogate primary key |
| user_id | VARCHAR(50) | Natural key (unique) |
| email | VARCHAR(255) | User email |
| signup_date | DATE | Registration date |
| signup_date_key | INTEGER | FK to dim_dates |
| country | VARCHAR(100) | User country |
| region | VARCHAR(100) | State/region |
| city | VARCHAR(100) | City |
| platform | VARCHAR(50) | web, ios, android |
| device_type | VARCHAR(50) | mobile, tablet, desktop |
| acquisition_source | VARCHAR(100) | organic, paid, referral, etc. |
| acquisition_campaign | VARCHAR(200) | Campaign name |
| user_segment | VARCHAR(50) | new, active, power, dormant, churned |
| lifetime_value | DECIMAL(12,2) | Total revenue from user |
| is_premium | BOOLEAN | Premium subscription status |

### dim_products
Product dimension containing product catalog.

| Column | Type | Description |
|--------|------|-------------|
| product_key | SERIAL | Surrogate primary key |
| product_id | VARCHAR(50) | Natural key (unique) |
| product_name | VARCHAR(255) | Product name |
| category | VARCHAR(100) | Main category |
| subcategory | VARCHAR(100) | Subcategory |
| price | DECIMAL(10,2) | Product price |
| price_tier | VARCHAR(20) | free, low, medium, high, premium |
| is_active | BOOLEAN | Currently available |
| launch_date | DATE | Product launch date |

### dim_event_types
Event type dimension defining event taxonomy.

| Column | Type | Description |
|--------|------|-------------|
| event_type_key | SERIAL | Surrogate primary key |
| event_type | VARCHAR(100) | Event name (unique) |
| event_category | VARCHAR(50) | engagement, conversion, retention, acquisition |
| funnel_step | INTEGER | Position in conversion funnel (1-4) |
| is_conversion_event | BOOLEAN | True if conversion event |
| event_weight | DECIMAL(3,2) | Weight for engagement scoring |
| description | TEXT | Event description |

---

## Fact Table

### fact_user_events
Central fact table recording all user interactions.

| Column | Type | Description |
|--------|------|-------------|
| event_id | BIGSERIAL | Primary key |
| event_timestamp | TIMESTAMP | When event occurred |
| date_key | INTEGER | FK to dim_dates |
| user_key | INTEGER | FK to dim_users |
| product_key | INTEGER | FK to dim_products (nullable) |
| event_type_key | INTEGER | FK to dim_event_types |
| session_id | VARCHAR(100) | Session identifier |
| page_url | VARCHAR(500) | Page where event occurred |
| referrer_url | VARCHAR(500) | Referrer URL |
| duration_seconds | INTEGER | Time spent (for applicable events) |
| revenue | DECIMAL(12,2) | Revenue generated |
| quantity | INTEGER | Item quantity |
| device_type | VARCHAR(50) | Device used |
| browser | VARCHAR(50) | Browser name |
| os | VARCHAR(50) | Operating system |
| country | VARCHAR(100) | Country at time of event |
| experiment_id | VARCHAR(100) | A/B test identifier |
| variant | VARCHAR(50) | A/B test variant |

---

## Analytics Tables

### analytics_daily_active_users
Pre-aggregated daily user metrics.

| Column | Type | Description |
|--------|------|-------------|
| date_key | INTEGER | Primary key, FK to dim_dates |
| event_date | DATE | Date |
| dau | INTEGER | Daily Active Users |
| wau | INTEGER | Weekly Active Users (rolling 7 days) |
| mau | INTEGER | Monthly Active Users (rolling 30 days) |
| new_users | INTEGER | Users who signed up this day |
| returning_users | INTEGER | Users active but not new |
| total_sessions | INTEGER | Total sessions |
| total_events | INTEGER | Total events |
| avg_session_duration | DECIMAL | Average session length |
| avg_events_per_user | DECIMAL | Events per active user |
| total_revenue | DECIMAL | Daily revenue |

### analytics_retention_cohorts
Weekly retention cohort analysis.

| Column | Type | Description |
|--------|------|-------------|
| cohort_week | DATE | Week of user signup |
| weeks_since_signup | INTEGER | Weeks elapsed (0 = signup week) |
| cohort_size | INTEGER | Users in cohort |
| retained_users | INTEGER | Users still active |
| retention_rate | DECIMAL(5,4) | retained_users / cohort_size |
| avg_events_per_user | DECIMAL | Average events for retained users |
| revenue_per_user | DECIMAL | Average revenue for retained users |

### analytics_conversion_funnel
Conversion funnel metrics.

| Column | Type | Description |
|--------|------|-------------|
| analysis_date | DATE | Date of analysis |
| funnel_step | INTEGER | Step number (1-4) |
| step_name | VARCHAR(100) | Step name |
| users_count | INTEGER | Users reaching this step |
| conversion_rate | DECIMAL(5,4) | Conversion from previous step |
| overall_conversion_rate | DECIMAL(5,4) | Conversion from step 1 |
| avg_time_to_convert | INTERVAL | Average time to reach step |

---

## Key Metrics Definitions

| Metric | Definition |
|--------|------------|
| **DAU** | Unique users with ≥1 event on a given day |
| **WAU** | Unique users with ≥1 event in rolling 7 days |
| **MAU** | Unique users with ≥1 event in rolling 30 days |
| **Stickiness** | DAU / MAU ratio (higher = more engaged) |
| **D7 Retention** | % of users active 7 days after signup |
| **ARPU** | Average Revenue Per User |
| **LTV** | Lifetime Value (total revenue per user) |
