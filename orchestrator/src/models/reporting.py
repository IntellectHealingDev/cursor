"""
Reporting Models for Phase 10.2.2.

This module defines the data models for comprehensive reporting and analytics
capabilities in the Orchestrator AI dashboard.
"""

from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field
from dataclasses import dataclass, field

from .dashboard import DashboardMetrics, Intervention, TaskSummary
from .monitoring import Alert, SystemHealth, PerformanceMetrics, ResourceUsage


class ReportType(str, Enum):
    """Types of reports available"""
    PROJECT_SUMMARY = "project_summary"
    TASK_ANALYSIS = "task_analysis"
    PERFORMANCE_REPORT = "performance_report"
    RESOURCE_USAGE = "resource_usage"
    ALERT_ANALYSIS = "alert_analysis"
    INTERVENTION_HISTORY = "intervention_history"
    SYSTEM_HEALTH = "system_health"
    COST_ANALYSIS = "cost_analysis"
    AGENT_PERFORMANCE = "agent_performance"
    WORKFLOW_EFFICIENCY = "workflow_efficiency"
    COMPREHENSIVE = "comprehensive"


class ReportFormat(str, Enum):
    """Available report formats"""
    JSON = "json"
    CSV = "csv"
    PDF = "pdf"
    HTML = "html"
    MARKDOWN = "markdown"


class ReportPeriod(str, Enum):
    """Report time periods"""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class ReportStatus(str, Enum):
    """Report generation status"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskAnalysisReport(BaseModel):
    """Detailed task analysis report"""
    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    failed_tasks: int
    blocked_tasks: int
    average_completion_time: Optional[float] = None
    task_success_rate: float
    task_failure_rate: float
    average_retry_count: float
    top_performing_agents: List[Dict[str, Any]]
    slowest_tasks: List[Dict[str, Any]]
    most_failed_tasks: List[Dict[str, Any]]
    task_trends: Dict[str, Any]
    recommendations: List[str]


class PerformanceAnalysisReport(BaseModel):
    """Performance analysis report"""
    overall_performance_score: float
    component_performance: Dict[str, Dict[str, Any]]
    response_time_trends: Dict[str, List[float]]
    throughput_analysis: Dict[str, Dict[str, Any]]
    error_rate_analysis: Dict[str, Dict[str, Any]]
    performance_bottlenecks: List[Dict[str, Any]]
    optimization_opportunities: List[str]
    performance_forecast: Dict[str, Any]


class ResourceUsageReport(BaseModel):
    """Resource usage analysis report"""
    overall_resource_health: str
    resource_utilization: Dict[str, Dict[str, Any]]
    resource_trends: Dict[str, List[float]]
    capacity_planning: Dict[str, Dict[str, Any]]
    resource_alerts: List[Dict[str, Any]]
    optimization_recommendations: List[str]
    cost_implications: Dict[str, float]


class AlertAnalysisReport(BaseModel):
    """Alert analysis report"""
    total_alerts: int
    alert_distribution: Dict[str, int]
    alert_trends: Dict[str, List[int]]
    most_common_alerts: List[Dict[str, Any]]
    alert_resolution_time: Dict[str, float]
    alert_impact_analysis: Dict[str, Dict[str, Any]]
    alert_prevention_recommendations: List[str]


class InterventionAnalysisReport(BaseModel):
    """Intervention analysis report"""
    total_interventions: int
    intervention_types: Dict[str, int]
    intervention_success_rate: float
    average_resolution_time: Optional[float] = None
    most_common_interventions: List[Dict[str, Any]]
    intervention_trends: Dict[str, List[int]]
    human_workload_analysis: Dict[str, Any]
    automation_opportunities: List[str]


class CostAnalysisReport(BaseModel):
    """Cost analysis report"""
    total_cost: float
    cost_breakdown: Dict[str, float]
    cost_trends: Dict[str, List[float]]
    cost_per_task: float
    cost_per_agent: Dict[str, float]
    cost_optimization_opportunities: List[str]
    budget_variance: Optional[float] = None
    cost_forecast: Dict[str, float]


class AgentPerformanceReport(BaseModel):
    """Agent performance analysis report"""
    total_agents: int
    active_agents: int
    agent_success_rates: Dict[str, float]
    agent_productivity: Dict[str, Dict[str, Any]]
    agent_error_rates: Dict[str, float]
    agent_utilization: Dict[str, float]
    top_performing_agents: List[Dict[str, Any]]
    agent_training_needs: List[str]
    agent_recommendations: List[str]


class WorkflowEfficiencyReport(BaseModel):
    """Workflow efficiency analysis report"""
    total_workflows: int
    active_workflows: int
    workflow_success_rate: float
    average_workflow_duration: Optional[float] = None
    workflow_bottlenecks: List[Dict[str, Any]]
    workflow_optimization_opportunities: List[str]
    workflow_trends: Dict[str, List[float]]
    efficiency_metrics: Dict[str, float]


class ComprehensiveReport(BaseModel):
    """Comprehensive project report combining all analyses"""
    report_id: str
    project_id: str
    generated_at: datetime
    report_period: ReportPeriod
    period_start: datetime
    period_end: datetime
    
    # Executive Summary
    executive_summary: Dict[str, Any]
    
    # Detailed Reports
    task_analysis: TaskAnalysisReport
    performance_analysis: PerformanceAnalysisReport
    resource_usage: ResourceUsageReport
    alert_analysis: AlertAnalysisReport
    intervention_analysis: InterventionAnalysisReport
    cost_analysis: CostAnalysisReport
    agent_performance: AgentPerformanceReport
    workflow_efficiency: WorkflowEfficiencyReport
    
    # Recommendations
    key_recommendations: List[str]
    priority_actions: List[str]
    risk_assessment: Dict[str, Any]
    
    # Metadata
    data_sources: List[str]
    report_confidence: float
    generated_by: str


class ReportRequest(BaseModel):
    """Request model for generating reports"""
    report_type: ReportType
    format: ReportFormat = ReportFormat.JSON
    period: ReportPeriod = ReportPeriod.DAILY
    custom_start: Optional[datetime] = None
    custom_end: Optional[datetime] = None
    filters: Optional[Dict[str, Any]] = None
    include_recommendations: bool = True
    include_forecasts: bool = False
    priority: str = "normal"


class ReportJob(BaseModel):
    """Report generation job"""
    job_id: str
    request: ReportRequest
    status: ReportStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    generated_by: str


class ReportTemplate(BaseModel):
    """Report template configuration"""
    template_id: str
    name: str
    description: str
    report_type: ReportType
    default_format: ReportFormat
    default_period: ReportPeriod
    sections: List[str]
    custom_fields: Dict[str, Any]
    is_active: bool = True
    created_at: datetime
    updated_at: datetime


class AnalyticsDashboard(BaseModel):
    """Analytics dashboard configuration"""
    dashboard_id: str
    name: str
    description: str
    widgets: List[Dict[str, Any]]
    refresh_interval: int = 300
    auto_refresh: bool = True
    filters: Dict[str, Any] = Field(default_factory=dict)
    created_by: str
    created_at: datetime
    updated_at: datetime


class ReportSchedule(BaseModel):
    """Scheduled report configuration"""
    schedule_id: str
    name: str
    description: str
    report_type: ReportType
    format: ReportFormat
    frequency: str  # cron expression or interval
    recipients: List[str]
    is_active: bool = True
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


@dataclass
class ReportContext:
    """Context for report generation"""
    project_id: str
    period_start: datetime
    period_end: datetime
    metrics: DashboardMetrics
    historical_data: Optional[List[DashboardMetrics]] = None
    filters: Optional[Dict[str, Any]] = None
    user_id: Optional[str] = None
    report_config: Optional[Dict[str, Any]] = None 