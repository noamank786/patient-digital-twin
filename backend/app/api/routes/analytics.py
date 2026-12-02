"""FastAPI router – analytics and dashboard."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.schemas import (
    DashboardStats, AdmissionMonthly, ConditionFrequency,
    QueryPerformance, ImportBatchOut,
    MaterializedDashboardStats, AuditLogOut,
)

router = APIRouter(tags=["Analytics"])


@router.get("/dashboard/stats", response_model=DashboardStats)
def dashboard_stats(db: Session = Depends(get_db)):
    repo = AnalyticsRepository(db)
    return repo.get_dashboard_stats()


@router.get("/analytics/admissions", response_model=list[AdmissionMonthly])
def admissions_monthly(db: Session = Depends(get_db)):
    repo = AnalyticsRepository(db)
    return repo.get_monthly_admissions()


@router.get("/analytics/conditions", response_model=list[ConditionFrequency])
def condition_frequency(db: Session = Depends(get_db)):
    repo = AnalyticsRepository(db)
    return repo.get_condition_frequency()


@router.get("/analytics/query-performance", response_model=list[QueryPerformance])
def query_performance(db: Session = Depends(get_db)):
    repo = AnalyticsRepository(db)
    return repo.get_query_performance()


@router.get("/import/history", response_model=list[ImportBatchOut])
def import_history(db: Session = Depends(get_db)):
    repo = AnalyticsRepository(db)
    batches = repo.get_import_history()
    return [ImportBatchOut.model_validate(b) for b in batches]


@router.get("/analytics/materialized-dashboard", response_model=MaterializedDashboardStats)
def materialized_dashboard(db: Session = Depends(get_db)):
    """Read cached dashboard aggregates from the read-only materialized view."""
    repo = AnalyticsRepository(db)
    return repo.get_materialized_dashboard_stats()


@router.post("/analytics/refresh-materialized-view", response_model=MaterializedDashboardStats)
def refresh_materialized_dashboard(db: Session = Depends(get_db)):
    """Refresh mv_dashboard_analytics using PostgreSQL refresh_dashboard_analytics()."""
    repo = AnalyticsRepository(db)
    return repo.refresh_materialized_dashboard()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    entity_type: Optional[str] = Query(None, description="Filter by entity type (import_batch, patient, encounter, materialized_view)"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    repo = AnalyticsRepository(db)
    logs = repo.get_audit_logs(entity_type=entity_type, limit=limit)
    return [AuditLogOut.model_validate(log) for log in logs]
