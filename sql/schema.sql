-- ============================================================
-- User Analytics Data Warehouse Schema
-- Star Schema Design for User Behavior Analytics
-- ============================================================

-- Drop existing tables if they exist
DROP TABLE IF EXISTS fact_user_events CASCADE;
DROP TABLE IF EXISTS dim_users CASCADE;
DROP TABLE IF EXISTS dim_products CASCADE;
DROP TABLE IF EXISTS dim_dates CASCADE;
DROP TABLE IF EXISTS dim_event_types CASCADE;
DROP TABLE IF EXISTS analytics_daily_active_users CASCADE;
DROP TABLE IF EXISTS analytics_retention_cohorts CASCADE;
DROP TABLE IF EXISTS analytics_conversion_funnel CASCADE;

-- ============================================================
-- DIMENSION TABLES
-- ============================================================

-- Date Dimension
CREATE TABLE dim_dates (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    week_of_year INTEGER NOT NULL,
    day_of_month INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_holiday BOOLEAN DEFAULT FALSE
);

-- Users Dimension
CREATE TABLE dim_users (
    user_key SERIAL PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(255),
    signup_date DATE NOT NULL,
    signup_date_key INTEGER REFERENCES dim_dates(date_key),
    country VARCHAR(100),
    region VARCHAR(100),
    city VARCHAR(100),
    platform VARCHAR(50), -- web, ios, android
    device_type VARCHAR(50), -- mobile, tablet, desktop
    acquisition_source VARCHAR(100), -- organic, paid, referral, social
    acquisition_campaign VARCHAR(200),
    user_segment VARCHAR(50), -- new, active, power, dormant, churned
    lifetime_value DECIMAL(12,2) DEFAULT 0,
    is_premium BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Products Dimension
CREATE TABLE dim_products (
    product_key SERIAL PRIMARY KEY,
    product_id VARCHAR(50) NOT NULL UNIQUE,
    product_name VARCHAR(255) NOT NULL,
    category VARCHAR(100),
    subcategory VARCHAR(100),
    price DECIMAL(10,2),
    price_tier VARCHAR(20), -- free, low, medium, high, premium
    is_active BOOLEAN DEFAULT TRUE,
    launch_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Event Types Dimension
CREATE TABLE dim_event_types (
    event_type_key SERIAL PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL UNIQUE,
    event_category VARCHAR(50), -- engagement, conversion, retention, acquisition
    funnel_step INTEGER, -- 1=awareness, 2=activation, 3=engagement, 4=monetization
    is_conversion_event BOOLEAN DEFAULT FALSE,
    event_weight DECIMAL(3,2) DEFAULT 1.0, -- for engagement scoring
    description TEXT
);

-- ============================================================
-- FACT TABLE
-- ============================================================

-- User Events Fact Table
CREATE TABLE fact_user_events (
    event_id BIGSERIAL PRIMARY KEY,
    event_timestamp TIMESTAMP NOT NULL,
    date_key INTEGER NOT NULL REFERENCES dim_dates(date_key),
    user_key INTEGER NOT NULL REFERENCES dim_users(user_key),
    product_key INTEGER REFERENCES dim_products(product_key),
    event_type_key INTEGER NOT NULL REFERENCES dim_event_types(event_type_key),
    session_id VARCHAR(100),
    
    -- Event attributes
    page_url VARCHAR(500),
    referrer_url VARCHAR(500),
    
    -- Metrics
    duration_seconds INTEGER,
    revenue DECIMAL(12,2) DEFAULT 0,
    quantity INTEGER DEFAULT 1,
    
    -- Context
    device_type VARCHAR(50),
    browser VARCHAR(50),
    os VARCHAR(50),
    country VARCHAR(100),
    
    -- A/B Testing
    experiment_id VARCHAR(100),
    variant VARCHAR(50),
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- ANALYTICS TABLES (Aggregated)
-- ============================================================

-- Daily Active Users
CREATE TABLE analytics_daily_active_users (
    date_key INTEGER PRIMARY KEY REFERENCES dim_dates(date_key),
    event_date DATE NOT NULL,
    dau INTEGER NOT NULL, -- Daily Active Users
    wau INTEGER, -- Weekly Active Users (rolling 7 days)
    mau INTEGER, -- Monthly Active Users (rolling 30 days)
    new_users INTEGER,
    returning_users INTEGER,
    churned_users INTEGER,
    total_sessions INTEGER,
    total_events INTEGER,
    avg_session_duration DECIMAL(10,2),
    avg_events_per_user DECIMAL(10,2),
    total_revenue DECIMAL(15,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Retention Cohorts
CREATE TABLE analytics_retention_cohorts (
    id SERIAL PRIMARY KEY,
    cohort_week DATE NOT NULL,
    weeks_since_signup INTEGER NOT NULL,
    cohort_size INTEGER NOT NULL,
    retained_users INTEGER NOT NULL,
    retention_rate DECIMAL(5,4) NOT NULL,
    avg_events_per_user DECIMAL(10,2),
    revenue_per_user DECIMAL(12,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(cohort_week, weeks_since_signup)
);

-- Conversion Funnel
CREATE TABLE analytics_conversion_funnel (
    id SERIAL PRIMARY KEY,
    analysis_date DATE NOT NULL,
    funnel_step INTEGER NOT NULL,
    step_name VARCHAR(100) NOT NULL,
    users_count INTEGER NOT NULL,
    conversion_rate DECIMAL(5,4), -- from previous step
    overall_conversion_rate DECIMAL(5,4), -- from step 1
    avg_time_to_convert INTERVAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(analysis_date, funnel_step)
);

-- ============================================================
-- INDEXES FOR PERFORMANCE
-- ============================================================

-- Fact table indexes
CREATE INDEX idx_fact_events_date ON fact_user_events(date_key);
CREATE INDEX idx_fact_events_user ON fact_user_events(user_key);
CREATE INDEX idx_fact_events_timestamp ON fact_user_events(event_timestamp);
CREATE INDEX idx_fact_events_session ON fact_user_events(session_id);
CREATE INDEX idx_fact_events_experiment ON fact_user_events(experiment_id) WHERE experiment_id IS NOT NULL;

-- Dimension indexes
CREATE INDEX idx_dim_users_signup ON dim_users(signup_date);
CREATE INDEX idx_dim_users_segment ON dim_users(user_segment);
CREATE INDEX idx_dim_users_country ON dim_users(country);

-- ============================================================
-- SEED DATA: Event Types
-- ============================================================

INSERT INTO dim_event_types (event_type, event_category, funnel_step, is_conversion_event, event_weight, description) VALUES
-- Acquisition events
('page_view', 'acquisition', 1, FALSE, 0.1, 'User viewed a page'),
('signup_started', 'acquisition', 1, FALSE, 0.3, 'User started signup flow'),
('signup_completed', 'acquisition', 1, TRUE, 1.0, 'User completed registration'),

-- Activation events
('onboarding_started', 'activation', 2, FALSE, 0.2, 'User started onboarding'),
('onboarding_completed', 'activation', 2, TRUE, 1.0, 'User completed onboarding'),
('first_action', 'activation', 2, TRUE, 0.8, 'User performed first key action'),

-- Engagement events
('login', 'engagement', 3, FALSE, 0.2, 'User logged in'),
('feature_used', 'engagement', 3, FALSE, 0.4, 'User used a feature'),
('content_viewed', 'engagement', 3, FALSE, 0.3, 'User viewed content'),
('content_created', 'engagement', 3, FALSE, 0.6, 'User created content'),
('share', 'engagement', 3, FALSE, 0.5, 'User shared content'),
('comment', 'engagement', 3, FALSE, 0.4, 'User commented'),
('like', 'engagement', 3, FALSE, 0.2, 'User liked content'),

-- Monetization events
('add_to_cart', 'conversion', 4, FALSE, 0.5, 'User added item to cart'),
('checkout_started', 'conversion', 4, FALSE, 0.7, 'User started checkout'),
('purchase', 'conversion', 4, TRUE, 1.0, 'User completed purchase'),
('subscription_started', 'conversion', 4, TRUE, 1.0, 'User started subscription'),

-- Retention events
('notification_clicked', 'retention', 3, FALSE, 0.3, 'User clicked notification'),
('email_opened', 'retention', 3, FALSE, 0.2, 'User opened email'),
('app_opened', 'retention', 3, FALSE, 0.3, 'User opened app');

-- ============================================================
-- VIEWS FOR COMMON QUERIES
-- ============================================================

-- Active users summary view
CREATE OR REPLACE VIEW vw_active_users_summary AS
SELECT 
    d.full_date,
    COUNT(DISTINCT f.user_key) as active_users,
    COUNT(DISTINCT f.session_id) as sessions,
    COUNT(*) as total_events,
    SUM(f.revenue) as total_revenue
FROM fact_user_events f
JOIN dim_dates d ON f.date_key = d.date_key
WHERE d.full_date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY d.full_date
ORDER BY d.full_date;

-- User engagement score view
CREATE OR REPLACE VIEW vw_user_engagement AS
SELECT 
    u.user_id,
    u.user_segment,
    COUNT(DISTINCT f.date_key) as active_days,
    COUNT(*) as total_events,
    SUM(et.event_weight) as engagement_score,
    MAX(d.full_date) as last_active_date,
    SUM(f.revenue) as total_revenue
FROM dim_users u
JOIN fact_user_events f ON u.user_key = f.user_key
JOIN dim_dates d ON f.date_key = d.date_key
JOIN dim_event_types et ON f.event_type_key = et.event_type_key
GROUP BY u.user_id, u.user_segment;
