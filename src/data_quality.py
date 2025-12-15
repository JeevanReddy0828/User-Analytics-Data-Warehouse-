"""
Data Quality module for User Analytics Data Warehouse.
Implements comprehensive data quality checks and validation.
"""

from typing import List, Dict, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import logging
import psycopg2

from config import db_config, pipeline_config

logging.basicConfig(level=pipeline_config.log_level)
logger = logging.getLogger(__name__)


class CheckSeverity(Enum):
    """Severity levels for data quality checks."""
    CRITICAL = "critical"  # Pipeline should stop
    WARNING = "warning"    # Log warning, continue
    INFO = "info"          # Informational only


class CheckStatus(Enum):
    """Status of a data quality check."""
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class CheckResult:
    """Result of a single data quality check."""
    check_name: str
    check_type: str
    table_name: str
    severity: CheckSeverity
    status: CheckStatus
    expected_value: Any
    actual_value: Any
    message: str
    execution_time: float
    timestamp: datetime = field(default_factory=datetime.now)
    
    @property
    def passed(self) -> bool:
        return self.status == CheckStatus.PASSED


@dataclass 
class QualityReport:
    """Overall data quality report."""
    run_id: str
    start_time: datetime
    end_time: datetime
    checks_passed: int
    checks_failed: int
    checks_skipped: int
    critical_failures: int
    results: List[CheckResult]
    
    @property
    def success(self) -> bool:
        return self.critical_failures == 0
    
    @property
    def pass_rate(self) -> float:
        total = self.checks_passed + self.checks_failed
        return (self.checks_passed / total * 100) if total > 0 else 0
    
    def summary(self) -> str:
        return (
            f"Data Quality Report ({self.run_id})\n"
            f"{'='*50}\n"
            f"Duration: {(self.end_time - self.start_time).total_seconds():.2f}s\n"
            f"Passed: {self.checks_passed}\n"
            f"Failed: {self.checks_failed}\n"
            f"Skipped: {self.checks_skipped}\n"
            f"Critical Failures: {self.critical_failures}\n"
            f"Pass Rate: {self.pass_rate:.1f}%\n"
            f"Status: {'SUCCESS' if self.success else 'FAILED'}\n"
        )


class DataQualityChecker:
    """Run data quality checks on the data warehouse."""
    
    def __init__(self):
        self.results: List[CheckResult] = []
    
    def _get_connection(self):
        return psycopg2.connect(**db_config.connection_dict)
    
    def _execute_check(
        self,
        check_name: str,
        check_type: str,
        table_name: str,
        severity: CheckSeverity,
        query: str,
        expected: Any,
        comparator: Callable[[Any, Any], bool],
        message_template: str
    ) -> CheckResult:
        """Execute a single data quality check."""
        start_time = datetime.now()
        
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query)
                actual = cursor.fetchone()[0]
                
                passed = comparator(actual, expected)
                status = CheckStatus.PASSED if passed else CheckStatus.FAILED
                message = message_template.format(expected=expected, actual=actual)
                
        except Exception as e:
            actual = None
            status = CheckStatus.FAILED
            message = f"Check execution failed: {str(e)}"
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        result = CheckResult(
            check_name=check_name,
            check_type=check_type,
            table_name=table_name,
            severity=severity,
            status=status,
            expected_value=expected,
            actual_value=actual,
            message=message,
            execution_time=execution_time
        )
        
        self.results.append(result)
        
        log_level = logging.INFO if result.passed else logging.WARNING
        logger.log(log_level, f"[{status.value.upper()}] {check_name}: {message}")
        
        return result
    
    # Completeness Checks
    def check_not_null(
        self, 
        table_name: str, 
        column_name: str,
        severity: CheckSeverity = CheckSeverity.WARNING
    ) -> CheckResult:
        """Check that a column has no NULL values."""
        query = f"SELECT COUNT(*) FROM {table_name} WHERE {column_name} IS NULL"
        
        return self._execute_check(
            check_name=f"not_null_{table_name}_{column_name}",
            check_type="completeness",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=0,
            comparator=lambda actual, expected: actual == expected,
            message_template=f"NULL count in {column_name}: {{actual}} (expected: {{expected}})"
        )
    
    def check_row_count(
        self,
        table_name: str,
        min_count: int,
        severity: CheckSeverity = CheckSeverity.CRITICAL
    ) -> CheckResult:
        """Check that a table has at least min_count rows."""
        query = f"SELECT COUNT(*) FROM {table_name}"
        
        return self._execute_check(
            check_name=f"row_count_{table_name}",
            check_type="completeness",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=min_count,
            comparator=lambda actual, expected: actual >= expected,
            message_template=f"Row count: {{actual}} (minimum: {{expected}})"
        )
    
    # Uniqueness Checks
    def check_unique(
        self,
        table_name: str,
        column_name: str,
        severity: CheckSeverity = CheckSeverity.CRITICAL
    ) -> CheckResult:
        """Check that a column has unique values."""
        query = f"""
            SELECT COUNT(*) - COUNT(DISTINCT {column_name}) 
            FROM {table_name}
        """
        
        return self._execute_check(
            check_name=f"unique_{table_name}_{column_name}",
            check_type="uniqueness",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=0,
            comparator=lambda actual, expected: actual == expected,
            message_template=f"Duplicate count in {column_name}: {{actual}}"
        )
    
    # Validity Checks
    def check_value_in_set(
        self,
        table_name: str,
        column_name: str,
        valid_values: List[Any],
        severity: CheckSeverity = CheckSeverity.WARNING
    ) -> CheckResult:
        """Check that column values are within a valid set."""
        values_str = ", ".join([f"'{v}'" for v in valid_values])
        query = f"""
            SELECT COUNT(*) FROM {table_name} 
            WHERE {column_name} IS NOT NULL 
            AND {column_name} NOT IN ({values_str})
        """
        
        return self._execute_check(
            check_name=f"valid_values_{table_name}_{column_name}",
            check_type="validity",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=0,
            comparator=lambda actual, expected: actual == expected,
            message_template=f"Invalid values count: {{actual}}"
        )
    
    def check_range(
        self,
        table_name: str,
        column_name: str,
        min_value: float = None,
        max_value: float = None,
        severity: CheckSeverity = CheckSeverity.WARNING
    ) -> CheckResult:
        """Check that numeric values are within a range."""
        conditions = []
        if min_value is not None:
            conditions.append(f"{column_name} < {min_value}")
        if max_value is not None:
            conditions.append(f"{column_name} > {max_value}")
        
        where_clause = " OR ".join(conditions) if conditions else "FALSE"
        query = f"SELECT COUNT(*) FROM {table_name} WHERE {where_clause}"
        
        return self._execute_check(
            check_name=f"range_{table_name}_{column_name}",
            check_type="validity",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=0,
            comparator=lambda actual, expected: actual == expected,
            message_template=f"Out of range values: {{actual}}"
        )
    
    # Consistency Checks
    def check_referential_integrity(
        self,
        child_table: str,
        child_column: str,
        parent_table: str,
        parent_column: str,
        severity: CheckSeverity = CheckSeverity.CRITICAL
    ) -> CheckResult:
        """Check referential integrity between tables."""
        query = f"""
            SELECT COUNT(*) FROM {child_table} c
            LEFT JOIN {parent_table} p ON c.{child_column} = p.{parent_column}
            WHERE c.{child_column} IS NOT NULL AND p.{parent_column} IS NULL
        """
        
        return self._execute_check(
            check_name=f"ref_integrity_{child_table}_{child_column}",
            check_type="consistency",
            table_name=child_table,
            severity=severity,
            query=query,
            expected=0,
            comparator=lambda actual, expected: actual == expected,
            message_template=f"Orphaned records: {{actual}}"
        )
    
    # Timeliness Checks
    def check_freshness(
        self,
        table_name: str,
        timestamp_column: str,
        max_age_hours: int = 24,
        severity: CheckSeverity = CheckSeverity.WARNING
    ) -> CheckResult:
        """Check that data is fresh (recent updates)."""
        query = f"""
            SELECT EXTRACT(EPOCH FROM (NOW() - MAX({timestamp_column}))) / 3600
            FROM {table_name}
        """
        
        return self._execute_check(
            check_name=f"freshness_{table_name}",
            check_type="timeliness",
            table_name=table_name,
            severity=severity,
            query=query,
            expected=max_age_hours,
            comparator=lambda actual, expected: actual is not None and actual <= expected,
            message_template=f"Data age: {{actual:.1f}} hours (max: {{expected}})"
        )
    
    def run_all_checks(self) -> QualityReport:
        """Run all data quality checks and generate report."""
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        start_time = datetime.now()
        self.results = []
        
        logger.info(f"Starting data quality checks (run_id: {run_id})")
        
        # Completeness checks
        self.check_row_count("dim_users", 1)
        self.check_row_count("dim_products", 1)
        self.check_row_count("dim_dates", 1)
        self.check_row_count("fact_user_events", 1)
        
        self.check_not_null("dim_users", "user_id", CheckSeverity.CRITICAL)
        self.check_not_null("dim_users", "signup_date", CheckSeverity.CRITICAL)
        self.check_not_null("fact_user_events", "user_key", CheckSeverity.CRITICAL)
        self.check_not_null("fact_user_events", "event_timestamp", CheckSeverity.CRITICAL)
        
        # Uniqueness checks
        self.check_unique("dim_users", "user_id")
        self.check_unique("dim_products", "product_id")
        self.check_unique("dim_dates", "date_key")
        
        # Validity checks
        self.check_value_in_set("dim_users", "platform", ["web", "ios", "android"])
        self.check_value_in_set("dim_users", "user_segment", 
                                ["new", "active", "established", "mature", "power", "dormant", "churned"])
        self.check_range("dim_products", "price", min_value=0)
        self.check_range("fact_user_events", "revenue", min_value=0)
        self.check_range("fact_user_events", "duration_seconds", min_value=0)
        
        # Consistency checks
        self.check_referential_integrity("fact_user_events", "user_key", "dim_users", "user_key")
        self.check_referential_integrity("fact_user_events", "date_key", "dim_dates", "date_key")
        
        # Generate report
        end_time = datetime.now()
        
        passed = sum(1 for r in self.results if r.status == CheckStatus.PASSED)
        failed = sum(1 for r in self.results if r.status == CheckStatus.FAILED)
        skipped = sum(1 for r in self.results if r.status == CheckStatus.SKIPPED)
        critical = sum(1 for r in self.results 
                      if r.status == CheckStatus.FAILED and r.severity == CheckSeverity.CRITICAL)
        
        report = QualityReport(
            run_id=run_id,
            start_time=start_time,
            end_time=end_time,
            checks_passed=passed,
            checks_failed=failed,
            checks_skipped=skipped,
            critical_failures=critical,
            results=self.results
        )
        
        logger.info(report.summary())
        return report


def main():
    """Run data quality checks."""
    checker = DataQualityChecker()
    report = checker.run_all_checks()
    
    print(report.summary())
    
    if not report.success:
        print("\nFailed Checks:")
        for result in report.results:
            if not result.passed:
                print(f"  - [{result.severity.value}] {result.check_name}: {result.message}")
        exit(1)


if __name__ == "__main__":
    main()
