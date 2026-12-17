"""
DocumentProcessingJob SQLAlchemy Model
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from .base import TimestampMixin, SoftDeleteMixin


class ProcessingStatus(enum.Enum):
    """Processing job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DocumentProcessingJob(TimestampMixin, SoftDeleteMixin):
    """
    Processing job tracking for contract document processing.
    
    Tracks the lifecycle of AI document processing jobs.
    """
    __tablename__ = "document_processing_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # Foreign Keys
    document_id = Column(
        Integer,
        ForeignKey("contract_documents.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        doc="Document being processed"
    )
    
    # Status Tracking
    status = Column(
        String(50),
        nullable=False,
        default=ProcessingStatus.PENDING.value,
        index=True,
        doc="Current processing state"
    )
    
    # Timing Information
    started_at = Column(DateTime, nullable=True, doc="When AI processing began")
    completed_at = Column(DateTime, nullable=True, doc="When processing finished")
    
    # Error Handling
    error_message = Column(Text, nullable=True, doc="Error details if processing failed")
    
    # AI Model Information
    ai_model_used = Column(String(100), nullable=True, doc="Claude model version used")
    
    # Processing Metadata
    processing_metadata = Column(JSON, nullable=True, doc="Detailed processing metrics")
    
    # Business Logic Flags
    requires_human_review = Column(Boolean, default=False, nullable=False, doc="Whether job requires human review")
    is_retry = Column(Boolean, default=False, nullable=False, doc="Whether this is a retry job")
    retry_count = Column(Integer, default=0, nullable=False, doc="Number of retry attempts")
    
    # Relationships
    document = relationship(
        "ContractDocument",
        back_populates="processing_jobs",
        lazy="selectin"
    )
    
    # Contract versions created by this job
    contract_versions = relationship(
        "ContractVersion",
        back_populates="processing_job",
        lazy="selectin"
    )
    
    def __repr__(self):
        return f"<DocumentProcessingJob(id={self.id}, status={self.status}, document_id={self.document_id})>"
    
    def to_dict(self):
        """Convert model to dictionary representation."""
        return {
            "id": self.id,
            "document_id": self.document_id,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error_message": self.error_message,
            "ai_model_used": self.ai_model_used,
            "processing_metadata": self.processing_metadata,
            "requires_human_review": self.requires_human_review,
            "is_retry": self.is_retry,
            "retry_count": self.retry_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "is_deleted": self.is_deleted
        }