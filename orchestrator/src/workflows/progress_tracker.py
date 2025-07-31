"""
Progress tracking and monitoring system for Phase 3.1.

This system provides comprehensive tracking and monitoring capabilities
for the hierarchical orchestration system.
"""

from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path

from pydantic import BaseModel, Field
from loguru import logger

from .hierarchical_orchestrator import (
    TaskStatus, TaskPriority, HierarchicalTask, 
    SubOrchestrator, ProjectState
)
from .sub_orchestrators import SubOrchestratorResult

class MonitoringLevel(Enum):
    """Levels of monitoring detail"""
    BASIC = "basic"
    DETAILED = "detailed"
    VERBOSE = "verbose"

class AlertSeverity(Enum):
    """Severity levels for alerts"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class ProgressAlert:
    """Alert for progress monitoring"""
    id: str
    severity: AlertSeverity
    message: str
    task_id: Optional[str] = None
    orchestrator_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    resolved: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class TaskMetrics:
    """Metrics for a specific task"""
    task_id: str
    total_execution_time: float = 0.0
    retry_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    dependencies_wait_time: float = 0.0
    queue_wait_time: float = 0.0
    completion_rate: float = 0.0

@dataclass
class OrchestratorMetrics:
    """Metrics for a specific orchestrator"""
    orchestrator_id: str
    total_tasks_processed: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    average_execution_time: float = 0.0
    total_execution_time: float = 0.0
    last_activity: Optional[datetime] = None
    current_load: int = 0

class ProjectMetrics(BaseModel):
    """Overall project metrics"""
    project_id: str
    total_tasks: int = 0
    completed_tasks: int = 0
    failed_tasks: int = 0
    in_progress_tasks: int = 0
    blocked_tasks: int = 0
    overall_progress: float = 0.0
    estimated_completion: Optional[datetime] = None
    actual_completion: Optional[datetime] = None
    total_execution_time: float = 0.0
    average_task_time: float = 0.0
    critical_path_progress: float = 0.0
    risk_factors: List[str] = field(default_factory=list)
    active_alerts: int = 0

class ProgressTracker:
    """
    Comprehensive progress tracking and monitoring system.
    
    This system provides:
    1. Real-time progress tracking
    2. Performance metrics
    3. Alert generation
    4. Historical data
    5. Predictive analytics
    """
    
    def __init__(self, project_id: str, monitoring_level: MonitoringLevel = MonitoringLevel.DETAILED):
        self.project_id = project_id
        self.monitoring_level = monitoring_level
        
        # Tracking data
        self.project_state: Optional[ProjectState] = None
        self.task_metrics: Dict[str, TaskMetrics] = {}
        self.orchestrator_metrics: Dict[str, OrchestratorMetrics] = {}
        self.project_metrics = ProjectMetrics(project_id=project_id)
        
        # Alerts and notifications
        self.alerts: List[ProgressAlert] = []
        self.alert_history: List[ProgressAlert] = []
        
        # Historical data
        self.progress_history: List[Dict[str, Any]] = []
        self.metrics_history: List[ProjectMetrics] = []
        
        # Monitoring configuration
        self.alert_thresholds = {
            "task_timeout": 300.0,  # 5 minutes
            "orchestrator_idle": 600.0,  # 10 minutes
            "error_rate": 0.2,  # 20%
            "progress_stall": 300.0,  # 5 minutes without progress
        }
        
        # Performance tracking
        self.start_time = datetime.now()
        self.last_progress_update = datetime.now()
        self.last_metrics_update = datetime.now()

    async def update_project_state(self, project_state: ProjectState):
        """Update the current project state and recalculate metrics."""
        self.project_state = project_state
        await self._update_task_metrics()
        await self._update_orchestrator_metrics()
        await self._update_project_metrics()
        await self._check_alerts()
        await self._record_history()

    async def update_task_status(
        self,
        task_id: str,
        status: TaskStatus,
        execution_time: Optional[float] = None,
        error_message: Optional[str] = None
    ):
        """Update the status of a specific task."""
        if task_id not in self.task_metrics:
            self.task_metrics[task_id] = TaskMetrics(task_id=task_id)
        
        metrics = self.task_metrics[task_id]
        
        if execution_time:
            metrics.total_execution_time += execution_time
        
        if error_message:
            metrics.error_count += 1
            metrics.last_error = error_message
        
        if status == TaskStatus.FAILED:
            metrics.retry_count += 1
        
        # Update completion rate
        if status == TaskStatus.COMPLETED:
            metrics.completion_rate = 1.0
        
        await self._check_task_alerts(task_id, status, error_message)

    async def update_orchestrator_result(
        self,
        orchestrator_id: str,
        result: SubOrchestratorResult
    ):
        """Update metrics based on orchestrator execution result."""
        if orchestrator_id not in self.orchestrator_metrics:
            self.orchestrator_metrics[orchestrator_id] = OrchestratorMetrics(orchestrator_id=orchestrator_id)
        
        metrics = self.orchestrator_metrics[orchestrator_id]
        
        metrics.total_tasks_processed += 1
        metrics.total_execution_time += result.execution_time
        metrics.last_activity = datetime.now()
        
        if result.success:
            metrics.successful_tasks += 1
        else:
            metrics.failed_tasks += 1
        
        # Update average execution time
        metrics.average_execution_time = metrics.total_execution_time / metrics.total_tasks_processed
        
        await self._check_orchestrator_alerts(orchestrator_id, result)

    async def get_project_status(self) -> Dict[str, Any]:
        """Get comprehensive project status."""
        if not self.project_state:
            return {"status": "not_initialized"}
        
        return {
            "project_id": self.project_id,
            "status": self.project_state.status.value,
            "overall_progress": self.project_metrics.overall_progress,
            "total_tasks": self.project_metrics.total_tasks,
            "completed_tasks": self.project_metrics.completed_tasks,
            "failed_tasks": self.project_metrics.failed_tasks,
            "in_progress_tasks": self.project_metrics.in_progress_tasks,
            "blocked_tasks": self.project_metrics.blocked_tasks,
            "estimated_completion": self.project_metrics.estimated_completion,
            "total_execution_time": self.project_metrics.total_execution_time,
            "average_task_time": self.project_metrics.average_task_time,
            "critical_path_progress": self.project_metrics.critical_path_progress,
            "active_alerts": len([a for a in self.alerts if not a.resolved]),
            "risk_factors": self.project_metrics.risk_factors
        }

    async def get_task_details(self, task_id: str) -> Dict[str, Any]:
        """Get detailed information about a specific task."""
        if task_id not in self.project_state.tasks:
            return {"error": "Task not found"}
        
        task = self.project_state.tasks[task_id]
        metrics = self.task_metrics.get(task_id, TaskMetrics(task_id=task_id))
        
        return {
            "task_id": task_id,
            "title": task.title,
            "description": task.description,
            "status": task.status.value,
            "priority": task.priority.value,
            "dependencies": task.dependencies,
            "assigned_orchestrator": task.assigned_orchestrator,
            "progress": {
                "progress_percentage": task.progress.progress_percentage if task.progress else 0.0,
                "start_time": task.progress.start_time,
                "estimated_completion": task.progress.estimated_completion,
                "actual_completion": task.progress.actual_completion,
                "error_count": task.progress.error_count if task.progress else 0,
                "last_error": task.progress.last_error if task.progress else None
            },
            "metrics": {
                "total_execution_time": metrics.total_execution_time,
                "retry_count": metrics.retry_count,
                "error_count": metrics.error_count,
                "completion_rate": metrics.completion_rate
            }
        }

    async def get_orchestrator_details(self, orchestrator_id: str) -> Dict[str, Any]:
        """Get detailed information about a specific orchestrator."""
        if orchestrator_id not in self.project_state.sub_orchestrators:
            return {"error": "Orchestrator not found"}
        
        orchestrator = self.project_state.sub_orchestrators[orchestrator_id]
        metrics = self.orchestrator_metrics.get(orchestrator_id, OrchestratorMetrics(orchestrator_id=orchestrator_id))
        
        return {
            "orchestrator_id": orchestrator_id,
            "name": orchestrator.name,
            "type": orchestrator.orchestrator_type.value,
            "status": orchestrator.status.value,
            "capabilities": orchestrator.capabilities,
            "assigned_tasks": orchestrator.assigned_tasks,
            "created_at": orchestrator.created_at,
            "last_activity": orchestrator.last_activity,
            "metrics": {
                "total_tasks_processed": metrics.total_tasks_processed,
                "successful_tasks": metrics.successful_tasks,
                "failed_tasks": metrics.failed_tasks,
                "success_rate": metrics.successful_tasks / max(metrics.total_tasks_processed, 1),
                "average_execution_time": metrics.average_execution_time,
                "total_execution_time": metrics.total_execution_time,
                "current_load": metrics.current_load
            }
        }

    async def get_alerts(self, severity: Optional[AlertSeverity] = None, resolved: bool = False) -> List[ProgressAlert]:
        """Get alerts filtered by severity and resolution status."""
        alerts = self.alerts if not resolved else self.alert_history
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        
        return sorted(alerts, key=lambda x: x.timestamp, reverse=True)

    async def resolve_alert(self, alert_id: str):
        """Mark an alert as resolved."""
        for alert in self.alerts:
            if alert.id == alert_id:
                alert.resolved = True
                self.alert_history.append(alert)
                self.alerts.remove(alert)
                break

    async def export_metrics(self, file_path: str):
        """Export all metrics to a JSON file."""
        export_data = {
            "project_id": self.project_id,
            "export_timestamp": datetime.now().isoformat(),
            "project_metrics": self.project_metrics.dict(),
            "task_metrics": {
                task_id: {
                    "total_execution_time": metrics.total_execution_time,
                    "retry_count": metrics.retry_count,
                    "error_count": metrics.error_count,
                    "completion_rate": metrics.completion_rate
                }
                for task_id, metrics in self.task_metrics.items()
            },
            "orchestrator_metrics": {
                orch_id: {
                    "total_tasks_processed": metrics.total_tasks_processed,
                    "successful_tasks": metrics.successful_tasks,
                    "failed_tasks": metrics.failed_tasks,
                    "average_execution_time": metrics.average_execution_time,
                    "total_execution_time": metrics.total_execution_time
                }
                for orch_id, metrics in self.orchestrator_metrics.items()
            },
            "progress_history": self.progress_history,
            "alerts": [alert.__dict__ for alert in self.alert_history]
        }
        
        with open(file_path, 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        logger.info(f"Metrics exported to {file_path}")

    async def _update_task_metrics(self):
        """Update task-level metrics."""
        if not self.project_state:
            return
        
        for task_id, task in self.project_state.tasks.items():
            if task_id not in self.task_metrics:
                self.task_metrics[task_id] = TaskMetrics(task_id=task_id)
            
            metrics = self.task_metrics[task_id]
            
            # Update completion rate
            if task.status == TaskStatus.COMPLETED:
                metrics.completion_rate = 1.0
            elif task.status == TaskStatus.IN_PROGRESS:
                metrics.completion_rate = 0.5
            elif task.status == TaskStatus.FAILED:
                metrics.completion_rate = 0.0

    async def _update_orchestrator_metrics(self):
        """Update orchestrator-level metrics."""
        if not self.project_state:
            return
        
        for orch_id, orchestrator in self.project_state.sub_orchestrators.items():
            if orch_id not in self.orchestrator_metrics:
                self.orchestrator_metrics[orch_id] = OrchestratorMetrics(orchestrator_id=orch_id)
            
            metrics = self.orchestrator_metrics[orch_id]
            metrics.current_load = len(orchestrator.assigned_tasks)

    async def _update_project_metrics(self):
        """Update project-level metrics."""
        if not self.project_state:
            return
        
        tasks = self.project_state.tasks.values()
        
        self.project_metrics.total_tasks = len(tasks)
        self.project_metrics.completed_tasks = len([t for t in tasks if t.status == TaskStatus.COMPLETED])
        self.project_metrics.failed_tasks = len([t for t in tasks if t.status == TaskStatus.FAILED])
        self.project_metrics.in_progress_tasks = len([t for t in tasks if t.status == TaskStatus.IN_PROGRESS])
        self.project_metrics.blocked_tasks = len([t for t in tasks if t.status == TaskStatus.BLOCKED])
        
        # Calculate overall progress
        if self.project_metrics.total_tasks > 0:
            self.project_metrics.overall_progress = (
                self.project_metrics.completed_tasks / self.project_metrics.total_tasks
            ) * 100
        
        # Calculate average task time
        total_time = sum(metrics.total_execution_time for metrics in self.task_metrics.values())
        completed_count = len([m for m in self.task_metrics.values() if m.completion_rate > 0])
        
        if completed_count > 0:
            self.project_metrics.average_task_time = total_time / completed_count
        
        # Update total execution time
        self.project_metrics.total_execution_time = (datetime.now() - self.start_time).total_seconds()
        
        # Calculate critical path progress
        if self.project_state.plan:
            critical_tasks = self.project_state.plan.critical_path
            completed_critical = len([
                task_id for task_id in critical_tasks
                if task_id in self.project_state.tasks and 
                self.project_state.tasks[task_id].status == TaskStatus.COMPLETED
            ])
            
            if critical_tasks:
                self.project_metrics.critical_path_progress = (completed_critical / len(critical_tasks)) * 100

    async def _check_alerts(self):
        """Check for conditions that should trigger alerts."""
        await self._check_progress_stall()
        await self._check_orchestrator_idle()
        await self._check_error_rates()
        await self._check_critical_path_blockages()

    async def _check_task_alerts(self, task_id: str, status: TaskStatus, error_message: Optional[str]):
        """Check for task-specific alerts."""
        if status == TaskStatus.FAILED:
            self._create_alert(
                severity=AlertSeverity.ERROR,
                message=f"Task {task_id} failed: {error_message}",
                task_id=task_id
            )
        
        # Check for timeout
        task_metrics = self.task_metrics.get(task_id)
        if task_metrics and task_metrics.total_execution_time > self.alert_thresholds["task_timeout"]:
            self._create_alert(
                severity=AlertSeverity.WARNING,
                message=f"Task {task_id} exceeded timeout threshold",
                task_id=task_id
            )

    async def _check_orchestrator_alerts(self, orchestrator_id: str, result: SubOrchestratorResult):
        """Check for orchestrator-specific alerts."""
        if not result.success:
            self._create_alert(
                severity=AlertSeverity.ERROR,
                message=f"Orchestrator {orchestrator_id} failed: {result.error_message}",
                orchestrator_id=orchestrator_id
            )

    async def _check_progress_stall(self):
        """Check if project progress has stalled."""
        if self.last_progress_update:
            time_since_update = (datetime.now() - self.last_progress_update).total_seconds()
            
            if time_since_update > self.alert_thresholds["progress_stall"]:
                self._create_alert(
                    severity=AlertSeverity.WARNING,
                    message=f"Project progress stalled for {time_since_update:.0f} seconds"
                )

    async def _check_orchestrator_idle(self):
        """Check for idle orchestrators."""
        for orch_id, metrics in self.orchestrator_metrics.items():
            if metrics.last_activity:
                idle_time = (datetime.now() - metrics.last_activity).total_seconds()
                
                if idle_time > self.alert_thresholds["orchestrator_idle"]:
                    self._create_alert(
                        severity=AlertSeverity.WARNING,
                        message=f"Orchestrator {orch_id} idle for {idle_time:.0f} seconds",
                        orchestrator_id=orch_id
                    )

    async def _check_error_rates(self):
        """Check for high error rates."""
        for orch_id, metrics in self.orchestrator_metrics.items():
            if metrics.total_tasks_processed > 0:
                error_rate = metrics.failed_tasks / metrics.total_tasks_processed
                
                if error_rate > self.alert_thresholds["error_rate"]:
                    self._create_alert(
                        severity=AlertSeverity.ERROR,
                        message=f"Orchestrator {orch_id} has high error rate: {error_rate:.1%}",
                        orchestrator_id=orch_id
                    )

    async def _check_critical_path_blockages(self):
        """Check for critical path blockages."""
        if not self.project_state or not self.project_state.plan:
            return
        
        critical_tasks = self.project_state.plan.critical_path
        blocked_critical = []
        
        for task_id in critical_tasks:
            if task_id in self.project_state.tasks:
                task = self.project_state.tasks[task_id]
                if task.status == TaskStatus.BLOCKED:
                    blocked_critical.append(task_id)
        
        if blocked_critical:
            self._create_alert(
                severity=AlertSeverity.CRITICAL,
                message=f"Critical path blocked by tasks: {', '.join(blocked_critical)}"
            )

    def _create_alert(self, severity: AlertSeverity, message: str, **kwargs):
        """Create a new alert."""
        alert_id = f"alert_{len(self.alerts) + len(self.alert_history) + 1}"
        
        alert = ProgressAlert(
            id=alert_id,
            severity=severity,
            message=message,
            **kwargs
        )
        
        self.alerts.append(alert)
        logger.warning(f"Alert created: {message}")

    async def _record_history(self):
        """Record current state in history."""
        if self.project_state:
            self.progress_history.append({
                "timestamp": datetime.now().isoformat(),
                "overall_progress": self.project_metrics.overall_progress,
                "completed_tasks": self.project_metrics.completed_tasks,
                "total_tasks": self.project_metrics.total_tasks,
                "active_alerts": len([a for a in self.alerts if not a.resolved])
            })
            
            # Keep only last 1000 history entries
            if len(self.progress_history) > 1000:
                self.progress_history = self.progress_history[-1000:]
            
            self.metrics_history.append(self.project_metrics.copy())
            
            # Keep only last 100 metrics entries
            if len(self.metrics_history) > 100:
                self.metrics_history = self.metrics_history[-100:]
        
        self.last_progress_update = datetime.now()
        self.last_metrics_update = datetime.now()

    async def update_task_priority(self, task_id: str, new_priority: str) -> bool:
        """Update the priority of a task."""
        try:
            if task_id not in self.task_metrics:
                logger.warning(f"Task {task_id} not found in metrics")
                return False
            
            # Update task priority in project state if available
            if self.project_state:
                for task in self.project_state.tasks:
                    if task.task_id == task_id:
                        task.priority = new_priority
                        logger.info(f"Updated priority of task {task_id} to {new_priority}")
                        return True
            
            # If project state not available, just log the change
            logger.info(f"Updated priority of task {task_id} to {new_priority} (project state not available)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update task priority: {e}")
            return False

    async def reassign_task(self, task_id: str, new_agent_id: str) -> bool:
        """Reassign a task to a different agent."""
        try:
            if task_id not in self.task_metrics:
                logger.warning(f"Task {task_id} not found in metrics")
                return False
            
            # Update task assignment in project state if available
            if self.project_state:
                for task in self.project_state.tasks:
                    if task.task_id == task_id:
                        task.assigned_agent = new_agent_id
                        logger.info(f"Reassigned task {task_id} to agent {new_agent_id}")
                        return True
            
            # If project state not available, just log the change
            logger.info(f"Reassigned task {task_id} to agent {new_agent_id} (project state not available)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to reassign task: {e}")
            return False 