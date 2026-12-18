# Analytics API schemas

from datetime import date
from typing import Dict, List, Optional
from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    """Response schema for dashboard summary endpoint."""
    total_contracts: int
    status_summary: Dict[str, int]
    success_rate: float
    avg_processing_time_seconds: float
    recent_activity_7d: int
    processing_jobs: Dict[str, int]
    
    class Config:
        orm_mode = True


class TimeSeriesPoint(BaseModel):
    """Single point in time series data."""
    date: str
    contracts_created: int
    contracts_by_status: Dict[str, int]
    processing_jobs: Dict[str, int]
    
    class Config:
        orm_mode = True


class TimeSeriesResponse(BaseModel):
    """Response schema for time series metrics."""
    days: int
    data: List[TimeSeriesPoint]
    
    class Config:
        orm_mode = True


class BrandComparisonItem(BaseModel):
    """Metrics for a single brand."""
    brand: str
    total_contracts: int
    processing_jobs: Dict[str, float]
    avg_processing_time_seconds: float
    checklist_completion_rate: float
    
    class Config:
        orm_mode = True


class BrandComparisonResponse(BaseModel):
    """Response schema for brand comparison."""
    brands: List[BrandComparisonItem]
    
    class Config:
        orm_mode = True


class ReportRequest(BaseModel):
    """Request schema for report generation."""
    report_type: str  # "summary", "detailed", "comparison", "contracts", "processing_jobs", "checklists"
    format: str  # "pdf", "csv"
    brand: Optional[str] = None
    status: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    completed: Optional[str] = None  # For checklist reports
    
    class Config:
        orm_mode = True


class ReportResponse(BaseModel):
    """Response schema for report generation."""
    report_id: str
    report_type: str
    format: str
    download_url: Optional[str] = None
    generated_at: str
    filters: Dict
    message: str
    
    class Config:
        orm_mode = True


class UserActivityMetrics(BaseModel):
    """Metrics for user activity."""
    user_id: str
    username: str
    contracts_reviewed: int
    checklists_completed: int
    avg_review_time_seconds: Optional[float] = None
    last_active: str
    
    class Config:
        orm_mode = True


class UserActivityResponse(BaseModel):
    """Response schema for user activity metrics."""
    period_days: int
    users: List[UserActivityMetrics]
    total_users_active: int
    
    class Config:
        orm_mode = True