# Analytics Service for Dashboard and Reporting
# Implements contract processing metrics aggregation

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_

from ..models.contract import Contract, ContractProcessingJob, ContractVersion, ChecklistItem
from ..models.user import User
from ..core.database import get_db


class AnalyticsService:
    """Service for aggregating contract processing metrics and generating reports."""
    
    def __init__(self, db_session: Session):
        self.db = db_session
    
    def get_dashboard_summary(self, brand_filter: Optional[str] = None) -> Dict:
        """
        Get overall dashboard summary metrics.
        Returns:
            Dict: Summary metrics including total contracts, success rates, and processing times.
        """
        query = self.db.query(Contract)
        
        if brand_filter:
            query = query.filter(Contract.brand == brand_filter)
        
        # Total contracts
        total_contracts = query.count()
        
        # Contracts by status
        status_counts = self.db.query(
            Contract.status, func.count(Contract.id)
        ).group_by(Contract.status).all()
        
        status_summary = {status: count for status, count in status_counts}
        
        # Processing success rate
        successful_jobs = self.db.query(ContractProcessingJob).filter(
            ContractProcessingJob.status == "completed"
        ).count()
        
        total_jobs = self.db.query(ContractProcessingJob).count()
        success_rate = (successful_jobs / total_jobs * 100) if total_jobs > 0 else 0
        
        # Average processing time (in seconds)
        avg_processing_time = self.db.query(
            func.avg(
                func.extract('epoch', ContractProcessingJob.completed_at - ContractProcessingJob.created_at)
            )
        ).filter(
            ContractProcessingJob.status == "completed",
            ContractProcessingJob.completed_at.isnot(None)
        ).scalar() or 0
        
        # Recent activity (last 7 days)
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        recent_activity = self.db.query(Contract).filter(
            Contract.created_at >= seven_days_ago
        ).count()
        
        return {
            "total_contracts": total_contracts,
            "status_summary": status_summary,
            "success_rate": round(success_rate, 2),
            "avg_processing_time_seconds": round(avg_processing_time, 2),
            "recent_activity_7d": recent_activity,
            "processing_jobs": {
                "total": total_jobs,
                "completed": successful_jobs,
                "failed": total_jobs - successful_jobs
            }
        }
    
    def get_time_series_metrics(self, days: int = 30) -> List[Dict]:
        """
        Get time series metrics for processing volume and success rates.
        Args:
            days: Number of days to look back
        Returns:
            List[Dict]: Daily metrics
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        # Get daily contract creation counts
        daily_counts = self.db.query(
            func.date(Contract.created_at).label('date'),
            func.count(Contract.id).label('count'),
            Contract.status
        ).filter(
            Contract.created_at >= start_date
        ).group_by(
            func.date(Contract.created_at), Contract.status
        ).all()
        
        # Get daily processing job success rates
        daily_jobs = self.db.query(
            func.date(ContractProcessingJob.created_at).label('date'),
            func.count(ContractProcessingJob.id).label('total'),
            func.sum(
                func.case([(ContractProcessingJob.status == 'completed', 1)], else_=0)
            ).label('completed'),
            func.sum(
                func.case([(ContractProcessingJob.status == 'failed', 1)], else_=0)
            ).label('failed')
        ).filter(
            ContractProcessingJob.created_at >= start_date
        ).group_by(func.date(ContractProcessingJob.created_at)).all()
        
        # Transform to date-keyed dictionaries
        date_metrics = {}
        
        # Initialize all dates in range
        for i in range(days):
            date = (datetime.utcnow() - timedelta(days=i)).date()
            date_str = date.isoformat()
            date_metrics[date_str] = {
                'date': date_str,
                'contracts_created': 0,
                'contracts_by_status': {},
                'processing_jobs': {
                    'total': 0,
                    'completed': 0,
                    'failed': 0,
                    'success_rate': 0
                }
            }
        
        # Fill with contract data
        for date, count, status in daily_counts:
            date_str = date.isoformat() if isinstance(date, datetime) else str(date)
            if date_str in date_metrics:
                date_metrics[date_str]['contracts_created'] += count
                date_metrics[date_str]['contracts_by_status'][status] = (
                    date_metrics[date_str]['contracts_by_status'].get(status, 0) + count
                )
        
        # Fill with processing job data
        for date, total, completed, failed in daily_jobs:
            date_str = date.isoformat() if isinstance(date, datetime) else str(date)
            if date_str in date_metrics:
                date_metrics[date_str]['processing_jobs'] = {
                    'total': total or 0,
                    'completed': completed or 0,
                    'failed': failed or 0,
                    'success_rate': round((completed / total * 100) if total > 0 else 0, 2)
                }
        
        # Convert to sorted list
        result = sorted(
            list(date_metrics.values()),
            key=lambda x: x['date'],
            reverse=True
        )
        
        return result
    
    def get_brand_comparison(self) -> List[Dict]:
        """
        Get metrics comparison across different brands.
        Returns:
            List[Dict]: Comparison metrics per brand
        """
        brand_metrics = []
        
        # Get all unique brands
        brands = self.db.query(Contract.brand).distinct().all()
        
        for (brand,) in brands:
            if not brand:
                continue
                
            # Contracts by brand
            contracts_query = self.db.query(Contract).filter(Contract.brand == brand)
            total_contracts = contracts_query.count()
            
            # Processing jobs by brand
            jobs_query = self.db.query(ContractProcessingJob).join(Contract).filter(
                Contract.brand == brand
            )
            total_jobs = jobs_query.count()
            completed_jobs = jobs_query.filter(
                ContractProcessingJob.status == "completed"
            ).count()
            
            # Average processing time by brand
            avg_time = self.db.query(
                func.avg(
                    func.extract('epoch', ContractProcessingJob.completed_at - ContractProcessingJob.created_at)
                )
            ).join(Contract).filter(
                Contract.brand == brand,
                ContractProcessingJob.status == "completed",
                ContractProcessingJob.completed_at.isnot(None)
            ).scalar() or 0
            
            # Checklists by brand
            checklist_items = self.db.query(ChecklistItem).join(
                ContractVersion
            ).join(Contract).filter(
                Contract.brand == brand
            )
            
            total_checklist_items = checklist_items.count()
            completed_checklist_items = checklist_items.filter(
                ChecklistItem.completed == True
            ).count()
            
            brand_metrics.append({
                "brand": brand,
                "total_contracts": total_contracts,
                "processing_jobs": {
                    "total": total_jobs,
                    "completed": completed_jobs,
                    "success_rate": round((completed_jobs / total_jobs * 100) if total_jobs > 0 else 0, 2)
                },
                "avg_processing_time_seconds": round(avg_time, 2),
                "checklist_completion_rate": round(
                    (completed_checklist_items / total_checklist_items * 100) if total_checklist_items > 0 else 0, 2
                )
            })
        
        return brand_metrics
    
    def generate_pdf_report(self, report_type: str, filters: Dict) -> bytes:
        """
        Generate PDF report based on specified filters.
        Args:
            report_type: Type of report (summary, detailed, comparison)
            filters: Filter criteria
        Returns:
            bytes: PDF content
        """
        # This is a placeholder implementation
        # In production, integrate with a PDF generation library like ReportLab
        import json
        
        report_data = {
            "report_type": report_type,
            "filters": filters,
            "generated_at": datetime.utcnow().isoformat(),
            "summary": self.get_dashboard_summary(filters.get("brand")),
            "message": "PDF report generation would be implemented with ReportLab"
        }
        
        # Return JSON as placeholder for PDF
        return json.dumps(report_data, indent=2).encode('utf-8')
    
    def generate_csv_report(self, report_type: str, filters: Dict) -> str:
        """
        Generate CSV report based on specified filters.
        Args:
            report_type: Type of report (contracts, processing_jobs, checklists)
            filters: Filter criteria
        Returns:
            str: CSV content
        """
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        if report_type == "contracts":
            # CSV of contracts
            writer.writerow(["ID", "Brand", "Status", "Created At", "Supplier Name", "Total Value"])
            
            query = self.db.query(Contract)
            if filters.get("brand"):
                query = query.filter(Contract.brand == filters["brand"])
            if filters.get("status"):
                query = query.filter(Contract.status == filters["status"])
            
            for contract in query.limit(1000):  # Limit for safety
                writer.writerow([
                    contract.id,
                    contract.brand or "",
                    contract.status or "",
                    contract.created_at.isoformat() if contract.created_at else "",
                    contract.supplier_name or "",
                    str(contract.total_value) if contract.total_value else ""
                ])
                
        elif report_type == "processing_jobs":
            # CSV of processing jobs
            writer.writerow(["Job ID", "Contract ID", "Status", "Created At", "Completed At", "Processing Time (s)"])
            
            query = self.db.query(ContractProcessingJob)
            if filters.get("status"):
                query = query.filter(ContractProcessingJob.status == filters["status"])
            
            for job in query.limit(1000):
                processing_time = 0
                if job.created_at and job.completed_at:
                    processing_time = (job.completed_at - job.created_at).total_seconds()
                
                writer.writerow([
                    job.id,
                    job.contract_id,
                    job.status,
                    job.created_at.isoformat() if job.created_at else "",
                    job.completed_at.isoformat() if job.completed_at else "",
                    str(round(processing_time, 2)) if processing_time else ""
                ])
                
        elif report_type == "checklists":
            # CSV of checklist items
            writer.writerow(["Item ID", "Contract ID", "Title", "Completed", "Assignee", "Due Date", "Completed At"])
            
            query = self.db.query(ChecklistItem).join(ContractVersion).join(Contract)
            if filters.get("completed"):
                query = query.filter(ChecklistItem.completed == (filters["completed"] == "true"))
            
            for item in query.limit(1000):
                writer.writerow([
                    item.id,
                    item.version.contract_id if item.version else "",
                    item.title or "",
                    str(item.completed),
                    item.assignee_id or "",
                    item.due_date.isoformat() if item.due_date else "",
                    item.completed_at.isoformat() if item.completed_at else ""
                ])
        
        return output.getvalue()


def get_analytics_service():
    """Dependency injection for analytics service."""
    db = next(get_db())
    return AnalyticsService(db)