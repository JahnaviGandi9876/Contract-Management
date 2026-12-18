# Analytics API endpoints for dashboard metrics

from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt

from ..services.analytics_service import get_analytics_service
from ..schemas.analytics import (
    DashboardSummaryResponse,
    TimeSeriesResponse,
    BrandComparisonResponse,
    ReportRequest,
    ReportResponse
)
from ..core.auth import get_current_user, require_role
from ..schemas.user import UserRole

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
security = HTTPBearer()


@router.get("/dashboard-summary", response_model=DashboardSummaryResponse)
@require_role([UserRole.ADMIN, UserRole.MANAGER, UserRole.USER])
async def get_dashboard_summary(
    brand_filter: Optional[str] = Query(None, description="Filter by brand"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Get overall dashboard summary metrics.
    
    Returns summary statistics including total contracts, success rates,
    processing times, and recent activity.
    """
    summary = analytics_service.get_dashboard_summary(brand_filter)
    return summary


@router.get("/time-series", response_model=TimeSeriesResponse)
@require_role([UserRole.ADMIN, UserRole.MANAGER, UserRole.USER])
async def get_time_series_metrics(
    days: int = Query(default=30, ge=1, le=365, description="Number of days to look back"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Get time series metrics for contract processing volume and success rates.
    
    Returns daily metrics for the specified period.
    """
    data = analytics_service.get_time_series_metrics(days)
    return {"days": days, "data": data}


@router.get("/brand-comparison", response_model=BrandComparisonResponse)
@require_role([UserRole.ADMIN, UserRole.MANAGER])
async def get_brand_comparison(
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Get metrics comparison across different brands.
    
    Returns processing metrics, success rates, and checklist completion rates by brand.
    """
    brands = analytics_service.get_brand_comparison()
    return {"brands": brands}


@router.get("/user-activity")
@require_role([UserRole.ADMIN])
async def get_user_activity(
    days: int = Query(default=30, ge=1, le=365, description="Number of days to look back"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Get user activity metrics.
    
    Returns metrics on user engagement, contracts reviewed, and checklist completion.
    Only accessible by administrators.
    """
    # This endpoint would be implemented when user activity tracking is available
    raise HTTPException(
        status_code=501,
        detail="User activity tracking not yet implemented"
    )


@router.post("/generate-report", response_model=ReportResponse)
@require_role([UserRole.ADMIN, UserRole.MANAGER])
async def generate_report(
    report_request: ReportRequest,
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Generate a PDF or CSV report based on specified filters.
    
    Supported report types:
    - summary: Overall system summary
    - detailed: Detailed metrics breakdown
    - comparison: Brand comparison report
    - contracts: Contract listing
    - processing_jobs: Processing job listing
    - checklists: Checklist item listing
    """
    import uuid
    
    if report_request.format == "pdf":
        report_content = analytics_service.generate_pdf_report(
            report_request.report_type,
            {
                "brand": report_request.brand,
                "status": report_request.status,
                "date_from": report_request.date_from,
                "date_to": report_request.date_to,
                "completed": report_request.completed
            }
        )
        report_id = str(uuid.uuid4())
        
        # In production, store the report and return a download URL
        # For now, return a placeholder response
        return {
            "report_id": report_id,
            "report_type": report_request.report_type,
            "format": report_request.format,
            "download_url": f"/api/reports/{report_id}/download",
            "generated_at": date.today().isoformat(),
            "filters": {
                "brand": report_request.brand,
                "status": report_request.status,
                "date_from": report_request.date_from,
                "date_to": report_request.date_to,
                "completed": report_request.completed
            },
            "message": f"Report generated successfully. ID: {report_id}"
        }
    
    elif report_request.format == "csv":
        csv_content = analytics_service.generate_csv_report(
            report_request.report_type,
            {
                "brand": report_request.brand,
                "status": report_request.status,
                "date_from": report_request.date_from,
                "date_to": report_request.date_to,
                "completed": report_request.completed
            }
        )
        report_id = str(uuid.uuid4())
        
        # Store CSV content (in production)
        return {
            "report_id": report_id,
            "report_type": report_request.report_type,
            "format": report_request.format,
            "download_url": f"/api/reports/{report_id}/download",
            "generated_at": date.today().isoformat(),
            "filters": {
                "brand": report_request.brand,
                "status": report_request.status,
                "date_from": report_request.date_from,
                "date_to": report_request.date_to,
                "completed": report_request.completed
            },
            "message": f"CSV report generated successfully. ID: {report_id}"
        }
    
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {report_request.format}. Supported formats: pdf, csv"
        )


@router.get("/reports/{report_id}/download")
@require_role([UserRole.ADMIN, UserRole.MANAGER, UserRole.USER])
async def download_report(
    report_id: str,
    format: str = Query("csv", description="Report format"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Download a previously generated report.
    
    In a production system, this would retrieve the stored report content.
    For now, returns a placeholder.
    """
    raise HTTPException(
        status_code=501,
        detail="Report storage and retrieval not yet implemented"
    )
