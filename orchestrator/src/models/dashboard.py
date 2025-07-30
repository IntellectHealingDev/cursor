"""
Project Dashboard Models for Phase 6.2.

This module defines the data models for the project dashboard
that provides a high-level overview for human overseers.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
from dataclasses import dataclass, field

from .task import Task, TaskStatus
from .monitoring import Alert, SystemHealth, PerformanceMetrics, ResourceUsage


class DashboardViewType(str, Enum):
    """Types of dashboard views"""
    OVERVIEW = "overview"
    TASKS = "tasks"
    PERFORMANCE = "performance"
    ALERTS = "alerts"
    RESOURCES = "resources"
    INTERVENTIONS = "interventions"


class InterventionType(str, Enum):
    """Types of human interventions"""
    TASK_PRIORITY_CHANGE = "task_priority_change"
    SCOPE_ADJUSTMENT = "scope_adjustment"
    AGENT_REASSIGNMENT = "agent_reassignment"
    WORKFLOW_PAUSE = "workflow_pause"
    WORKFLOW_RESUME = "workflow_resume"
    WORKFLOW_CANCEL = "workflow_cancel"
    SYSTEM_CONFIGURATION = "system_configuration"


class InterventionStatus(str, Enum):
    """Status of an intervention"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskSummary(BaseModel):
    """Summary of task information for dashboard"""
    task_id: str
    description: str
    status: TaskStatus
    progress: float = Field(description="Progress percentage (0-100)")
    assigned_agent: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    estimated_completion: Optional[datetime] = None
    actual_completion: Optional[datetime] = None
    retry_count: int = 0
    error_count: int = 0
    dependencies: List[str] = Field(default_factory=list)
    parent_task_id: Optional[str] = None
    priority: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class ProjectSummary(BaseModel):
    """Overall project summary for dashboard"""
    project_id: str
    project_name: str
    description: str
    status: str = Field(description="Overall project status")
    total_tasks: int = 0
    completed_tasks: int = 0
    in_progress_tasks: int = 0
    failed_tasks: int = 0
    blocked_tasks: int = 0
    overall_progress: float = Field(description="Overall progress percentage (0-100)")
    estimated_completion: Optional[datetime] = None
    actual_completion: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    active_agents: int = 0
    active_workflows: int = 0
    critical_alerts: int = 0
    risk_factors: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list)


class PerformanceSummary(BaseModel):
    """Performance summary for dashboard"""
    component: str
    response_time_avg: Optional[float] = None
    throughput: Optional[float] = None
    error_rate: Optional[float] = None
    success_rate: Optional[float] = None
    uptime: Optional[float] = None
    last_check: datetime
    status: str = Field(description="Component status")
    details: Dict[str, Any] = Field(default_factory=dict)


class ResourceSummary(BaseModel):
    """Resource usage summary for dashboard"""
    resource_type: str
    current_usage: float
    usage_percentage: float
    unit: str
    limit: Optional[float] = None
    available: Optional[float] = None
    last_updated: datetime
    trend: Optional[str] = Field(description="Usage trend (increasing, decreasing, stable)")


class AlertSummary(BaseModel):
    """Alert summary for dashboard"""
    total_alerts: int = 0
    critical_alerts: int = 0
    error_alerts: int = 0
    warning_alerts: int = 0
    info_alerts: int = 0
    active_alerts: int = 0
    resolved_alerts: int = 0
    recent_alerts: List[Alert] = Field(default_factory=list)


class Intervention(BaseModel):
    """Human intervention model"""
    id: str
    type: InterventionType
    title: str
    description: str
    status: InterventionStatus
    requested_by: str
    requested_at: datetime
    completed_at: Optional[datetime] = None
    completed_by: Optional[str] = None
    target_component: str
    target_id: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    priority: str = Field(default="medium", description="Intervention priority")
    tags: List[str] = Field(default_factory=list)


class DashboardMetrics(BaseModel):
    """Aggregated metrics for dashboard"""
    project_summary: ProjectSummary
    task_summaries: List[TaskSummary] = Field(default_factory=list)
    performance_summaries: List[PerformanceSummary] = Field(default_factory=list)
    resource_summaries: List[ResourceSummary] = Field(default_factory=list)
    alert_summary: AlertSummary
    recent_interventions: List[Intervention] = Field(default_factory=list)
    system_health: List[SystemHealth] = Field(default_factory=list)
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class DashboardConfig(BaseModel):
    """Dashboard configuration"""
    refresh_interval: int = Field(default=30, description="Refresh interval in seconds")
    max_tasks_display: int = Field(default=50, description="Maximum tasks to display")
    max_alerts_display: int = Field(default=20, description="Maximum alerts to display")
    max_interventions_display: int = Field(default=10, description="Maximum interventions to display")
    enable_real_time_updates: bool = Field(default=True, description="Enable WebSocket real-time updates")
    enable_export: bool = Field(default=True, description="Enable data export functionality")
    enable_interventions: bool = Field(default=True, description="Enable intervention capabilities")
    theme: str = Field(default="light", description="Dashboard theme")
    language: str = Field(default="en", description="Dashboard language")


class DashboardFilter(BaseModel):
    """Dashboard filter options"""
    status_filter: Optional[List[TaskStatus]] = None
    agent_filter: Optional[List[str]] = None
    severity_filter: Optional[List[str]] = None
    date_range: Optional[Dict[str, datetime]] = None
    tags_filter: Optional[List[str]] = None
    search_query: Optional[str] = None


@dataclass
class DashboardState:
    """Current dashboard state"""
    config: DashboardConfig
    metrics: DashboardMetrics
    filters: DashboardFilter
    last_refresh: datetime = field(default_factory=datetime.utcnow)
    is_connected: bool = False
    error_count: int = 0
    last_error: Optional[str] = None 