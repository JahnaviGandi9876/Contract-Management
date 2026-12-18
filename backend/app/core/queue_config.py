"""
Queue configuration and worker routing rules for distributed task processing.

This module defines worker node routing rules and queue configuration
for load balancing high-volume AI document processing and workflow steps.
"""
import os
import logging
from typing import Dict, List, Any, Optional
from enum import Enum
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)

class WorkerType(str, Enum):
    """Types of worker nodes."""
    AI_PROCESSING = "ai_processing"
    STANDARDIZATION = "standardization"
    NOTIFICATION = "notification"
    REPORTING = "reporting"
    MAINTENANCE = "maintenance"
    ALL_ROUNDER = "all_rounder"  # Can handle multiple task types


class QueuePriority(str, Enum):
    """Queue priority levels."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    BACKGROUND = "background"


@dataclass
class WorkerConfig:
    """Configuration for a worker node."""
    name: str
    host: str
    port: int
    worker_type: WorkerType
    max_concurrency: int
    enabled: bool
    tags: List[str]
    last_heartbeat: Optional[datetime] = None
    load_factor: float = 1.0  # 1.0 = normal load, >1.0 = higher capacity


@dataclass
class QueueConfig:
    """Configuration for a task queue."""
    name: str
    routing_key: str
    priority: QueuePriority
    max_length: int
    default_worker_type: WorkerType
    alert_threshold: int  # Alert if queue length exceeds this


class QueueManager:
    """Manages queue configuration and worker routing."""
    
    def __init__(self):
        self._workers: Dict[str, WorkerConfig] = {}
        self._queues: Dict[str, QueueConfig] = {}
        self._task_routing: Dict[str, str] = {}
        self._worker_affinity: Dict[str, List[str]] = {}
        self._initialize_defaults()
    
    def _initialize_defaults(self):
        """Initialize default queues and routing rules."""
        # Define default queues
        self._queues = {
            "ai_processing": QueueConfig(
                name="ai_processing",
                routing_key="ai.processing",
                priority=QueuePriority.HIGH,
                max_length=1000,
                default_worker_type=WorkerType.AI_PROCESSING,
                alert_threshold=800
            ),
            "document_standardization": QueueConfig(
                name="document_standardization",
                routing_key="doc.standardization",
                priority=QueuePriority.HIGH,
                max_length=500,
                default_worker_type=WorkerType.STANDARDIZATION,
                alert_threshold=400
            ),
            "notification": QueueConfig(
                name="notification",
                routing_key="notification",
                priority=QueuePriority.MEDIUM,
                max_length=2000,
                default_worker_type=WorkerType.NOTIFICATION,
                alert_threshold=1800
            ),
            "reporting": QueueConfig(
                name="reporting",
                routing_key="reporting",
                priority=QueuePriority.LOW,
                max_length=100,
                default_worker_type=WorkerType.REPORTING,
                alert_threshold=80
            ),
            "maintenance": QueueConfig(
                name="maintenance",
                routing_key="maintenance",
                priority=QueuePriority.BACKGROUND,
                max_length=500,
                default_worker_type=WorkerType.MAINTENANCE,
                alert_threshold=450
            )
        }
        
        # Define task routing
        self._task_routing = {
            "process_document": "ai_processing",
            "perform_ai_analysis": "ai_processing",
            "standardize_contract": "document_standardization",
            "send_email_notification": "notification",
            "generate_report": "reporting",
            "backup_database": "maintenance",
            "health_check": "maintenance",
            "cleanup_expired_results": "maintenance"
        }
        
        # Define worker affinity (which workers prefer which queues)
        self._worker_affinity = {
            "worker-ai-1": ["ai_processing", "document_standardization"],
            "worker-ai-2": ["ai_processing", "document_standardization"],
            "worker-notification-1": ["notification"],
            "worker-report-1": ["reporting"],
            "worker-maintenance-1": ["maintenance"],
            "worker-all-1": ["ai_processing", "document_standardization", "notification", "reporting", "maintenance"]
        }
    
    def register_worker(self, worker_config: WorkerConfig) -> bool:
        """Register a new worker node."""
        if worker_config.name in self._workers:
            logger.warning(f"Worker {worker_config.name} already registered")
            return False
        
        self._workers[worker_config.name] = worker_config
        logger.info(f"Registered worker {worker_config.name} ({worker_config.worker_type})")
        return True
    
    def unregister_worker(self, worker_name: str) -> bool:
        """Unregister a worker node."""
        if worker_name not in self._workers:
            logger.warning(f"Worker {worker_name} not found")
            return False
        
        del self._workers[worker_name]
        logger.info(f"Unregistered worker {worker_name}")
        return True
    
    def update_worker_heartbeat(self, worker_name: str) -> bool:
        """Update worker heartbeat timestamp."""
        if worker_name not in self._workers:
            return False
        
        self._workers[worker_name].last_heartbeat = datetime.now()
        return True
    
    def get_available_workers(self, queue_name: str) -> List[WorkerConfig]:
        """Get available workers for a specific queue."""
        workers = []
        for worker in self._workers.values():
            if not worker.enabled:
                continue
            
            # Check if worker is alive (heartbeat within last 60 seconds)
            if worker.last_heartbeat:
                time_since_heartbeat = datetime.now() - worker.last_heartbeat
                if time_since_heartbeat > timedelta(seconds=60):
                    logger.warning(f"Worker {worker.name} heartbeat stale: {time_since_heartbeat}")
                    continue
            
            # Check if worker can handle this queue
            worker_queues = self._worker_affinity.get(worker.name, [])
            if queue_name in worker_queues:
                workers.append(worker)
            elif worker.worker_type == WorkerType.ALL_ROUNDER:
                workers.append(worker)
            elif queue_name in self._queues and worker.worker_type == self._queues[queue_name].default_worker_type:
                workers.append(worker)
        
        # Sort by load factor (lower load factor = more capacity available)
        workers.sort(key=lambda w: w.load_factor)
        return workers
    
    def get_queue_for_task(self, task_name: str) -> Optional[QueueConfig]:
        """Get queue configuration for a specific task."""
        queue_name = self._task_routing.get(task_name)
        if queue_name:
            return self._queues.get(queue_name)
        return None
    
    def get_optimal_worker(self, task_name: str) -> Optional[WorkerConfig]:
        """Get optimal worker for a specific task."""
        queue_config = self.get_queue_for_task(task_name)
        if not queue_config:
            logger.warning(f"No queue configuration found for task {task_name}")
            return None
        
        workers = self.get_available_workers(queue_config.name)
        if not workers:
            logger.warning(f"No available workers for queue {queue_config.name}")
            return None
        
        # Return the worker with lowest load factor
        return workers[0]
    
    def get_queue_statistics(self) -> Dict[str, Any]:
        """Get statistics for all queues."""
        stats = {}
        for queue_name, queue_config in self._queues.items():
            workers = self.get_available_workers(queue_name)
            stats[queue_name] = {
                "queue_name": queue_name,
                "priority": queue_config.priority,
                "max_length": queue_config.max_length,
                "alert_threshold": queue_config.alert_threshold,
                "available_workers": len(workers),
                "default_worker_type": queue_config.default_worker_type
            }
        return stats
    
    def get_worker_statistics(self) -> Dict[str, Any]:
        """Get statistics for all workers."""
        stats = {}
        for worker_name, worker_config in self._workers.items():
            status = "active" if worker_config.enabled else "disabled"
            if worker_config.last_heartbeat:
                time_since_heartbeat = datetime.now() - worker_config.last_heartbeat
                if time_since_heartbeat > timedelta(seconds=60):
                    status = "stale"
            
            stats[worker_name] = {
                "name": worker_name,
                "host": worker_config.host,
                "port": worker_config.port,
                "worker_type": worker_config.worker_type,
                "max_concurrency": worker_config.max_concurrency,
                "status": status,
                "load_factor": worker_config.load_factor,
                "tags": worker_config.tags,
                "last_heartbeat": worker_config.last_heartbeat.isoformat() if worker_config.last_heartbeat else None
            }
        return stats
    
    def auto_scale_workers(self, queue_name: str, current_load: int) -> List[str]:
        """Provide auto-scaling recommendations."""
        recommendations = []
        queue_config = self._queues.get(queue_name)
        
        if not queue_config:
            return recommendations
        
        # Calculate utilization percentage
        utilization = (current_load / queue_config.max_length) * 100
        
        if utilization > 80:
            # High load - recommend scaling up
            recommendations.append(f"Queue {queue_name} at {utilization:.1f}% utilization. Consider adding more {queue_config.default_worker_type} workers.")
        elif utilization < 20:
            # Low load - recommend scaling down
            recommendations.append(f"Queue {queue_name} at {utilization:.1f}% utilization. Consider reducing {queue_config.default_worker_type} workers.")
        
        return recommendations


# Global instance
queue_manager = QueueManager()


def get_worker_routing_info(task_name: str) -> Dict[str, Any]:
    """Get routing information for a task."""
    queue_config = queue_manager.get_queue_for_task(task_name)
    if not queue_config:
        return {
            "error": f"No queue configuration found for task {task_name}",
            "task_name": task_name,
            "queue": None,
            "recommended_worker": None
        }
    
    recommended_worker = queue_manager.get_optimal_worker(task_name)
    
    return {
        "task_name": task_name,
        "queue": {
            "name": queue_config.name,
            "routing_key": queue_config.routing_key,
            "priority": queue_config.priority,
            "max_length": queue_config.max_length,
            "alert_threshold": queue_config.alert_threshold
        },
        "recommended_worker": {
            "name": recommended_worker.name if recommended_worker else None,
            "worker_type": recommended_worker.worker_type if recommended_worker else None,
            "load_factor": recommended_worker.load_factor if recommended_worker else None
        } if recommended_worker else None
    }


def get_all_workers() -> List[Dict[str, Any]]:
    """Get information about all registered workers."""
    stats = queue_manager.get_worker_statistics()
    return [{"worker_name": name, **data} for name, data in stats.items()]


def get_worker_config(worker_name: str) -> Optional[Dict[str, Any]]:
    """Get configuration for a specific worker."""
    stats = queue_manager.get_worker_statistics()
    worker_data = stats.get(worker_name)
    if worker_data:
        return {"worker_name": worker_name, **worker_data}
    return None


def get_queue_priority(queue_name: str) -> Optional[str]:
    """Get priority level for a queue."""
    queue_config = queue_manager._queues.get(queue_name)
    if queue_config:
        return queue_config.priority.value
    return None


def get_auto_scaling_config() -> Dict[str, Any]:
    """Get auto-scaling configuration."""
    scaling_config = {
        "scale_up_threshold": 80,  # Percentage of queue capacity
        "scale_down_threshold": 20,  # Percentage of queue capacity
        "check_interval_seconds": 60,
        "max_workers_per_queue": 10,
        "min_workers_per_queue": 1
    }
    return scaling_config


def get_health_thresholds() -> Dict[str, Any]:
    """Get health monitoring thresholds."""
    thresholds = {
        "heartbeat_timeout_seconds": 60,
        "queue_length_warning": 0.8,  # 80% of max length
        "queue_length_critical": 0.95,  # 95% of max length
        "worker_load_warning": 0.9,  # 90% load factor
        "worker_load_critical": 1.2,  # 120% load factor
        "response_time_warning_ms": 5000,  # 5 seconds
        "response_time_critical_ms": 10000  # 10 seconds
    }
    return thresholds


def get_affinity_workers(queue_name: str) -> List[str]:
    """Get list of workers that have affinity for a specific queue."""
    workers = []
    for worker_name, worker_queues in queue_manager._worker_affinity.items():
        if queue_name in worker_queues:
            workers.append(worker_name)
    return workers


# Initialize with some mock workers for development
def initialize_mock_workers():
    """Initialize mock workers for development and testing."""
    mock_workers = [
        WorkerConfig(
            name="worker-ai-1",
            host="localhost",
            port=5555,
            worker_type=WorkerType.AI_PROCESSING,
            max_concurrency=4,
            enabled=True,
            tags=["ai", "processing", "high-memory"],
            load_factor=0.6
        ),
        WorkerConfig(
            name="worker-ai-2",
            host="localhost",
            port=5556,
            worker_type=WorkerType.AI_PROCESSING,
            max_concurrency=4,
            enabled=True,
            tags=["ai", "processing", "high-memory"],
            load_factor=0.4
        ),
        WorkerConfig(
            name="worker-notification-1",
            host="localhost",
            port=5557,
            worker_type=WorkerType.NOTIFICATION,
            max_concurrency=8,
            enabled=True,
            tags=["notification", "email", "sms"],
            load_factor=0.3
        ),
        WorkerConfig(
            name="worker-report-1",
            host="localhost",
            port=5558,
            worker_type=WorkerType.REPORTING,
            max_concurrency=2,
            enabled=True,
            tags=["reporting", "analytics"],
            load_factor=0.2
        ),
        WorkerConfig(
            name="worker-maintenance-1",
            host="localhost",
            port=5559,
            worker_type=WorkerType.MAINTENANCE,
            max_concurrency=2,
            enabled=True,
            tags=["maintenance", "backup"],
            load_factor=0.1
        ),
        WorkerConfig(
            name="worker-all-1",
            host="localhost",
            port=5560,
            worker_type=WorkerType.ALL_ROUNDER,
            max_concurrency=6,
            enabled=True,
            tags=["general", "fallback"],
            load_factor=0.5
        )
    ]
    
    for worker in mock_workers:
        worker.last_heartbeat = datetime.now()
        queue_manager.register_worker(worker)
    
    logger.info(f"Initialized {len(mock_workers)} mock workers")


# Initialize mock workers on import for development
initialize_mock_workers()


__all__ = [
    'WorkerType', 'QueuePriority', 'WorkerConfig', 'QueueConfig',
    'QueueManager', 'queue_manager', 'get_worker_routing_info',
    'get_all_workers', 'get_worker_config', 'get_queue_priority',
    'get_auto_scaling_config', 'get_health_thresholds', 'get_affinity_workers'
]