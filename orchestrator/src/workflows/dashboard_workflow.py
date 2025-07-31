"""
Dashboard Workflow for Phase 6.2.

This workflow manages the project dashboard lifecycle,
real-time updates, and intervention capabilities.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from dataclasses import dataclass, field
import json
from pathlib import Path
import csv
import io

from loguru import logger
from pydantic import BaseModel

from ..models.dashboard import (
    DashboardMetrics, DashboardConfig, DashboardFilter, DashboardState,
    Intervention, InterventionType, InterventionStatus
)
from ..agents.dashboard_agent import DashboardAgent
from ..workflows.progress_tracker import ProgressTracker
from ..workflows.hierarchical_management import HierarchicalOrchestrator
from ..agents.agent_registry import AgentRegistry


@dataclass
class DashboardSession:
    """Dashboard session information"""
    session_id: str
    user_id: Optional[str] = None
    connected_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    filters: DashboardFilter = field(default_factory=DashboardFilter)
    is_active: bool = True


class DashboardWorkflow:
    """
    Dashboard Workflow that manages the project dashboard lifecycle,
    real-time updates, and intervention capabilities.
    """
    
    def __init__(self, project_id: str, config: DashboardConfig):
        self.project_id = project_id
        self.config = config
        self.dashboard_agent = DashboardAgent(project_id, config, dashboard_workflow=self)
        
        # Session management
        self.sessions: Dict[str, DashboardSession] = {}
        self.active_sessions: Set[str] = set()
        
        # Real-time update management
        self.update_task: Optional[asyncio.Task] = None
        self.websocket_manager = None  # Will be set by DashboardServer
        
        # Intervention management with persistent storage
        self.pending_interventions: Dict[str, Intervention] = {}
        self.completed_interventions: List[Intervention] = []
        self.intervention_storage_file = Path(f"data/interventions_{project_id}.json")
        self.intervention_storage_file.parent.mkdir(exist_ok=True)
        
        # Integration with other components
        self.progress_tracker: Optional[ProgressTracker] = None
        self.hierarchical_orchestrator: Optional[HierarchicalOrchestrator] = None
        self.agent_registry: Optional[AgentRegistry] = None
        
        # State management
        self.is_running = False
        self.last_metrics_update = datetime.utcnow()
        
        # Real-time metrics cache
        self.metrics_cache: Optional[DashboardMetrics] = None
        self.cache_ttl = 30  # seconds
        
        logger.info(f"Dashboard Workflow initialized for project {project_id}")
    
    def set_websocket_manager(self, websocket_manager):
        """Set the WebSocket manager for real-time updates"""
        self.websocket_manager = websocket_manager
    
    async def start(self):
        """Start the dashboard workflow"""
        try:
            logger.info("Starting Dashboard Workflow")
            
            # Initialize dashboard agent
            success = await self.dashboard_agent.initialize()
            if not success:
                raise Exception("Failed to initialize dashboard agent")
            
            # Initialize integrations
            await self._initialize_integrations()
            
            # Load persistent intervention data
            await self._load_interventions()
            
            # Setup real-time monitoring
            await self.setup_realtime_monitoring()
            
            # Start metrics update loop
            self.is_running = True
            self.update_task = asyncio.create_task(self._metrics_update_loop())
            
            logger.info("Dashboard Workflow started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Dashboard Workflow: {e}")
            return False
    
    async def stop(self):
        """Stop the dashboard workflow"""
        try:
            logger.info("Stopping Dashboard Workflow")
            
            self.is_running = False
            
            # Cancel update task
            if self.update_task:
                self.update_task.cancel()
                try:
                    await self.update_task
                except asyncio.CancelledError:
                    pass
            
            # Cancel monitoring task
            if hasattr(self, 'monitoring_task') and self.monitoring_task:
                self.monitoring_task.cancel()
                try:
                    await self.monitoring_task
                except asyncio.CancelledError:
                    pass
            
            # Shutdown dashboard agent
            await self.dashboard_agent.shutdown()
            
            logger.info("Dashboard Workflow stopped successfully")
            
        except Exception as e:
            logger.error(f"Error during Dashboard Workflow shutdown: {e}")
    
    async def _metrics_update_loop(self):
        """Background loop for updating metrics with enhanced real-time features"""
        while self.is_running:
            try:
                # Refresh metrics
                await self.dashboard_agent.refresh_metrics()
                self.last_metrics_update = datetime.utcnow()
                
                # Update cache
                self.metrics_cache = self.dashboard_agent.state.metrics
                
                # Broadcast updates to connected clients
                await self._broadcast_metrics_update()
                
                # Wait for next update
                await asyncio.sleep(self.config.refresh_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in metrics update loop: {e}")
                await asyncio.sleep(5)  # Wait before retrying
    
    async def _broadcast_metrics_update(self):
        """Enhanced broadcast metrics update to all connected clients"""
        try:
            if not self.websocket_manager:
                return
            
            # Get current metrics
            metrics = self.dashboard_agent.state.metrics
            
            # Prepare enhanced update message
            update_message = {
                "type": "metrics_update",
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": metrics.model_dump(),
                "realtime": {
                    "update_frequency": self.config.refresh_interval,
                    "last_update": self.last_metrics_update.isoformat(),
                    "cache_status": "fresh" if self.metrics_cache else "stale"
                }
            }
            
            # Broadcast to all connections
            await self.websocket_manager.broadcast(update_message)
            
            # Log broadcast statistics
            stats = await self.websocket_manager.get_connection_stats()
            logger.debug(f"Broadcasted metrics update to {stats['total_connections']} connections")
                
        except Exception as e:
            logger.error(f"Error broadcasting metrics update: {e}")
    
    async def get_metrics(self, session_id: Optional[str] = None) -> DashboardMetrics:
        """Get current dashboard metrics with caching"""
        try:
            # Check cache first
            if self.metrics_cache:
                cache_age = (datetime.utcnow() - self.last_metrics_update).total_seconds()
                if cache_age < self.cache_ttl:
                    if session_id and session_id in self.sessions:
                        # Apply session-specific filters to cached metrics
                        filters = self.sessions[session_id].filters
                        return await self.dashboard_agent.get_filtered_metrics(filters)
                    else:
                        return self.metrics_cache
            
            # Cache miss or expired, get fresh metrics
            if session_id and session_id in self.sessions:
                # Apply session-specific filters
                filters = self.sessions[session_id].filters
                return await self.dashboard_agent.get_filtered_metrics(filters)
            else:
                return self.dashboard_agent.state.metrics
                
        except Exception as e:
            logger.error(f"Failed to get metrics: {e}")
            raise
    
    async def get_realtime_metrics(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Get enhanced real-time metrics with additional context"""
        try:
            metrics = await self.get_metrics(session_id)
            metrics_data = metrics.model_dump()
            
            # Add real-time specific data
            realtime_data = {
                "timestamp": datetime.utcnow().isoformat(),
                "last_update": self.last_metrics_update.isoformat(),
                "update_frequency": self.config.refresh_interval,
                "cache_status": "fresh" if self.metrics_cache else "stale",
                "websocket_connections": 0,
                "system_status": "healthy"
            }
            
            # Add WebSocket connection stats if available
            if self.websocket_manager:
                stats = await self.websocket_manager.get_connection_stats()
                realtime_data["websocket_connections"] = stats["total_connections"]
                realtime_data["connection_details"] = stats["connection_details"]
            
            # Add system health information
            if hasattr(self.dashboard_agent, 'get_system_health'):
                realtime_data["system_health"] = await self.dashboard_agent.get_system_health()
            
            metrics_data["realtime"] = realtime_data
            return metrics_data
            
        except Exception as e:
            logger.error(f"Failed to get real-time metrics: {e}")
            raise
    
    async def create_session(self, user_id: Optional[str] = None) -> str:
        """Create a new dashboard session"""
        try:
            session_id = f"session_{datetime.utcnow().timestamp()}_{user_id or 'anonymous'}"
            
            session = DashboardSession(
                session_id=session_id,
                user_id=user_id,
                connected_at=datetime.utcnow(),
                last_activity=datetime.utcnow()
            )
            
            self.sessions[session_id] = session
            self.active_sessions.add(session_id)
            
            logger.info(f"Created dashboard session {session_id} for user {user_id}")
            return session_id
            
        except Exception as e:
            logger.error(f"Failed to create session: {e}")
            raise
    
    async def remove_session(self, session_id: str):
        """Remove a dashboard session"""
        await self._remove_session(session_id)
    
    async def _remove_session(self, session_id: str):
        """Internal method to remove a session"""
        try:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                session.is_active = False
                del self.sessions[session_id]
            
            if session_id in self.active_sessions:
                self.active_sessions.remove(session_id)
            
            logger.info(f"Removed dashboard session {session_id}")
            
        except Exception as e:
            logger.error(f"Error removing session {session_id}: {e}")
    
    async def update_session_filters(self, session_id: str, filters: DashboardFilter):
        """Update filters for a specific session"""
        try:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                session.filters = filters
                session.last_activity = datetime.utcnow()
                
                logger.info(f"Updated filters for session {session_id}")
            else:
                raise ValueError(f"Session {session_id} not found")
                
        except Exception as e:
            logger.error(f"Failed to update session filters: {e}")
            raise
    
    async def create_intervention(self, intervention: Intervention) -> str:
        """Create a new intervention"""
        try:
            # Generate unique ID if not provided
            if not intervention.id:
                intervention.id = f"intervention_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{len(self.pending_interventions)}"
            
            # Set initial status
            intervention.status = InterventionStatus.PENDING
            intervention.requested_at = datetime.utcnow()
            
            # Store intervention
            self.pending_interventions[intervention.id] = intervention
            
            # Save to persistent storage
            await self._save_interventions()
            
            logger.info(f"Created intervention {intervention.id}: {intervention.title}")
            return intervention.id
            
        except Exception as e:
            logger.error(f"Failed to create intervention: {e}")
            raise
    
    async def execute_intervention(self, intervention_id: str, executor_id: str) -> bool:
        """Execute a pending intervention"""
        try:
            if intervention_id not in self.pending_interventions:
                logger.error(f"Intervention {intervention_id} not found")
                return False
            
            intervention = self.pending_interventions[intervention_id]
            
            # Update status
            intervention.status = InterventionStatus.IN_PROGRESS
            intervention.completed_by = executor_id
            
            # Execute the intervention logic
            success = await self._execute_intervention_logic(intervention)
            
            # Update final status
            if success:
                intervention.status = InterventionStatus.COMPLETED
                intervention.completed_at = datetime.utcnow()
                intervention.result = {"success": True, "executed_at": intervention.completed_at.isoformat()}
            else:
                intervention.status = InterventionStatus.FAILED
                intervention.completed_at = datetime.utcnow()
                intervention.result = {"success": False, "executed_at": intervention.completed_at.isoformat()}
            
            # Move to completed interventions
            self.completed_interventions.append(intervention)
            del self.pending_interventions[intervention_id]
            
            # Save to persistent storage
            await self._save_interventions()
            
            logger.info(f"Executed intervention {intervention_id}: {intervention.title} - Success: {success}")
            return success
            
        except Exception as e:
            logger.error(f"Failed to execute intervention {intervention_id}: {e}")
            return False
    
    async def _execute_intervention_logic(self, intervention: Intervention) -> bool:
        """Execute the logic for a specific intervention type"""
        try:
            if intervention.type == InterventionType.TASK_PRIORITY_CHANGE:
                return await self._change_task_priority(intervention)
            elif intervention.type == InterventionType.SCOPE_ADJUSTMENT:
                return await self._adjust_scope(intervention)
            elif intervention.type == InterventionType.AGENT_REASSIGNMENT:
                return await self._reassign_agent(intervention)
            elif intervention.type == InterventionType.WORKFLOW_PAUSE:
                return await self._pause_workflow(intervention)
            elif intervention.type == InterventionType.WORKFLOW_RESUME:
                return await self._resume_workflow(intervention)
            elif intervention.type == InterventionType.WORKFLOW_CANCEL:
                return await self._cancel_workflow(intervention)
            elif intervention.type == InterventionType.SYSTEM_CONFIGURATION:
                return await self._update_system_config(intervention)
            else:
                logger.warning(f"Unknown intervention type: {intervention.type}")
                return False
                
        except Exception as e:
            logger.error(f"Error executing intervention logic: {e}")
            return False
    
    async def _change_task_priority(self, intervention: Intervention) -> bool:
        """Change task priority"""
        try:
            task_id = intervention.parameters.get("task_id")
            new_priority = intervention.parameters.get("priority")
            
            if not task_id or not new_priority:
                intervention.error_message = "Missing task_id or priority parameter"
                return False
            
            if not self.progress_tracker:
                intervention.error_message = "Progress tracker not available"
                return False
            
            # Update task priority in progress tracker
            success = await self.progress_tracker.update_task_priority(task_id, new_priority)
            
            if success:
                intervention.result = {
                    "task_id": task_id,
                    "old_priority": intervention.parameters.get("old_priority"),
                    "new_priority": new_priority,
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Changed priority of task {task_id} to {new_priority}")
            else:
                intervention.error_message = f"Failed to update task {task_id} priority"
            
            return success
            
        except Exception as e:
            logger.error(f"Error changing task priority: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _adjust_scope(self, intervention: Intervention) -> bool:
        """Adjust project scope"""
        try:
            scope_changes = intervention.parameters.get("scope_changes", {})
            scope_type = intervention.parameters.get("scope_type", "requirements")
            
            if not scope_changes:
                intervention.error_message = "No scope changes specified"
                return False
            
            if not self.hierarchical_orchestrator:
                intervention.error_message = "Hierarchical orchestrator not available"
                return False
            
            # Apply scope changes based on type
            if scope_type == "requirements":
                success = await self.hierarchical_orchestrator.update_project_requirements(scope_changes)
            elif scope_type == "tasks":
                success = await self.hierarchical_orchestrator.update_project_tasks(scope_changes)
            elif scope_type == "timeline":
                success = await self.hierarchical_orchestrator.update_project_timeline(scope_changes)
            else:
                intervention.error_message = f"Unknown scope type: {scope_type}"
                return False
            
            if success:
                intervention.result = {
                    "scope_type": scope_type,
                    "scope_changes": scope_changes,
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Adjusted project scope ({scope_type}): {scope_changes}")
            else:
                intervention.error_message = f"Failed to adjust scope for type {scope_type}"
            
            return success
            
        except Exception as e:
            logger.error(f"Error adjusting scope: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _reassign_agent(self, intervention: Intervention) -> bool:
        """Reassign agent to task"""
        try:
            task_id = intervention.parameters.get("task_id")
            new_agent_id = intervention.parameters.get("agent_id")
            
            if not task_id or not new_agent_id:
                intervention.error_message = "Missing task_id or agent_id parameter"
                return False
            
            if not self.progress_tracker or not self.agent_registry:
                intervention.error_message = "Progress tracker or agent registry not available"
                return False
            
            # Verify agent exists and is available
            agent_info = await self.agent_registry.get_agent(new_agent_id)
            if not agent_info:
                intervention.error_message = f"Agent {new_agent_id} not found"
                return False
            
            # Update task assignment in progress tracker
            success = await self.progress_tracker.reassign_task(task_id, new_agent_id)
            
            if success:
                intervention.result = {
                    "task_id": task_id,
                    "old_agent_id": intervention.parameters.get("old_agent_id"),
                    "new_agent_id": new_agent_id,
                    "agent_info": agent_info,
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Reassigned task {task_id} to agent {new_agent_id}")
            else:
                intervention.error_message = f"Failed to reassign task {task_id} to agent {new_agent_id}"
            
            return success
            
        except Exception as e:
            logger.error(f"Error reassigning agent: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _pause_workflow(self, intervention: Intervention) -> bool:
        """Pause a workflow"""
        try:
            workflow_id = intervention.parameters.get("workflow_id")
            
            if not workflow_id:
                intervention.error_message = "Missing workflow_id parameter"
                return False
            
            if not self.hierarchical_orchestrator:
                intervention.error_message = "Hierarchical orchestrator not available"
                return False
            
            # Pause workflow in hierarchical orchestrator
            success = await self.hierarchical_orchestrator.pause_workflow(workflow_id)
            
            if success:
                intervention.result = {
                    "workflow_id": workflow_id,
                    "action": "pause",
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Paused workflow {workflow_id}")
            else:
                intervention.error_message = f"Failed to pause workflow {workflow_id}"
            
            return success
            
        except Exception as e:
            logger.error(f"Error pausing workflow: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _resume_workflow(self, intervention: Intervention) -> bool:
        """Resume a workflow"""
        try:
            workflow_id = intervention.parameters.get("workflow_id")
            
            if not workflow_id:
                intervention.error_message = "Missing workflow_id parameter"
                return False
            
            if not self.hierarchical_orchestrator:
                intervention.error_message = "Hierarchical orchestrator not available"
                return False
            
            # Resume workflow in hierarchical orchestrator
            success = await self.hierarchical_orchestrator.resume_workflow(workflow_id)
            
            if success:
                intervention.result = {
                    "workflow_id": workflow_id,
                    "action": "resume",
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Resumed workflow {workflow_id}")
            else:
                intervention.error_message = f"Failed to resume workflow {workflow_id}"
            
            return success
            
        except Exception as e:
            logger.error(f"Error resuming workflow: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _cancel_workflow(self, intervention: Intervention) -> bool:
        """Cancel a workflow"""
        try:
            workflow_id = intervention.parameters.get("workflow_id")
            
            if not workflow_id:
                intervention.error_message = "Missing workflow_id parameter"
                return False
            
            if not self.hierarchical_orchestrator:
                intervention.error_message = "Hierarchical orchestrator not available"
                return False
            
            # Cancel workflow in hierarchical orchestrator
            success = await self.hierarchical_orchestrator.cancel_workflow(workflow_id)
            
            if success:
                intervention.result = {
                    "workflow_id": workflow_id,
                    "action": "cancel",
                    "updated_at": datetime.utcnow().isoformat()
                }
                logger.info(f"Cancelled workflow {workflow_id}")
            else:
                intervention.error_message = f"Failed to cancel workflow {workflow_id}"
            
            return success
            
        except Exception as e:
            logger.error(f"Error cancelling workflow: {e}")
            intervention.error_message = str(e)
            return False
    
    async def _update_system_config(self, intervention: Intervention) -> bool:
        """Update system configuration"""
        try:
            config_updates = intervention.parameters.get("config_updates", {})
            
            if not config_updates:
                intervention.error_message = "No configuration updates specified"
                return False
            
            # Update dashboard configuration
            for key, value in config_updates.items():
                if hasattr(self.config, key):
                    setattr(self.config, key, value)
            
            intervention.result = {
                "config_updates": config_updates,
                "updated_at": datetime.utcnow().isoformat()
            }
            logger.info(f"Updated system configuration: {config_updates}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating system config: {e}")
            intervention.error_message = str(e)
            return False
    
    async def get_pending_interventions(self) -> List[Intervention]:
        """Get list of pending interventions"""
        return list(self.pending_interventions.values())
    
    async def get_completed_interventions(self, limit: int = 50) -> List[Intervention]:
        """Get list of completed interventions"""
        return self.completed_interventions[-limit:]
    
    async def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific session"""
        try:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                return {
                    "session_id": session.session_id,
                    "user_id": session.user_id,
                    "connected_at": session.connected_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "is_active": session.is_active,
                    "filters": session.filters.model_dump()
                }
            return None
            
        except Exception as e:
            logger.error(f"Failed to get session info: {e}")
            return None
    
    async def get_workflow_status(self) -> Dict[str, Any]:
        """Get overall workflow status"""
        return {
            "is_running": self.is_running,
            "active_sessions": len(self.active_sessions),
            "total_sessions": len(self.sessions),
            "pending_interventions": len(self.pending_interventions),
            "completed_interventions": len(self.completed_interventions),
            "last_metrics_update": self.last_metrics_update.isoformat(),
            "data_source_status": await self.dashboard_agent.get_data_source_status()
        }

    async def export_metrics_csv(self) -> str:
        """Export metrics as CSV"""
        try:
            metrics = await self.get_metrics()
            
            # Create CSV content
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write project summary
            writer.writerow(["Project Summary"])
            writer.writerow(["Project ID", metrics.project_summary.project_id])
            writer.writerow(["Project Name", metrics.project_summary.project_name])
            writer.writerow(["Status", metrics.project_summary.status])
            writer.writerow(["Total Tasks", metrics.project_summary.total_tasks])
            writer.writerow(["Completed Tasks", metrics.project_summary.completed_tasks])
            writer.writerow(["In Progress Tasks", metrics.project_summary.in_progress_tasks])
            writer.writerow(["Failed Tasks", metrics.project_summary.failed_tasks])
            writer.writerow(["Overall Progress", f"{metrics.project_summary.overall_progress}%"])
            writer.writerow([])
            
            # Write task summaries
            writer.writerow(["Task Details"])
            writer.writerow(["Task ID", "Description", "Status", "Progress", "Assigned Agent", "Priority", "Created At", "Updated At"])
            for task in metrics.task_summaries:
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
            for perf in metrics.performance_summaries:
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
            for resource in metrics.resource_summaries:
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
            writer.writerow(["Total Alerts", metrics.alert_summary.total_alerts])
            writer.writerow(["Critical Alerts", metrics.alert_summary.critical_alerts])
            writer.writerow(["Error Alerts", metrics.alert_summary.error_alerts])
            writer.writerow(["Warning Alerts", metrics.alert_summary.warning_alerts])
            writer.writerow(["Active Alerts", metrics.alert_summary.active_alerts])
            writer.writerow([])
            
            # Write recent interventions
            writer.writerow(["Recent Interventions"])
            writer.writerow(["ID", "Type", "Title", "Status", "Requested By", "Requested At", "Completed At"])
            for intervention in metrics.recent_interventions:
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

    async def _save_interventions(self):
        """Save interventions to persistent storage"""
        try:
            # Prepare data for storage
            storage_data = {
                "project_id": self.project_id,
                "last_updated": datetime.utcnow().isoformat(),
                "pending_interventions": {},
                "completed_interventions": []
            }
            
            # Convert pending interventions to dict
            for intervention_id, intervention in self.pending_interventions.items():
                storage_data["pending_interventions"][intervention_id] = intervention.model_dump()
            
            # Convert completed interventions to list
            for intervention in self.completed_interventions:
                storage_data["completed_interventions"].append(intervention.model_dump())
            
            # Save to file
            self.intervention_storage_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.intervention_storage_file, 'w') as f:
                json.dump(storage_data, f, indent=2, default=str)
            
            logger.debug(f"Saved {len(self.pending_interventions)} pending and {len(self.completed_interventions)} completed interventions")
            
        except Exception as e:
            logger.error(f"Failed to save interventions: {e}")
            raise
    
    async def _load_interventions(self):
        """Load interventions from persistent storage"""
        try:
            if not self.intervention_storage_file.exists():
                logger.info(f"No existing intervention storage found at {self.intervention_storage_file}")
                return
            
            # Load from file
            with open(self.intervention_storage_file, 'r') as f:
                storage_data = json.load(f)
            
            # Validate project ID
            if storage_data.get("project_id") != self.project_id:
                logger.warning(f"Project ID mismatch in intervention storage: expected {self.project_id}, got {storage_data.get('project_id')}")
                return
            
            # Load pending interventions
            self.pending_interventions.clear()
            for intervention_id, intervention_data in storage_data.get("pending_interventions", {}).items():
                try:
                    # Convert datetime strings back to datetime objects
                    if "requested_at" in intervention_data:
                        intervention_data["requested_at"] = datetime.fromisoformat(intervention_data["requested_at"])
                    if "completed_at" in intervention_data and intervention_data["completed_at"]:
                        intervention_data["completed_at"] = datetime.fromisoformat(intervention_data["completed_at"])
                    
                    intervention = Intervention(**intervention_data)
                    self.pending_interventions[intervention_id] = intervention
                except Exception as e:
                    logger.warning(f"Failed to load pending intervention {intervention_id}: {e}")
            
            # Load completed interventions
            self.completed_interventions.clear()
            for intervention_data in storage_data.get("completed_interventions", []):
                try:
                    # Convert datetime strings back to datetime objects
                    if "requested_at" in intervention_data:
                        intervention_data["requested_at"] = datetime.fromisoformat(intervention_data["requested_at"])
                    if "completed_at" in intervention_data and intervention_data["completed_at"]:
                        intervention_data["completed_at"] = datetime.fromisoformat(intervention_data["completed_at"])
                    
                    intervention = Intervention(**intervention_data)
                    self.completed_interventions.append(intervention)
                except Exception as e:
                    logger.warning(f"Failed to load completed intervention: {e}")
            
            logger.info(f"Loaded {len(self.pending_interventions)} pending and {len(self.completed_interventions)} completed interventions")
            
        except Exception as e:
            logger.error(f"Failed to load interventions: {e}")
            # Don't raise here to allow the system to continue with empty intervention lists
    
    async def _save_sessions(self):
        """Save session data to persistent storage"""
        try:
            session_storage_file = Path(f"data/sessions_{self.project_id}.json")
            session_storage_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Prepare session data for storage
            session_data = {
                "project_id": self.project_id,
                "last_updated": datetime.utcnow().isoformat(),
                "sessions": {}
            }
            
            # Convert sessions to dict
            for session_id, session in self.sessions.items():
                session_data["sessions"][session_id] = {
                    "session_id": session.session_id,
                    "user_id": session.user_id,
                    "connected_at": session.connected_at.isoformat(),
                    "last_activity": session.last_activity.isoformat(),
                    "is_active": session.is_active,
                    "filters": session.filters.model_dump()
                }
            
            # Save to file
            with open(session_storage_file, 'w') as f:
                json.dump(session_data, f, indent=2, default=str)
            
            logger.debug(f"Saved {len(self.sessions)} sessions")
            
        except Exception as e:
            logger.error(f"Failed to save sessions: {e}")
            # Don't raise here to avoid disrupting the main workflow
    
    async def _load_sessions(self):
        """Load session data from persistent storage"""
        try:
            session_storage_file = Path(f"data/sessions_{self.project_id}.json")
            
            if not session_storage_file.exists():
                logger.info(f"No existing session storage found at {session_storage_file}")
                return
            
            # Load from file
            with open(session_storage_file, 'r') as f:
                session_data = json.load(f)
            
            # Validate project ID
            if session_data.get("project_id") != self.project_id:
                logger.warning(f"Project ID mismatch in session storage: expected {self.project_id}, got {session_data.get('project_id')}")
                return
            
            # Load sessions
            self.sessions.clear()
            for session_id, session_data_dict in session_data.get("sessions", {}).items():
                try:
                    # Convert datetime strings back to datetime objects
                    session_data_dict["connected_at"] = datetime.fromisoformat(session_data_dict["connected_at"])
                    session_data_dict["last_activity"] = datetime.fromisoformat(session_data_dict["last_activity"])
                    
                    # Create session object
                    session = DashboardSession(
                        session_id=session_data_dict["session_id"],
                        user_id=session_data_dict["user_id"],
                        connected_at=session_data_dict["connected_at"],
                        last_activity=session_data_dict["last_activity"],
                        is_active=session_data_dict["is_active"],
                        filters=DashboardFilter(**session_data_dict["filters"])
                    )
                    
                    self.sessions[session_id] = session
                    if session.is_active:
                        self.active_sessions.add(session_id)
                        
                except Exception as e:
                    logger.warning(f"Failed to load session {session_id}: {e}")
            
            logger.info(f"Loaded {len(self.sessions)} sessions ({len(self.active_sessions)} active)")
            
        except Exception as e:
            logger.error(f"Failed to load sessions: {e}")
            # Don't raise here to allow the system to continue with empty session lists
    
    async def _cleanup_inactive_sessions(self):
        """Clean up inactive sessions"""
        try:
            current_time = datetime.utcnow()
            inactive_timeout = timedelta(hours=24)  # 24 hour timeout for inactive sessions
            
            sessions_to_remove = []
            for session_id, session in self.sessions.items():
                if not session.is_active:
                    sessions_to_remove.append(session_id)
                elif current_time - session.last_activity > inactive_timeout:
                    logger.info(f"Marking session {session_id} as inactive due to timeout")
                    session.is_active = False
                    sessions_to_remove.append(session_id)
            
            # Remove inactive sessions
            for session_id in sessions_to_remove:
                await self._remove_session(session_id)
            
            if sessions_to_remove:
                logger.info(f"Cleaned up {len(sessions_to_remove)} inactive sessions")
                
        except Exception as e:
            logger.error(f"Error during session cleanup: {e}")
    
    async def _periodic_session_save(self):
        """Periodically save session data"""
        try:
            current_time = datetime.utcnow()
            save_interval = timedelta(minutes=5)  # Save every 5 minutes
            
            if current_time - self.last_session_save > save_interval:
                await self._save_sessions()
                self.last_session_save = current_time
                logger.debug("Performed periodic session save")
                
        except Exception as e:
            logger.error(f"Error during periodic session save: {e}") 
                
        except Exception as e:
            logger.error(f"Error during periodic session save: {e}") 
    
    # Reporting and Analytics Methods
    
    async def generate_report(self, report_request: 'ReportRequest', user_id: str = "system") -> str:
        """Generate a comprehensive report"""
        try:
            return await self.reporting_engine.generate_report(report_request, user_id)
        except Exception as e:
            logger.error(f"Failed to generate report: {e}")
            raise
    
    async def get_report_status(self, job_id: str) -> Optional['ReportJob']:
        """Get the status of a report generation job"""
        try:
            return await self.reporting_engine.get_job_status(job_id)
        except Exception as e:
            logger.error(f"Failed to get report status: {e}")
            return None
    
    async def get_report_result(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get the result of a completed report"""
        try:
            return await self.reporting_engine.get_job_result(job_id)
        except Exception as e:
            logger.error(f"Failed to get report result: {e}")
            return None
    
    async def cancel_report(self, job_id: str) -> bool:
        """Cancel a running report generation job"""
        try:
            return await self.reporting_engine.cancel_job(job_id)
        except Exception as e:
            logger.error(f"Failed to cancel report: {e}")
            return False
    
    async def get_report_history(self, limit: int = 50) -> List['ReportJob']:
        """Get recent report generation history"""
        try:
            return await self.reporting_engine.get_report_history(limit)
        except Exception as e:
            logger.error(f"Failed to get report history: {e}")
            return []
    
    async def export_comprehensive_report(self, format: str = "json", period: str = "daily") -> str:
        """Export a comprehensive report in the specified format"""
        try:
            from ..models.reporting import ReportRequest, ReportType, ReportFormat, ReportPeriod
            
            # Create report request
            request = ReportRequest(
                report_type=ReportType.COMPREHENSIVE,
                format=ReportFormat(format),
                period=ReportPeriod(period),
                include_recommendations=True,
                include_forecasts=True
            )
            
            # Generate report
            job_id = await self.generate_report(request)
            
            # Wait for completion (with timeout)
            import asyncio
            timeout = 30  # 30 seconds timeout
            start_time = datetime.utcnow()
            
            while (datetime.utcnow() - start_time).total_seconds() < timeout:
                job = await self.get_report_status(job_id)
                if job and job.status.value in ["completed", "failed", "cancelled"]:
                    break
                await asyncio.sleep(1)
            
            # Get result
            result = await self.get_report_result(job_id)
            if result:
                return result["report"]
            else:
                raise Exception("Report generation failed or timed out")
                
        except Exception as e:
            logger.error(f"Failed to export comprehensive report: {e}")
            raise
    
    async def get_analytics_summary(self) -> Dict[str, Any]:
        """Get a summary of analytics data"""
        try:
            # Get current metrics
            metrics = await self.get_metrics()
            
            # Calculate analytics
            analytics = {
                "project_health": self._calculate_project_health(metrics),
                "performance_metrics": self._calculate_performance_metrics(metrics),
                "resource_utilization": self._calculate_resource_utilization(metrics),
                "task_analytics": self._calculate_task_analytics(metrics),
                "intervention_analytics": self._calculate_intervention_analytics(),
                "session_analytics": await self._get_session_statistics(),
                "trends": self._calculate_trends(metrics),
                "recommendations": self._generate_recommendations(metrics)
            }
            
            return analytics
            
        except Exception as e:
            logger.error(f"Failed to get analytics summary: {e}")
            return {}
    
    def _calculate_project_health(self, metrics: DashboardMetrics) -> Dict[str, Any]:
        """Calculate overall project health score"""
        try:
            # Calculate health based on multiple factors
            health_factors = {
                "task_completion_rate": metrics.project_summary.completed_tasks / max(metrics.project_summary.total_tasks, 1),
                "progress_rate": metrics.project_summary.overall_progress / 100.0,
                "alert_health": 1.0 - (metrics.alert_summary.critical_alerts / max(metrics.alert_summary.total_alerts, 1)),
                "intervention_health": 1.0 - (len(self.pending_interventions) / max(len(self.completed_interventions) + len(self.pending_interventions), 1))
            }
            
            # Calculate weighted average
            weights = {
                "task_completion_rate": 0.4,
                "progress_rate": 0.3,
                "alert_health": 0.2,
                "intervention_health": 0.1
            }
            
            overall_health = sum(health_factors[factor] * weights[factor] for factor in health_factors)
            
            # Determine health status
            if overall_health >= 0.8:
                status = "excellent"
            elif overall_health >= 0.6:
                status = "good"
            elif overall_health >= 0.4:
                status = "fair"
            else:
                status = "poor"
            
            return {
                "overall_score": overall_health,
                "status": status,
                "factors": health_factors,
                "last_updated": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error calculating project health: {e}")
            return {"overall_score": 0.0, "status": "unknown", "factors": {}, "last_updated": datetime.utcnow().isoformat()}
    
    def _calculate_performance_metrics(self, metrics: DashboardMetrics) -> Dict[str, Any]:
        """Calculate performance metrics"""
        try:
            if not metrics.performance_summaries:
                return {"average_response_time": 0, "overall_throughput": 0, "error_rate": 0}
            
            total_response_time = 0
            total_throughput = 0
            total_error_rate = 0
            valid_components = 0
            
            for perf in metrics.performance_summaries:
                if perf.response_time_avg is not None:
                    total_response_time += perf.response_time_avg
                    valid_components += 1
                if perf.throughput is not None:
                    total_throughput += perf.throughput
                if perf.error_rate is not None:
                    total_error_rate += perf.error_rate
            
            return {
                "average_response_time": total_response_time / max(valid_components, 1),
                "overall_throughput": total_throughput,
                "error_rate": total_error_rate / max(len(metrics.performance_summaries), 1),
                "component_count": len(metrics.performance_summaries)
            }
            
        except Exception as e:
            logger.error(f"Error calculating performance metrics: {e}")
            return {"average_response_time": 0, "overall_throughput": 0, "error_rate": 0}
    
    def _calculate_resource_utilization(self, metrics: DashboardMetrics) -> Dict[str, Any]:
        """Calculate resource utilization metrics"""
        try:
            if not metrics.resource_summaries:
                return {"average_utilization": 0, "critical_resources": 0, "healthy_resources": 0}
            
            total_utilization = 0
            critical_resources = 0
            healthy_resources = 0
            
            for resource in metrics.resource_summaries:
                total_utilization += resource.usage_percentage
                if resource.usage_percentage >= 90:
                    critical_resources += 1
                elif resource.usage_percentage < 75:
                    healthy_resources += 1
            
            return {
                "average_utilization": total_utilization / len(metrics.resource_summaries),
                "critical_resources": critical_resources,
                "healthy_resources": healthy_resources,
                "total_resources": len(metrics.resource_summaries)
            }
            
        except Exception as e:
            logger.error(f"Error calculating resource utilization: {e}")
            return {"average_utilization": 0, "critical_resources": 0, "healthy_resources": 0}
    
    def _calculate_task_analytics(self, metrics: DashboardMetrics) -> Dict[str, Any]:
        """Calculate task analytics"""
        try:
            tasks = metrics.task_summaries
            if not tasks:
                return {"success_rate": 0, "average_progress": 0, "agent_distribution": {}}
            
            # Calculate success rate
            completed_tasks = len([t for t in tasks if t.status.value == "completed"])
            success_rate = completed_tasks / len(tasks)
            
            # Calculate average progress
            total_progress = sum(t.progress for t in tasks)
            average_progress = total_progress / len(tasks)
            
            # Calculate agent distribution
            agent_distribution = {}
            for task in tasks:
                agent = task.assigned_agent or "unassigned"
                agent_distribution[agent] = agent_distribution.get(agent, 0) + 1
            
            return {
                "success_rate": success_rate,
                "average_progress": average_progress,
                "agent_distribution": agent_distribution,
                "total_tasks": len(tasks),
                "completed_tasks": completed_tasks
            }
            
        except Exception as e:
            logger.error(f"Error calculating task analytics: {e}")
            return {"success_rate": 0, "average_progress": 0, "agent_distribution": {}}
    
    def _calculate_intervention_analytics(self) -> Dict[str, Any]:
        """Calculate intervention analytics"""
        try:
            total_interventions = len(self.completed_interventions) + len(self.pending_interventions)
            if total_interventions == 0:
                return {"success_rate": 0, "average_resolution_time": 0, "type_distribution": {}}
            
            # Calculate success rate
            successful_interventions = len([i for i in self.completed_interventions if i.status.value == "completed"])
            success_rate = successful_interventions / len(self.completed_interventions) if self.completed_interventions else 0
            
            # Calculate type distribution
            type_distribution = {}
            for intervention in self.completed_interventions + list(self.pending_interventions.values()):
                intervention_type = intervention.type
                type_distribution[intervention_type] = type_distribution.get(intervention_type, 0) + 1
            
            return {
                "success_rate": success_rate,
                "type_distribution": type_distribution,
                "total_interventions": total_interventions,
                "pending_interventions": len(self.pending_interventions),
                "completed_interventions": len(self.completed_interventions)
            }
            
        except Exception as e:
            logger.error(f"Error calculating intervention analytics: {e}")
            return {"success_rate": 0, "average_resolution_time": 0, "type_distribution": {}}
    
    def _calculate_trends(self, metrics: DashboardMetrics) -> Dict[str, Any]:
        """Calculate trends (placeholder for future implementation)"""
        try:
            # This would analyze historical data to identify trends
            # For now, return basic trend indicators
            return {
                "progress_trend": "stable",
                "performance_trend": "stable",
                "resource_trend": "stable",
                "alert_trend": "stable"
            }
            
        except Exception as e:
            logger.error(f"Error calculating trends: {e}")
            return {"progress_trend": "unknown", "performance_trend": "unknown", "resource_trend": "unknown", "alert_trend": "unknown"}
    
    def _generate_recommendations(self, metrics: DashboardMetrics) -> List[str]:
        """Generate recommendations based on current metrics"""
        try:
            recommendations = []
            
            # Task-related recommendations
            if metrics.project_summary.failed_tasks > metrics.project_summary.total_tasks * 0.1:
                recommendations.append("High task failure rate detected - review task complexity and agent assignments")
            
            if metrics.project_summary.blocked_tasks > metrics.project_summary.total_tasks * 0.2:
                recommendations.append("High number of blocked tasks - review dependencies and resource allocation")
            
            # Performance recommendations
            if metrics.alert_summary.critical_alerts > 0:
                recommendations.append("Critical alerts detected - implement immediate fixes and monitoring")
            
            # Resource recommendations
            for resource in metrics.resource_summaries:
                if resource.usage_percentage >= 90:
                    recommendations.append(f"Critical resource usage in {resource.resource_type} - immediate scaling required")
                elif resource.usage_percentage >= 75:
                    recommendations.append(f"High resource usage in {resource.resource_type} - monitor closely")
            
            # Intervention recommendations
            if len(self.pending_interventions) > 5:
                recommendations.append("High number of pending interventions - review automation opportunities")
            
            return recommendations[:5]  # Limit to top 5 recommendations
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            return [] 

    async def _get_session_statistics(self) -> Dict[str, Any]:
        """Get session statistics for performance monitoring"""
        try:
            active_sessions = len([s for s in self.sessions.values() if s.is_active])
            total_sessions = len(self.sessions)
            
            # Calculate session performance metrics
            session_durations = []
            for session in self.sessions.values():
                if session.last_activity and session.connected_at:
                    duration = (session.last_activity - session.connected_at).total_seconds()
                    session_durations.append(duration)
            
            avg_session_duration = sum(session_durations) / len(session_durations) if session_durations else 0
            
            return {
                "active_sessions": active_sessions,
                "total_sessions": total_sessions,
                "average_session_duration": avg_session_duration,
                "session_performance": {
                    "fast_sessions": len([d for d in session_durations if d < 300]),  # < 5 minutes
                    "medium_sessions": len([d for d in session_durations if 300 <= d < 1800]),  # 5-30 minutes
                    "long_sessions": len([d for d in session_durations if d >= 1800])  # > 30 minutes
                }
            }
        except Exception as e:
            logger.error(f"Failed to get session statistics: {e}")
            return {}

    async def optimize_dashboard_performance(self) -> Dict[str, Any]:
        """Optimize dashboard performance by implementing caching and resource management"""
        try:
            optimization_results = {
                "cache_optimization": {},
                "resource_cleanup": {},
                "performance_metrics": {}
            }
            
            # Cache optimization
            if self.metrics_cache:
                cache_age = (datetime.utcnow() - self.last_metrics_update).total_seconds()
                if cache_age > self.cache_ttl:
                    # Refresh cache
                    await self.dashboard_agent.refresh_metrics()
                    self.metrics_cache = self.dashboard_agent.state.metrics
                    self.last_metrics_update = datetime.utcnow()
                    optimization_results["cache_optimization"]["cache_refreshed"] = True
                else:
                    optimization_results["cache_optimization"]["cache_fresh"] = True
                    optimization_results["cache_optimization"]["cache_age_seconds"] = cache_age
            
            # Resource cleanup
            cleanup_count = await self._cleanup_inactive_sessions()
            optimization_results["resource_cleanup"]["sessions_cleaned"] = cleanup_count
            
            # Performance metrics
            optimization_results["performance_metrics"] = {
                "active_sessions": len(self.active_sessions),
                "pending_interventions": len(self.pending_interventions),
                "completed_interventions": len(self.completed_interventions),
                "cache_size_bytes": len(str(self.metrics_cache.model_dump())) if self.metrics_cache else 0
            }
            
            logger.info(f"Dashboard performance optimization completed: {optimization_results}")
            return optimization_results
            
        except Exception as e:
            logger.error(f"Failed to optimize dashboard performance: {e}")
            return {"error": str(e)}

    async def get_dashboard_customization_options(self) -> Dict[str, Any]:
        """Get available dashboard customization options"""
        try:
            return {
                "themes": {
                    "light": {
                        "name": "Light Theme",
                        "description": "Clean, bright interface",
                        "colors": {
                            "primary": "#3B82F6",
                            "secondary": "#6B7280",
                            "background": "#F9FAFB",
                            "surface": "#FFFFFF"
                        }
                    },
                    "dark": {
                        "name": "Dark Theme",
                        "description": "Dark mode for reduced eye strain",
                        "colors": {
                            "primary": "#60A5FA",
                            "secondary": "#9CA3AF",
                            "background": "#111827",
                            "surface": "#1F2937"
                        }
                    },
                    "high_contrast": {
                        "name": "High Contrast",
                        "description": "High contrast for accessibility",
                        "colors": {
                            "primary": "#000000",
                            "secondary": "#FFFFFF",
                            "background": "#FFFFFF",
                            "surface": "#000000"
                        }
                    }
                },
                "layouts": {
                    "default": {
                        "name": "Default Layout",
                        "description": "Standard dashboard layout",
                        "sections": ["project_summary", "tasks", "performance", "alerts", "interventions"]
                    },
                    "compact": {
                        "name": "Compact Layout",
                        "description": "Space-efficient layout",
                        "sections": ["project_summary", "tasks", "alerts"]
                    },
                    "detailed": {
                        "name": "Detailed Layout",
                        "description": "Comprehensive view with all sections",
                        "sections": ["project_summary", "tasks", "performance", "resources", "alerts", "interventions", "system_health"]
                    }
                },
                "refresh_intervals": {
                    "realtime": {"value": 5, "name": "Real-time (5s)"},
                    "fast": {"value": 15, "name": "Fast (15s)"},
                    "normal": {"value": 30, "name": "Normal (30s)"},
                    "slow": {"value": 60, "name": "Slow (60s)"},
                    "manual": {"value": 0, "name": "Manual refresh only"}
                },
                "export_formats": ["json", "csv", "html", "markdown"],
                "notification_preferences": {
                    "alerts": ["critical", "error", "warning", "info"],
                    "interventions": ["pending", "completed", "failed"],
                    "performance": ["threshold_exceeded", "resource_low", "system_health"]
                }
            }
        except Exception as e:
            logger.error(f"Failed to get dashboard customization options: {e}")
            return {"error": str(e)}

    async def apply_dashboard_customization(self, customization: Dict[str, Any]) -> bool:
        """Apply dashboard customization settings"""
        try:
            # Apply theme
            if "theme" in customization:
                self.config.theme = customization["theme"]
            
            # Apply refresh interval
            if "refresh_interval" in customization:
                self.config.refresh_interval = customization["refresh_interval"]
            
            # Apply layout preferences
            if "layout" in customization:
                # Store layout preference in session or config
                pass
            
            # Apply notification preferences
            if "notifications" in customization:
                # Store notification preferences
                pass
            
            logger.info(f"Applied dashboard customization: {customization}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to apply dashboard customization: {e}")
            return False 

    async def get_realtime_monitoring_data(self) -> Dict[str, Any]:
        """Get real-time monitoring data for dashboard integration"""
        try:
            monitoring_data = {
                "system_health": {},
                "performance_metrics": {},
                "resource_usage": {},
                "active_alerts": {},
                "workflow_status": {},
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Get system health from monitoring workflow if available
            if hasattr(self, 'monitoring_workflow') and self.monitoring_workflow:
                try:
                    components = ["orchestrator", "agent", "workflow", "mcp_server", "temporal", "docker"]
                    for component in components:
                        health = await self.monitoring_workflow.get_system_health(component)
                        if health:
                            monitoring_data["system_health"][component] = health
                except Exception as e:
                    logger.warning(f"Failed to get system health: {e}")
            
            # Get performance metrics from cache or real-time
            if self.metrics_cache:
                monitoring_data["performance_metrics"] = {
                    "response_time_avg": sum([p.response_time_avg or 0 for p in self.metrics_cache.performance_summaries]) / max(len(self.metrics_cache.performance_summaries), 1),
                    "throughput_avg": sum([p.throughput or 0 for p in self.metrics_cache.performance_summaries]) / max(len(self.metrics_cache.performance_summaries), 1),
                    "error_rate_avg": sum([p.error_rate or 0 for p in self.metrics_cache.performance_summaries]) / max(len(self.metrics_cache.performance_summaries), 1),
                    "success_rate_avg": sum([p.success_rate or 0 for p in self.metrics_cache.performance_summaries]) / max(len(self.metrics_cache.performance_summaries), 1)
                }
            
            # Get resource usage
            if self.metrics_cache:
                monitoring_data["resource_usage"] = {
                    resource.resource_type: {
                        "current_usage": resource.current_usage,
                        "usage_percentage": resource.usage_percentage,
                        "trend": resource.trend
                    }
                    for resource in self.metrics_cache.resource_summaries
                }
            
            # Get active alerts
            if self.metrics_cache:
                monitoring_data["active_alerts"] = {
                    "total": self.metrics_cache.alert_summary.total_alerts,
                    "critical": self.metrics_cache.alert_summary.critical_alerts,
                    "error": self.metrics_cache.alert_summary.error_alerts,
                    "warning": self.metrics_cache.alert_summary.warning_alerts,
                    "recent_alerts": [
                        {
                            "id": alert.id,
                            "severity": alert.severity,
                            "message": alert.message,
                            "timestamp": alert.timestamp.isoformat()
                        }
                        for alert in self.metrics_cache.alert_summary.recent_alerts[:10]
                    ]
                }
            
            # Get workflow status
            monitoring_data["workflow_status"] = {
                "is_running": self.is_running,
                "active_sessions": len(self.active_sessions),
                "pending_interventions": len(self.pending_interventions),
                "last_metrics_update": self.last_metrics_update.isoformat(),
                "cache_status": "fresh" if self.metrics_cache else "stale"
            }
            
            return monitoring_data
            
        except Exception as e:
            logger.error(f"Failed to get real-time monitoring data: {e}")
            return {"error": str(e), "timestamp": datetime.utcnow().isoformat()}

    async def setup_realtime_monitoring(self) -> bool:
        """Setup real-time monitoring integration"""
        try:
            # Initialize monitoring workflow if not already done
            if not hasattr(self, 'monitoring_workflow') or not self.monitoring_workflow:
                from ..workflows.monitoring_workflow import MonitoringWorkflow
                self.monitoring_workflow = MonitoringWorkflow()
                await self.monitoring_workflow.initialize()
            
            # Setup periodic monitoring data collection
            if not hasattr(self, 'monitoring_task') or self.monitoring_task.done():
                self.monitoring_task = asyncio.create_task(self._monitoring_update_loop())
            
            logger.info("Real-time monitoring setup completed")
            return True
            
        except Exception as e:
            logger.error(f"Failed to setup real-time monitoring: {e}")
            return False

    async def _monitoring_update_loop(self):
        """Background loop for real-time monitoring updates"""
        while self.is_running:
            try:
                # Get real-time monitoring data
                monitoring_data = await self.get_realtime_monitoring_data()
                
                # Broadcast monitoring data to connected clients
                if self.websocket_manager:
                    await self.websocket_manager.broadcast({
                        "type": "monitoring_update",
                        "data": monitoring_data
                    })
                
                # Check for critical alerts and trigger notifications
                if monitoring_data.get("active_alerts", {}).get("critical", 0) > 0:
                    logger.warning(f"Critical alerts detected: {monitoring_data['active_alerts']['critical']}")
                    # Could trigger HITL notifications here
                
                # Wait for next update
                await asyncio.sleep(10)  # Update every 10 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in monitoring update loop: {e}")
                await asyncio.sleep(30)  # Wait longer on error 