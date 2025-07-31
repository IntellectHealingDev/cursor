"""
Dashboard Agent for Phase 6.2.

This agent is responsible for aggregating data from various sources
and providing a comprehensive view for the project dashboard.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
import json
from pathlib import Path

from loguru import logger
from pydantic import BaseModel

from ..models.dashboard import (
    DashboardMetrics, ProjectSummary, TaskSummary, PerformanceSummary,
    ResourceSummary, AlertSummary, Intervention, DashboardConfig,
    DashboardFilter, DashboardState
)
from ..models.task import Task, TaskStatus
from ..models.monitoring import Alert, SystemHealth, PerformanceMetrics, ResourceUsage
from ..workflows.progress_tracker import ProgressTracker
from ..workflows.monitoring_workflow import MonitoringWorkflow


@dataclass
class DataSource:
    """Data source configuration"""
    name: str
    enabled: bool = True
    refresh_interval: int = 30
    last_update: Optional[datetime] = None
    error_count: int = 0
    last_error: Optional[str] = None


class DashboardAgent:
    """
    Dashboard Agent that aggregates data from various sources
    and provides a comprehensive view for human overseers.
    """
    
    def __init__(self, project_id: str, config: DashboardConfig, dashboard_workflow=None):
        self.project_id = project_id
        self.config = config
        self.dashboard_workflow = dashboard_workflow
        self.state = DashboardState(
            config=config,
            metrics=DashboardMetrics(
                project_summary=ProjectSummary(
                    project_id=project_id,
                    project_name="OrchestratorAI Project",
                    description="Autonomous web application development project",
                    status="active",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
            ),
            filters=DashboardFilter()
        )
        
        # Data sources
        self.data_sources = {
            "progress_tracker": DataSource("Progress Tracker"),
            "monitoring_workflow": DataSource("Monitoring Workflow"),
            "temporal_workflows": DataSource("Temporal Workflows"),
            "github_integration": DataSource("GitHub Integration"),
            "cost_monitoring": DataSource("Cost Monitoring")
        }
        
        # Initialize components
        self.progress_tracker = None
        self.monitoring_workflow = None
        
        # Cache for performance optimization
        self._cache = {}
        self._cache_ttl = 30  # seconds
        
        logger.info(f"Dashboard Agent initialized for project {project_id}")
    
    async def initialize(self):
        """Initialize the dashboard agent and connect to data sources"""
        try:
            # Initialize progress tracker
            self.progress_tracker = ProgressTracker(self.project_id)
            
            # Initialize monitoring workflow
            self.monitoring_workflow = MonitoringWorkflow()
            
            logger.info("Dashboard Agent initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Dashboard Agent: {e}")
            return False
    
    async def refresh_metrics(self) -> DashboardMetrics:
        """Refresh all dashboard metrics from data sources"""
        try:
            logger.info("Refreshing dashboard metrics")
            
            # Update project summary
            await self._update_project_summary()
            
            # Update task summaries
            await self._update_task_summaries()
            
            # Update performance summaries
            await self._update_performance_summaries()
            
            # Update resource summaries
            await self._update_resource_summaries()
            
            # Update alert summary
            await self._update_alert_summary()
            
            # Update interventions
            await self._update_interventions()
            
            # Update system health
            await self._update_system_health()
            
            # Update timestamp
            self.state.metrics.last_updated = datetime.utcnow()
            self.state.last_refresh = datetime.utcnow()
            
            logger.info("Dashboard metrics refreshed successfully")
            return self.state.metrics
            
        except Exception as e:
            logger.error(f"Failed to refresh dashboard metrics: {e}")
            self.state.error_count += 1
            self.state.last_error = str(e)
            raise
    
    async def _update_project_summary(self):
        """Update project summary from various sources"""
        try:
            if self.progress_tracker:
                project_status = await self.progress_tracker.get_project_status()
                
                self.state.metrics.project_summary.total_tasks = project_status.get("total_tasks", 0)
                self.state.metrics.project_summary.completed_tasks = project_status.get("completed_tasks", 0)
                self.state.metrics.project_summary.in_progress_tasks = project_status.get("in_progress_tasks", 0)
                self.state.metrics.project_summary.failed_tasks = project_status.get("failed_tasks", 0)
                self.state.metrics.project_summary.blocked_tasks = project_status.get("blocked_tasks", 0)
                self.state.metrics.project_summary.overall_progress = project_status.get("overall_progress", 0.0)
                self.state.metrics.project_summary.estimated_completion = project_status.get("estimated_completion")
                self.state.metrics.project_summary.active_agents = project_status.get("active_agents", 0)
                self.state.metrics.project_summary.active_workflows = project_status.get("active_workflows", 0)
                self.state.metrics.project_summary.critical_alerts = project_status.get("critical_alerts", 0)
                self.state.metrics.project_summary.risk_factors = project_status.get("risk_factors", [])
                self.state.metrics.project_summary.updated_at = datetime.utcnow()
                
                # Calculate status based on progress and alerts
                if self.state.metrics.project_summary.critical_alerts > 0:
                    self.state.metrics.project_summary.status = "critical"
                elif self.state.metrics.project_summary.failed_tasks > 0:
                    self.state.metrics.project_summary.status = "warning"
                elif self.state.metrics.project_summary.overall_progress >= 100:
                    self.state.metrics.project_summary.status = "completed"
                else:
                    self.state.metrics.project_summary.status = "active"
                    
        except Exception as e:
            logger.error(f"Failed to update project summary: {e}")
            self._update_data_source_error("progress_tracker", str(e))
    
    async def _update_task_summaries(self):
        """Update task summaries from progress tracker"""
        try:
            if self.progress_tracker:
                # Get recent tasks
                tasks_data = await self.progress_tracker.get_recent_tasks(self.config.max_tasks_display)
                
                task_summaries = []
                for task_data in tasks_data:
                    task_summary = TaskSummary(
                        task_id=task_data.get("task_id", ""),
                        description=task_data.get("description", ""),
                        status=TaskStatus(task_data.get("status", "pending")),
                        progress=task_data.get("progress", 0.0),
                        assigned_agent=task_data.get("assigned_agent"),
                        created_at=datetime.fromisoformat(task_data.get("created_at", datetime.utcnow().isoformat())),
                        updated_at=datetime.fromisoformat(task_data.get("updated_at", datetime.utcnow().isoformat())),
                        estimated_completion=task_data.get("estimated_completion"),
                        actual_completion=task_data.get("actual_completion"),
                        retry_count=task_data.get("retry_count", 0),
                        error_count=task_data.get("error_count", 0),
                        dependencies=task_data.get("dependencies", []),
                        parent_task_id=task_data.get("parent_task_id"),
                        priority=task_data.get("priority"),
                        tags=task_data.get("tags", [])
                    )
                    task_summaries.append(task_summary)
                
                self.state.metrics.task_summaries = task_summaries
                
        except Exception as e:
            logger.error(f"Failed to update task summaries: {e}")
            self._update_data_source_error("progress_tracker", str(e))
    
    async def _update_performance_summaries(self):
        """Update performance summaries from monitoring workflow"""
        try:
            if self.monitoring_workflow:
                # Get performance metrics for different components
                components = ["orchestrator", "agent", "workflow", "mcp_server", "temporal"]
                performance_summaries = []
                
                for component in components:
                    metrics = await self.monitoring_workflow.get_performance_metrics(component)
                    
                    if metrics:
                        summary = PerformanceSummary(
                            component=component,
                            response_time_avg=metrics.get("response_time_avg"),
                            throughput=metrics.get("throughput"),
                            error_rate=metrics.get("error_rate"),
                            success_rate=metrics.get("success_rate"),
                            uptime=metrics.get("uptime"),
                            last_check=datetime.utcnow(),
                            status=metrics.get("status", "unknown"),
                            details=metrics.get("details", {})
                        )
                        performance_summaries.append(summary)
                
                self.state.metrics.performance_summaries = performance_summaries
                
        except Exception as e:
            logger.error(f"Failed to update performance summaries: {e}")
            self._update_data_source_error("monitoring_workflow", str(e))
    
    async def _update_resource_summaries(self):
        """Update resource summaries from monitoring workflow"""
        try:
            if self.monitoring_workflow:
                # Get resource usage for different resource types
                resource_types = ["cpu", "memory", "disk", "network", "llm_tokens", "docker_containers"]
                resource_summaries = []
                
                for resource_type in resource_types:
                    usage = await self.monitoring_workflow.get_resource_usage(resource_type)
                    
                    if usage:
                        summary = ResourceSummary(
                            resource_type=resource_type,
                            current_usage=usage.get("current_usage", 0.0),
                            usage_percentage=usage.get("usage_percentage", 0.0),
                            unit=usage.get("unit", ""),
                            limit=usage.get("limit"),
                            available=usage.get("available"),
                            last_updated=datetime.utcnow(),
                            trend=usage.get("trend")
                        )
                        resource_summaries.append(summary)
                
                self.state.metrics.resource_summaries = resource_summaries
                
        except Exception as e:
            logger.error(f"Failed to update resource summaries: {e}")
            self._update_data_source_error("monitoring_workflow", str(e))
    
    async def _update_alert_summary(self):
        """Update alert summary from monitoring workflow"""
        try:
            if self.monitoring_workflow:
                # Get alert summary
                alert_data = await self.monitoring_workflow.get_alert_summary()
                
                if alert_data:
                    self.state.metrics.alert_summary.total_alerts = alert_data.get("total_alerts", 0)
                    self.state.metrics.alert_summary.critical_alerts = alert_data.get("critical_alerts", 0)
                    self.state.metrics.alert_summary.error_alerts = alert_data.get("error_alerts", 0)
                    self.state.metrics.alert_summary.warning_alerts = alert_data.get("warning_alerts", 0)
                    self.state.metrics.alert_summary.info_alerts = alert_data.get("info_alerts", 0)
                    self.state.metrics.alert_summary.active_alerts = alert_data.get("active_alerts", 0)
                    self.state.metrics.alert_summary.resolved_alerts = alert_data.get("resolved_alerts", 0)
                    
                    # Get recent alerts
                    recent_alerts_data = await self.monitoring_workflow.get_recent_alerts(
                        self.config.max_alerts_display
                    )
                    self.state.metrics.alert_summary.recent_alerts = recent_alerts_data
                
        except Exception as e:
            logger.error(f"Failed to update alert summary: {e}")
            self._update_data_source_error("monitoring_workflow", str(e))
    
    async def _update_interventions(self):
        """Update recent interventions"""
        try:
            # Get recent interventions from the dashboard workflow
            if hasattr(self, 'dashboard_workflow') and self.dashboard_workflow:
                # Get both pending and completed interventions
                pending_interventions = await self.dashboard_workflow.get_pending_interventions()
                completed_interventions = await self.dashboard_workflow.get_completed_interventions(
                    self.config.max_interventions_display
                )
                
                # Combine and sort by requested_at (most recent first)
                all_interventions = pending_interventions + completed_interventions
                all_interventions.sort(key=lambda x: x.requested_at, reverse=True)
                
                # Take only the most recent ones up to the display limit
                recent_interventions = all_interventions[:self.config.max_interventions_display]
            else:
                # Fallback to empty list if no workflow connection
                recent_interventions = []
            
            self.state.metrics.recent_interventions = recent_interventions
            
        except Exception as e:
            logger.error(f"Failed to update interventions: {e}")
            # Keep existing interventions on error
            if not hasattr(self.state.metrics, 'recent_interventions'):
                self.state.metrics.recent_interventions = []
    
    async def _update_system_health(self):
        """Update system health information"""
        try:
            if self.monitoring_workflow:
                # Get system health for different components
                components = ["orchestrator", "agent", "workflow", "mcp_server", "temporal", "docker"]
                system_health = []
                
                for component in components:
                    health = await self.monitoring_workflow.get_system_health(component)
                    if health:
                        system_health.append(health)
                
                self.state.metrics.system_health = system_health
                
        except Exception as e:
            logger.error(f"Failed to update system health: {e}")
            self._update_data_source_error("monitoring_workflow", str(e))
    
    def _update_data_source_error(self, source_name: str, error: str):
        """Update data source error information"""
        if source_name in self.data_sources:
            self.data_sources[source_name].error_count += 1
            self.data_sources[source_name].last_error = error
            self.data_sources[source_name].last_update = datetime.utcnow()
    
    async def get_filtered_metrics(self, filters: DashboardFilter) -> DashboardMetrics:
        """Get filtered dashboard metrics based on provided filters"""
        try:
            # Apply filters to task summaries
            filtered_tasks = self.state.metrics.task_summaries
            
            if filters.status_filter:
                filtered_tasks = [t for t in filtered_tasks if t.status in filters.status_filter]
            
            if filters.agent_filter:
                filtered_tasks = [t for t in filtered_tasks if t.assigned_agent in filters.agent_filter]
            
            if filters.tags_filter:
                filtered_tasks = [t for t in filtered_tasks if any(tag in t.tags for tag in filters.tags_filter)]
            
            if filters.search_query:
                query = filters.search_query.lower()
                filtered_tasks = [
                    t for t in filtered_tasks 
                    if query in t.description.lower() or query in t.task_id.lower()
                ]
            
            # Create filtered metrics
            filtered_metrics = DashboardMetrics(
                project_summary=self.state.metrics.project_summary,
                task_summaries=filtered_tasks,
                performance_summaries=self.state.metrics.performance_summaries,
                resource_summaries=self.state.metrics.resource_summaries,
                alert_summary=self.state.metrics.alert_summary,
                recent_interventions=self.state.metrics.recent_interventions,
                system_health=self.state.metrics.system_health,
                last_updated=self.state.metrics.last_updated
            )
            
            return filtered_metrics
            
        except Exception as e:
            logger.error(f"Failed to get filtered metrics: {e}")
            raise
    
    async def export_metrics(self, format: str = "json") -> str:
        """Export dashboard metrics in specified format"""
        try:
            if format.lower() == "json":
                return self.state.metrics.model_dump_json(indent=2)
            elif format.lower() == "csv":
                return await self._export_metrics_csv()
            else:
                raise ValueError(f"Unsupported export format: {format}")
                
        except Exception as e:
            logger.error(f"Failed to export metrics: {e}")
            raise
    
    async def _export_metrics_csv(self) -> str:
        """Export metrics as CSV format"""
        try:
            import csv
            import io
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write project summary
            writer.writerow(["Project Summary"])
            writer.writerow(["Project ID", self.state.metrics.project_summary.project_id])
            writer.writerow(["Project Name", self.state.metrics.project_summary.project_name])
            writer.writerow(["Status", self.state.metrics.project_summary.status])
            writer.writerow(["Total Tasks", self.state.metrics.project_summary.total_tasks])
            writer.writerow(["Completed Tasks", self.state.metrics.project_summary.completed_tasks])
            writer.writerow(["In Progress Tasks", self.state.metrics.project_summary.in_progress_tasks])
            writer.writerow(["Failed Tasks", self.state.metrics.project_summary.failed_tasks])
            writer.writerow(["Overall Progress", f"{self.state.metrics.project_summary.overall_progress}%"])
            writer.writerow([])
            
            # Write task summaries
            writer.writerow(["Task Details"])
            writer.writerow(["Task ID", "Description", "Status", "Progress", "Assigned Agent", "Priority", "Created At", "Updated At"])
            for task in self.state.metrics.task_summaries:
                writer.writerow([
                    task.task_id,
                    task.description,
                    task.status,
                    f"{task.progress}%",
                    task.assigned_agent or "Unassigned",
                    task.priority or "Normal",
                    task.created_at.isoformat(),
                    task.updated_at.isoformat()
                ])
            writer.writerow([])
            
            # Write performance summaries
            writer.writerow(["Performance Metrics"])
            writer.writerow(["Component", "Status", "Response Time (avg)", "Throughput", "Error Rate", "Success Rate"])
            for perf in self.state.metrics.performance_summaries:
                writer.writerow([
                    perf.component,
                    perf.status,
                    f"{perf.response_time_avg}ms" if perf.response_time_avg else "N/A",
                    f"{perf.throughput}/s" if perf.throughput else "N/A",
                    f"{perf.error_rate}%" if perf.error_rate else "N/A",
                    f"{perf.success_rate}%" if perf.success_rate else "N/A"
                ])
            writer.writerow([])
            
            # Write resource summaries
            writer.writerow(["Resource Usage"])
            writer.writerow(["Resource Type", "Current Usage", "Usage %", "Unit", "Limit", "Available", "Trend"])
            for resource in self.state.metrics.resource_summaries:
                writer.writerow([
                    resource.resource_type,
                    resource.current_usage,
                    f"{resource.usage_percentage}%",
                    resource.unit,
                    resource.limit or "N/A",
                    resource.available or "N/A",
                    resource.trend or "N/A"
                ])
            writer.writerow([])
            
            # Write alert summary
            writer.writerow(["Alert Summary"])
            writer.writerow(["Total Alerts", self.state.metrics.alert_summary.total_alerts])
            writer.writerow(["Critical Alerts", self.state.metrics.alert_summary.critical_alerts])
            writer.writerow(["Error Alerts", self.state.metrics.alert_summary.error_alerts])
            writer.writerow(["Warning Alerts", self.state.metrics.alert_summary.warning_alerts])
            writer.writerow(["Active Alerts", self.state.metrics.alert_summary.active_alerts])
            writer.writerow([])
            
            # Write recent interventions
            writer.writerow(["Recent Interventions"])
            writer.writerow(["ID", "Type", "Title", "Status", "Requested By", "Requested At", "Completed At"])
            for intervention in self.state.metrics.recent_interventions:
                writer.writerow([
                    intervention.id,
                    intervention.type,
                    intervention.title,
                    intervention.status,
                    intervention.requested_by,
                    intervention.requested_at.isoformat(),
                    intervention.completed_at.isoformat() if intervention.completed_at else "Pending"
                ])
            
            return output.getvalue()
            
        except Exception as e:
            logger.error(f"Failed to export metrics as CSV: {e}")
            raise
    
    async def get_data_source_status(self) -> Dict[str, Any]:
        """Get status of all data sources"""
        return {
            name: {
                "enabled": source.enabled,
                "last_update": source.last_update.isoformat() if source.last_update else None,
                "error_count": source.error_count,
                "last_error": source.last_error
            }
            for name, source in self.data_sources.items()
        }
    
    async def shutdown(self):
        """Shutdown the dashboard agent"""
        try:
            logger.info("Shutting down Dashboard Agent")
            # Cleanup resources
            self._cache.clear()
            logger.info("Dashboard Agent shutdown complete")
        except Exception as e:
            logger.error(f"Error during Dashboard Agent shutdown: {e}") 