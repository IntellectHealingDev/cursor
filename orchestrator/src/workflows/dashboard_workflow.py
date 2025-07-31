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
        self.dashboard_agent = DashboardAgent(project_id, config)
        
        # Session management
        self.sessions: Dict[str, DashboardSession] = {}
        self.active_sessions: Set[str] = set()
        
        # Real-time update management
        self.update_task: Optional[asyncio.Task] = None
        self.websocket_connections: Dict[str, Any] = {}
        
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
        
        logger.info(f"Dashboard Workflow initialized for project {project_id}")
    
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
            
            # Close all WebSocket connections
            for connection in self.websocket_connections.values():
                await self._close_websocket_connection(connection)
            self.websocket_connections.clear()
            
            # Shutdown dashboard agent
            await self.dashboard_agent.shutdown()
            
            logger.info("Dashboard Workflow stopped successfully")
            
        except Exception as e:
            logger.error(f"Error during Dashboard Workflow shutdown: {e}")
    
    async def _metrics_update_loop(self):
        """Background loop for updating metrics"""
        while self.is_running:
            try:
                # Refresh metrics
                await self.dashboard_agent.refresh_metrics()
                self.last_metrics_update = datetime.utcnow()
                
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
        """Broadcast metrics update to all connected clients"""
        try:
            if not self.websocket_connections:
                return
            
            # Get current metrics
            metrics = self.dashboard_agent.state.metrics
            
            # Prepare update message
            update_message = {
                "type": "metrics_update",
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": metrics.model_dump()
            }
            
            # Broadcast to all connections
            disconnected = []
            for session_id, connection in self.websocket_connections.items():
                try:
                    await connection.send_text(json.dumps(update_message))
                except Exception as e:
                    logger.warning(f"Failed to send update to session {session_id}: {e}")
                    disconnected.append(session_id)
            
            # Remove disconnected sessions
            for session_id in disconnected:
                await self._remove_session(session_id)
                
        except Exception as e:
            logger.error(f"Error broadcasting metrics update: {e}")
    
    async def get_metrics(self, session_id: Optional[str] = None) -> DashboardMetrics:
        """Get current dashboard metrics"""
        try:
            if session_id and session_id in self.sessions:
                # Apply session-specific filters
                filters = self.sessions[session_id].filters
                return await self.dashboard_agent.get_filtered_metrics(filters)
            else:
                return self.dashboard_agent.state.metrics
                
        except Exception as e:
            logger.error(f"Failed to get metrics: {e}")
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
            
            if session_id in self.websocket_connections:
                connection = self.websocket_connections[session_id]
                await self._close_websocket_connection(connection)
                del self.websocket_connections[session_id]
            
            logger.info(f"Removed dashboard session {session_id}")
            
        except Exception as e:
            logger.error(f"Error removing session {session_id}: {e}")
    
    async def _close_websocket_connection(self, connection):
        """Close a WebSocket connection"""
        try:
            await connection.close()
        except Exception as e:
            logger.warning(f"Error closing WebSocket connection: {e}")
    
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