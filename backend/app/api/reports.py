# Reporting API endpoints

from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
import io

from ..services.analytics_service import get_analytics_service
from ..schemas.analytics import ReportRequest
from ..core.auth import get_current_user, require_role
from ..schemas.user import UserRole

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/export/contracts.csv")
@require_role([UserRole.ADMIN, UserRole.MANAGER, UserRole.USER])
def export_contracts_csv(
    brand: Optional[str] = Query(None, description="Filter by brand"),
    status: Optional[str] = Query(None, description="Filter by status"),
    date_from: Optional[date] = Query(None, description="Filter by start date"),
    date_to: Optional[date] = Query(None, description="Filter by end date"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Export contracts to CSV format.
    
    Returns a CSV file containing contract data based on specified filters.
    """
    csv_content = analytics_service.generate_csv_report(
        "contracts",
        {
            "brand": brand,
            "status": status,
            "date_from": date_from,
            "date_to": date_to
        }
    )
    
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=contracts_export.csv"
        }
    )


@router.get("/export/processing-jobs.csv")
@require_role([UserRole.ADMIN, UserRole.MANAGER])
def export_processing_jobs_csv(
    status: Optional[str] = Query(None, description="Filter by status"),
    date_from: Optional[date] = Query(None, description="Filter by start date"),
    date_to: Optional[date] = Query(None, description="Filter by end date"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Export processing jobs to CSV format.
    
    Returns a CSV file containing processing job data based on specified filters.
    """
    csv_content = analytics_service.generate_csv_report(
        "processing_jobs",
        {
            "status": status,
            "date_from": date_from,
            "date_to": date_to
        }
    )
    
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=processing_jobs_export.csv"
        }
    )


@router.get("/export/checklists.csv")
@require_role([UserRole.ADMIN, UserRole.MANAGER, UserRole.USER])
def export_checklists_csv(
    completed: Optional[str] = Query(None, description="Filter by completion status (true/false)"),
    brand: Optional[str] = Query(None, description="Filter by brand"),
    date_from: Optional[date] = Query(None, description="Filter by start date"),
    date_to: Optional[date] = Query(None, description="Filter by end date"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Export checklist items to CSV format.
    
    Returns a CSV file containing checklist item data based on specified filters.
    """
    csv_content = analytics_service.generate_csv_report(
        "checklists",
        {
            "completed": completed,
            "brand": brand,
            "date_from": date_from,
            "date_to": date_to
        }
    )
    
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=checklists_export.csv"
        }
    )


@router.get("/summary.pdf")
@require_role([UserRole.ADMIN, UserRole.MANAGER])
def export_summary_pdf(
    brand: Optional[str] = Query(None, description="Filter by brand"),
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Export dashboard summary to PDF format.
    
    Returns a PDF file containing summary metrics.
    """
    pdf_content = analytics_service.generate_pdf_report(
        "summary",
        {"brand": brand}
    )
    
    return Response(
        content=pdf_content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=dashboard_summary.pdf"
        }
    )


@router.post("/custom")
@require_role([UserRole.ADMIN, UserRole.MANAGER])
def generate_custom_report(
    report_request: ReportRequest,
    current_user = Depends(get_current_user),
    analytics_service = Depends(get_analytics_service)
):
    """
    Generate a custom report based on user-specified parameters.
    
    This is a more flexible endpoint that accepts a full ReportRequest object.
    """
    if report_request.format == "csv":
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
        
        return StreamingResponse(
            io.StringIO(csv_content),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={report_request.report_type}_export.csv"
            }
        )
    
    elif report_request.format == "pdf":
        pdf_content = analytics_service.generate_pdf_report(
            report_request.report_type,
            {
                "brand": report_request.brand,
                "status": report_request.status,
                "date_from": report_request.date_from,
                "date_to": report_request.date_to,
                "completed": report_request.completed
            }
        )
        
        return Response(
            content=pdf_content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={report_request.report_type}_report.pdf"
            }
        )
    
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {report_request.format}. Supported formats: pdf, csv"
        )
