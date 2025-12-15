-- ============================================================
-- Business Intelligence Queries for User Analytics
-- ============================================================

-- Daily Active Users Trend
SELECT 
    event_date,
    dau,
    wau,
    mau,
    ROUND(dau::decimal / NULLIF(mau, 0) * 100, 2) as stickiness_pct,
    total_revenue
FROM analytics_daily_active_users
WHERE event_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY event_date DESC;

-- Weekly Cohort Retention Matrix
SELECT 
    cohort_week,
    cohort_size,
    MAX(CASE WHEN weeks_since_signup = 0 THEN ROUND(retention_rate * 100, 1) END) as week_0,
    MAX(CASE WHEN weeks_since_signup = 1 THEN ROUND(retention_rate * 100, 1) END) as week_1,
    MAX(CASE WHEN weeks_since_signup = 2 THEN ROUND(retention_rate * 100, 1) END) as week_2,
    MAX(CASE WHEN weeks_since_signup = 3 THEN ROUND(retention_rate * 100, 1) END) as week_3,
    MAX(CASE WHEN weeks_since_signup = 4 THEN ROUND(retention_rate * 100, 1) END) as week_4
FROM analytics_retention_cohorts
WHERE cohort_week >= CURRENT_DATE - INTERVAL '8 weeks'
GROUP BY cohort_week, cohort_size
ORDER BY cohort_week DESC;

-- Conversion Funnel
SELECT 
    funnel_step,
    step_name,
    users_count,
    ROUND(conversion_rate * 100, 2) as step_conversion_pct,
    ROUND(overall_conversion_rate * 100, 2) as overall_conversion_pct
FROM analytics_conversion_funnel
WHERE analysis_date = (SELECT MAX(analysis_date) FROM analytics_conversion_funnel)
ORDER BY funnel_step;

-- Top Acquisition Sources by Revenue
SELECT 
    u.acquisition_source,
    COUNT(DISTINCT u.user_key) as users,
    SUM(f.revenue) as total_revenue,
    ROUND(SUM(f.revenue) / COUNT(DISTINCT u.user_key), 2) as revenue_per_user
FROM dim_users u
JOIN fact_user_events f ON u.user_key = f.user_key
GROUP BY u.acquisition_source
ORDER BY total_revenue DESC;

-- A/B Test Results
SELECT 
    experiment_id,
    variant,
    COUNT(DISTINCT user_key) as users,
    COUNT(*) as events,
    SUM(revenue) as total_revenue,
    ROUND(SUM(revenue) / COUNT(DISTINCT user_key), 2) as revenue_per_user
FROM fact_user_events
WHERE experiment_id IS NOT NULL AND experiment_id != ''
GROUP BY experiment_id, variant
ORDER BY experiment_id, variant;
