"""
Analytics module for User Analytics Data Warehouse.
Generates analytics tables and business metrics.
"""

import psycopg2
from typing import Dict, Any
from datetime import datetime
import logging

from config import db_config, pipeline_config

logging.basicConfig(level=pipeline_config.log_level)
logger = logging.getLogger(__name__)


class AnalyticsGenerator:
    """Generate analytics tables and metrics."""
    
    def _get_connection(self):
        return psycopg2.connect(**db_config.connection_dict)
    
    def generate_daily_active_users(self, start_date: str = None, end_date: str = None):
        """Generate Daily/Weekly/Monthly Active Users metrics."""
        logger.info("Generating Daily Active Users metrics...")
        
        query = """
        INSERT INTO analytics_daily_active_users (
            date_key, event_date, dau, wau, mau, new_users, returning_users,
            total_sessions, total_events, avg_session_duration, avg_events_per_user, total_revenue
        )
        WITH daily_stats AS (
            SELECT 
                d.date_key,
                d.full_date as event_date,
                COUNT(DISTINCT f.user_key) as dau,
                COUNT(DISTINCT f.session_id) as total_sessions,
                COUNT(*) as total_events,
                AVG(f.duration_seconds) as avg_duration,
                SUM(f.revenue) as total_revenue
            FROM dim_dates d
            LEFT JOIN fact_user_events f ON d.date_key = f.date_key
            WHERE d.full_date BETWEEN COALESCE(%s::date, '2024-01-01') AND COALESCE(%s::date, CURRENT_DATE)
            GROUP BY d.date_key, d.full_date
        )
        SELECT 
            ds.date_key, ds.event_date, COALESCE(ds.dau, 0),
            COALESCE(ds.dau, 0), COALESCE(ds.dau, 0), 0, COALESCE(ds.dau, 0),
            COALESCE(ds.total_sessions, 0), COALESCE(ds.total_events, 0),
            COALESCE(ds.avg_duration, 0),
            CASE WHEN ds.dau > 0 THEN ds.total_events::decimal / ds.dau ELSE 0 END,
            COALESCE(ds.total_revenue, 0)
        FROM daily_stats ds
        ON CONFLICT (date_key) DO UPDATE SET
            dau = EXCLUDED.dau, total_events = EXCLUDED.total_events,
            total_revenue = EXCLUDED.total_revenue, created_at = CURRENT_TIMESTAMP
        """
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (start_date, end_date))
            conn.commit()
            logger.info("Generated DAU metrics")
    
    def generate_retention_cohorts(self, weeks_back: int = 12):
        """Generate weekly retention cohort analysis."""
        logger.info("Generating retention cohorts...")
        
        query = f"""
        INSERT INTO analytics_retention_cohorts (
            cohort_week, weeks_since_signup, cohort_size, retained_users, 
            retention_rate, avg_events_per_user, revenue_per_user
        )
        WITH cohorts AS (
            SELECT DATE_TRUNC('week', signup_date)::date as cohort_week, user_key
            FROM dim_users WHERE signup_date >= CURRENT_DATE - INTERVAL '{weeks_back} weeks'
        ),
        cohort_sizes AS (
            SELECT cohort_week, COUNT(*) as cohort_size FROM cohorts GROUP BY cohort_week
        ),
        activity AS (
            SELECT c.cohort_week, c.user_key,
                   ((DATE_TRUNC('week', d.full_date)::date - c.cohort_week) / 7)::int as week_num,
                   COUNT(*) as events, SUM(f.revenue) as revenue
            FROM cohorts c
            JOIN fact_user_events f ON c.user_key = f.user_key
            JOIN dim_dates d ON f.date_key = d.date_key
            GROUP BY c.cohort_week, c.user_key, week_num
        ),
        weekly_retention AS (
            SELECT cohort_week, week_num, COUNT(DISTINCT user_key) as retained,
                   SUM(events) as total_events, SUM(revenue) as total_revenue
            FROM activity WHERE week_num >= 0 AND week_num <= 12
            GROUP BY cohort_week, week_num
        )
        SELECT r.cohort_week, r.week_num, cs.cohort_size, r.retained,
               r.retained::decimal / cs.cohort_size,
               r.total_events::decimal / NULLIF(r.retained, 0),
               r.total_revenue / NULLIF(r.retained, 0)
        FROM weekly_retention r
        JOIN cohort_sizes cs ON r.cohort_week = cs.cohort_week
        ON CONFLICT (cohort_week, weeks_since_signup) DO UPDATE SET
            retained_users = EXCLUDED.retained_users, retention_rate = EXCLUDED.retention_rate
        """
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            conn.commit()
            logger.info("Generated retention cohorts")
    
    def generate_conversion_funnel(self, analysis_date: str = None):
        """Generate conversion funnel analysis."""
        logger.info("Generating conversion funnel...")
        analysis_date = analysis_date or datetime.now().strftime("%Y-%m-%d")
        
        query = """
        INSERT INTO analytics_conversion_funnel (
            analysis_date, funnel_step, step_name, users_count, conversion_rate, overall_conversion_rate
        )
        WITH funnel_events AS (
            SELECT user_key, 
                   CASE et.event_type
                       WHEN 'page_view' THEN 1 WHEN 'signup_completed' THEN 2
                       WHEN 'onboarding_completed' THEN 3 WHEN 'purchase' THEN 4
                   END as step
            FROM fact_user_events f
            JOIN dim_event_types et ON f.event_type_key = et.event_type_key
        ),
        user_max_step AS (
            SELECT user_key, MAX(step) as max_step FROM funnel_events WHERE step IS NOT NULL GROUP BY user_key
        ),
        step_counts AS (
            SELECT step, COUNT(*) as users_count
            FROM (SELECT user_key, generate_series(1, max_step) as step FROM user_max_step) x
            GROUP BY step
        )
        SELECT %s::date, step,
               CASE step WHEN 1 THEN 'Awareness' WHEN 2 THEN 'Signup' 
                         WHEN 3 THEN 'Activation' WHEN 4 THEN 'Purchase' END,
               users_count,
               users_count::decimal / LAG(users_count) OVER (ORDER BY step),
               users_count::decimal / FIRST_VALUE(users_count) OVER (ORDER BY step)
        FROM step_counts
        ON CONFLICT (analysis_date, funnel_step) DO UPDATE SET users_count = EXCLUDED.users_count
        """
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (analysis_date,))
            conn.commit()
            logger.info("Generated conversion funnel")
    
    def get_key_metrics(self) -> Dict[str, Any]:
        """Get summary of key business metrics."""
        query = """
        SELECT 
            (SELECT COUNT(DISTINCT user_key) FROM fact_user_events 
             WHERE date_key = (SELECT MAX(date_key) FROM fact_user_events)) as latest_dau,
            (SELECT COUNT(*) FROM dim_users) as total_users,
            (SELECT SUM(revenue) FROM fact_user_events) as total_revenue,
            (SELECT COUNT(*) FROM fact_user_events) as total_events
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            row = cursor.fetchone()
            return {
                "latest_dau": row[0] or 0,
                "total_users": row[1] or 0,
                "total_revenue": float(row[2] or 0),
                "total_events": row[3] or 0
            }
    
    def run_all(self):
        """Generate all analytics tables."""
        logger.info("Running all analytics generation...")
        self.generate_daily_active_users()
        self.generate_retention_cohorts()
        self.generate_conversion_funnel()
        metrics = self.get_key_metrics()
        logger.info(f"Metrics: DAU={metrics['latest_dau']}, Users={metrics['total_users']}")
        return metrics


def main():
    generator = AnalyticsGenerator()
    metrics = generator.run_all()
    print("\n=== Key Business Metrics ===")
    for k, v in metrics.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
