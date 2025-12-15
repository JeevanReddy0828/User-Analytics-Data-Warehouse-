# User Analytics Data Warehouse

A production-ready data engineering project that builds an analytics data warehouse for user behavior analysis. Demonstrates end-to-end ETL pipeline development, star schema data modeling, automated data quality checks, and business intelligence analytics.

## 🎯 Project Overview

This project simulates a user analytics platform similar to those used by Meta, Google, and other tech companies to:
- Track user engagement and product interactions
- Analyze user acquisition and retention metrics
- Generate insights for product decision-making
- Support A/B testing and experimentation analysis

### Production Results
| Metric | Value |
|--------|-------|
| Users Processed | 10,000 |
| Products | 100 |
| Events Loaded | 500,000 |
| Quality Checks | 18/18 Passed ✅ |
| Daily Active Users | 2,577 |
| Total Revenue | $7,544,494 |

## 🏗️ Architecture

```
Raw Events → ETL Pipeline → Data Warehouse → Analytics Tables → Business Insights
     │              │              │                │
     ▼              ▼              ▼                ▼
  CSV Files    Python ETL     Star Schema    Retention Cohorts
  10K Users    Batch Process  Fact/Dim       DAU/WAU/MAU
  500K Events  Validation     Tables         Funnel Analysis
```

## 📊 Data Model

### Star Schema Design

**Fact Table:**
- `fact_user_events` - 500K+ user interactions (clicks, views, purchases, signups)

**Dimension Tables:**
- `dim_users` - User attributes (signup date, country, platform, segment)
- `dim_products` - Product catalog (category, subcategory, price tier)
- `dim_dates` - Date dimension for time-based analysis
- `dim_event_types` - Event taxonomy and metadata

### Analytics Tables
- `analytics_daily_active_users` - DAU/WAU/MAU metrics with growth trends
- `analytics_retention_cohorts` - Weekly retention by signup cohort
- `analytics_conversion_funnel` - Awareness → Signup → Activation → Purchase

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.10+ |
| Database | PostgreSQL (Neon/Local/Docker) |
| Data Quality | Custom framework (18 automated checks) |
| Testing | Pytest |
| Containerization | Docker, Docker Compose |

## 🚀 Quick Start

### Option 1: Cloud Database (Recommended)

```bash
# Clone and setup
git clone https://github.com/JeevanReddy0828/user-analytics-warehouse.git
cd user-analytics-warehouse

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\Activate

# Install dependencies
pip install psycopg2-binary python-dotenv pydantic pytest

# Configure database (use Neon.tech for free PostgreSQL)
cp .env.example .env
# Edit .env with your database credentials

# Run full pipeline
python src/main.py
```

### Option 2: Docker

```bash
docker-compose up -d
python src/main.py --etl-only
```

## 📁 Project Structure

```
user-analytics-warehouse/
├── src/
│   ├── main.py              # Pipeline orchestration
│   ├── config.py            # Configuration management
│   ├── data_generator.py    # Synthetic data generation
│   ├── extract.py           # Data extraction (batch processing)
│   ├── transform.py         # Data cleaning & transformation
│   ├── load.py              # PostgreSQL bulk loading
│   ├── data_quality.py      # 18 automated quality checks
│   └── analytics.py         # Analytics table generation
├── sql/
│   ├── schema.sql           # Star schema DDL
│   └── analytics_queries.sql # BI queries
├── tests/
│   └── test_transform.py    # Unit tests
├── docs/
│   └── data_dictionary.md   # Data documentation
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## 🧪 Data Quality Framework

18 automated checks across 5 categories:

| Check Type | Count | Description |
|------------|-------|-------------|
| Completeness | 4 | No NULL values in required fields |
| Uniqueness | 3 | Primary key constraints enforced |
| Validity | 5 | Values within expected ranges |
| Consistency | 2 | Referential integrity across tables |
| Row Counts | 4 | Minimum data thresholds met |

## 📈 Sample Analytics Queries

### Daily Active Users Trend
```sql
SELECT event_date, dau, wau, mau, total_revenue 
FROM analytics_daily_active_users 
ORDER BY event_date DESC LIMIT 10;
```

### Retention Cohort Matrix
```sql
SELECT cohort_week, weeks_since_signup, 
       ROUND(retention_rate * 100, 1) as retention_pct
FROM analytics_retention_cohorts 
WHERE weeks_since_signup <= 4
ORDER BY cohort_week DESC, weeks_since_signup;
```

### Conversion Funnel
```sql
SELECT funnel_step, step_name, users_count,
       ROUND(conversion_rate * 100, 2) as conversion_pct
FROM analytics_conversion_funnel 
ORDER BY funnel_step;
```

### Revenue by Category
```sql
SELECT p.category, SUM(f.revenue) as total_revenue,
       COUNT(DISTINCT f.user_key) as unique_buyers
FROM fact_user_events f
JOIN dim_products p ON f.product_key = p.product_key
WHERE f.revenue > 0
GROUP BY p.category
ORDER BY total_revenue DESC;
```

## 📄 License

MIT License

## 👤 Author

**Bala Reddy Arlagadda**
- LinkedIn: [balareddy177](https://www.linkedin.com/in/balareddy177/)
- GitHub: [JeevanReddy0828](https://github.com/JeevanReddy0828)