"""
Inter-Agent Communication System for Orchestrator AI Phase 10.1.2

This module implements the complete inter-agent communication system that integrates:
1. Communication Protocol Implementation
2. State Management Integration  
3. Progress Tracking Integration

This system provides a unified interface for all agent communication, state management,
and progress tracking across the Orchestrator AI system.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable, Union, Set
from enum import Enum
from dataclasses import dataclass, field
from uuid import uuid4
from loguru import logger

from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus, AttemptRecord
from .communication_system import (
    CommunicationManager, SignalType, QueryType, WorkflowSignal, 
    WorkflowQuery, WorkflowState, AgentWorkflow, OrchestratorWorkflow
)
from .state_manager import (
    WorkflowStateStore, StateCoordinator, StateRecoveryManager, 
    StateMonitor, StateEvent, StateEventType
)
from .progress_tracker import (
    ProgressTracker, ProgressAlert, TaskMetrics, OrchestratorMetrics,
    ProjectMetrics, AlertSeverity, MonitoringLevel
)
from .communication_protocols import (
    CommunicationProtocol, MessageType, MessagePriority, MessageStatus,
    AgentMessage, TaskRequestMessage, TaskResponseMessage, TaskUpdateMessage,
    HelpRequestMessage, HelpResponseMessage
)


class IntegrationEventType(str, Enum):
    """Types of integration events"""
    AGENT_REGISTERED = "agent_registered"
    AGENT_UNREGISTERED = "agent_unregistered"
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    STATE_UPDATED = "state_updated"
    PROGRESS_UPDATED = "progress_updated"
    SIGNAL_SENT = "signal_sent"
    SIGNAL_RECEIVED = "signal_received"
    MESSAGE_SENT = "message_sent"
    MESSAGE_RECEIVED = "message_received"
    ERROR_OCCURRED = "error_occurred"
    ALERT_GENERATED = "alert_generated"
    RECOVERY_ATTEMPTED = "recovery_attempted"


@dataclass
class IntegrationEvent:
    """Represents an integration event across all systems"""
    event_type: IntegrationEventType
    timestamp: datetime = field(default_factory=datetime.utcnow)
    source_system: str = ""
    target_system: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    correlation_id: Optional[str] = None
    workflow_id: Optional[str] = None
    agent_id: Optional[str] = None
    task_id: Optional[str] = None


class InterAgentCommunicationSystem:
    """
    Comprehensive inter-agent communication system that integrates:
    - Communication protocols
    - State management
    - Progress tracking
    - Error handling and recovery
    """
    
    def __init__(self, project_id: str):
        self.project_id = project_id
        
        # Core components
        self.communication_manager = CommunicationManager()
        self.state_store = WorkflowStateStore()
        self.state_coordinator = StateCoordinator(self.state_store)
        self.recovery_manager = StateRecoveryManager(self.state_store, self.state_coordinator)
        self.state_monitor = StateMonitor(self.state_store)
        self.progress_tracker = ProgressTracker(project_id, MonitoringLevel.DETAILED)
        self.communication_protocol = CommunicationProtocol()
        
        # Integration tracking
        self.integration_events: List[IntegrationEvent] = []
        self.active_workflows: Dict[str, str] = {}  # workflow_id -> task_id
        self.active_agents: Dict[str, Dict[str, Any]] = {}
        self.message_history: Dict[str, List[AgentMessage]] = {}
        
        # Performance tracking
        self.message_latency: Dict[str, float] = {}
        self.state_update_latency: Dict[str, float] = {}
        self.progress_update_latency: Dict[str, float] = {}
        
        # Error tracking
        self.error_count = 0
        self.recovery_attempts = 0
        
        # Integration callbacks
        self._integration_callbacks: Dict[IntegrationEventType, List[Callable]] = {}
        
        # System status
        self._running = False
        self._start_time: Optional[datetime] = None
        
    async def start(self):
        """Start the inter-agent communication system"""
        try:
            self._running = True
            self._start_time = datetime.utcnow()
            
            # Start communication protocol
            await self.communication_protocol.start()
            
            # Register integration callbacks
            self._register_integration_callbacks()
            
            # Start background tasks
            asyncio.create_task(self._background_monitoring())
            asyncio.create_task(self._cleanup_old_events())
            
            logger.info(f"Inter-agent communication system started for project {self.project_id}")
            await self._record_integration_event(
                IntegrationEventType.AGENT_REGISTERED,
                source_system="system",
                target_system="communication",
                data={"status": "started"}
            )
            
        except Exception as e:
            logger.error(f"Failed to start inter-agent communication system: {e}")
            raise
            
    async def stop(self):
        """Stop the inter-agent communication system"""
        try:
            self._running = False
            
            # Stop communication protocol
            await self.communication_protocol.stop()
            
            # Save final state
            await self._save_system_state()
            
            logger.info(f"Inter-agent communication system stopped for project {self.project_id}")
            
        except Exception as e:
            logger.error(f"Error stopping inter-agent communication system: {e}")
            
    def _register_integration_callbacks(self):
        """Register callbacks for integration events"""
        # Communication protocol callbacks
        self.communication_protocol.router.register_agent = self._wrap_agent_registration(
            self.communication_protocol.router.register_agent
        )
        self.communication_protocol.router.unregister_agent = self._wrap_agent_unregistration(
            self.communication_protocol.router.unregister_agent
        )
        
        # State management callbacks
        self.state_coordinator.subscribe_to_state_changes = self._wrap_state_subscription(
            self.state_coordinator.subscribe_to_state_changes
        )
        
        # Progress tracking callbacks
        self.progress_tracker.update_project_state = self._wrap_progress_update(
            self.progress_tracker.update_project_state
        )
        
    def _wrap_agent_registration(self, original_func):
        """Wrap agent registration to track integration"""
        async def wrapped_register(agent_id: str, capabilities: List[str], 
                                 message_types: List[MessageType], **kwargs):
            await original_func(agent_id, capabilities, message_types, **kwargs)
            
            # Track in integration system
            self.active_agents[agent_id] = {
                "capabilities": capabilities,
                "message_types": [mt.value for mt in message_types],
                "registered_at": datetime.utcnow(),
                **kwargs
            }
            
            await self._record_integration_event(
                IntegrationEventType.AGENT_REGISTERED,
                source_system="communication",
                target_system="integration",
                agent_id=agent_id,
                data={
                    "capabilities": capabilities,
                    "message_types": [mt.value for mt in message_types],
                    **kwargs
                }
            )
            
        return wrapped_register
        
    def _wrap_agent_unregistration(self, original_func):
        """Wrap agent unregistration to track integration"""
        async def wrapped_unregister(agent_id: str):
            await original_func(agent_id)
            
            # Remove from integration tracking
            if agent_id in self.active_agents:
                del self.active_agents[agent_id]
                
            await self._record_integration_event(
                IntegrationEventType.AGENT_UNREGISTERED,
                source_system="communication",
                target_system="integration",
                agent_id=agent_id
            )
            
        return wrapped_unregister
        
    def _wrap_state_subscription(self, original_func):
        """Wrap state subscription to track integration"""
        def wrapped_subscribe(workflow_id: str, callback: callable):
            original_func(workflow_id, callback)
            
            # Track state subscriptions
            asyncio.create_task(self._record_integration_event(
                IntegrationEventType.STATE_UPDATED,
                source_system="state",
                target_system="integration",
                workflow_id=workflow_id,
                data={"subscription_added": True}
            ))
            
        return wrapped_subscribe
        
    def _wrap_progress_update(self, original_func):
        """Wrap progress update to track integration"""
        async def wrapped_update(project_state):
            await original_func(project_state)
            
            await self._record_integration_event(
                IntegrationEventType.PROGRESS_UPDATED,
                source_system="progress",
                target_system="integration",
                data={
                    "total_tasks": len(project_state.tasks) if project_state else 0,
                    "completed_tasks": len([t for t in project_state.tasks.values() 
                                          if t.status == TaskStatus.COMPLETED]) if project_state else 0
                }
            )
            
        return wrapped_update
        
    async def register_agent(self, agent_id: str, capabilities: List[str], 
                           message_types: List[MessageType], **kwargs):
        """Register an agent with the integrated system"""
        try:
            # Register with communication protocol
            self.communication_protocol.register_agent(agent_id, capabilities, message_types, **kwargs)
            
            # Initialize message history
            self.message_history[agent_id] = []
            
            logger.info(f"Agent {agent_id} registered with integrated system")
            
        except Exception as e:
            logger.error(f"Failed to register agent {agent_id}: {e}")
            raise
            
    async def unregister_agent(self, agent_id: str):
        """Unregister an agent from the integrated system"""
        try:
            # Unregister from communication protocol
            self.communication_protocol.unregister_agent(agent_id)
            
            # Clean up message history
            if agent_id in self.message_history:
                del self.message_history[agent_id]
                
            logger.info(f"Agent {agent_id} unregistered from integrated system")
            
        except Exception as e:
            logger.error(f"Failed to unregister agent {agent_id}: {e}")
            raise
            
    async def send_message(self, message: AgentMessage) -> List[str]:
        """Send a message through the integrated system"""
        try:
            start_time = datetime.utcnow()
            
            # Send through communication protocol
            recipients = await self.communication_protocol.send_message(message)
            
            # Track message
            if message.sender_id in self.message_history:
                self.message_history[message.sender_id].append(message)
                
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.MESSAGE_SENT,
                source_system="communication",
                target_system="integration",
                agent_id=message.sender_id,
                data={
                    "message_type": message.message_type.value,
                    "recipients": recipients,
                    "priority": message.priority.value
                }
            )
            
            # Track latency
            latency = (datetime.utcnow() - start_time).total_seconds()
            self.message_latency[message.message_id] = latency
            
            return recipients
            
        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            self.error_count += 1
            raise
            
    async def update_workflow_state(self, workflow_id: str, task: Task, 
                                  agent_id: Optional[str] = None):
        """Update workflow state in the integrated system"""
        try:
            start_time = datetime.utcnow()
            
            # Create workflow state
            state = WorkflowState(
                workflow_id=workflow_id,
                task=task,
                status=task.status,
                current_agent_id=agent_id,
                last_activity=datetime.utcnow()
            )
            
            # Update state store
            self.state_store.set_state(workflow_id, state)
            
            # Track active workflow
            self.active_workflows[workflow_id] = task.id
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.STATE_UPDATED,
                source_system="state",
                target_system="integration",
                workflow_id=workflow_id,
                task_id=task.id,
                agent_id=agent_id,
                data={
                    "status": task.status.value,
                    "attempt_count": len(task.attempt_history)
                }
            )
            
            # Track latency
            latency = (datetime.utcnow() - start_time).total_seconds()
            self.state_update_latency[workflow_id] = latency
            
        except Exception as e:
            logger.error(f"Failed to update workflow state: {e}")
            self.error_count += 1
            raise
            
    async def update_task_progress(self, task_id: str, status: TaskStatus,
                                 progress_percentage: float = 0.0,
                                 execution_time: Optional[float] = None,
                                 error_message: Optional[str] = None):
        """Update task progress in the integrated system"""
        try:
            start_time = datetime.utcnow()
            
            # Update progress tracker
            await self.progress_tracker.update_task_status(
                task_id, status, execution_time, error_message
            )
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.PROGRESS_UPDATED,
                source_system="progress",
                target_system="integration",
                task_id=task_id,
                data={
                    "status": status.value,
                    "progress_percentage": progress_percentage,
                    "execution_time": execution_time,
                    "error_message": error_message
                }
            )
            
            # Track latency
            latency = (datetime.utcnow() - start_time).total_seconds()
            self.progress_update_latency[task_id] = latency
            
        except Exception as e:
            logger.error(f"Failed to update task progress: {e}")
            self.error_count += 1
            raise
            
    async def send_workflow_signal(self, signal: WorkflowSignal):
        """Send a workflow signal through the integrated system"""
        try:
            # Send through communication manager
            await self.communication_manager.send_signal(signal)
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.SIGNAL_SENT,
                source_system="communication",
                target_system="integration",
                workflow_id=signal.sender_id,
                data={
                    "signal_type": signal.signal_type.value,
                    "receiver_id": signal.receiver_id,
                    "payload_keys": list(signal.payload.keys())
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to send workflow signal: {e}")
            self.error_count += 1
            raise
            
    async def handle_workflow_query(self, query: WorkflowQuery) -> Dict[str, Any]:
        """Handle a workflow query through the integrated system"""
        try:
            # Handle through communication manager
            response = await self.communication_manager.handle_query(query)
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.SIGNAL_RECEIVED,
                source_system="communication",
                target_system="integration",
                workflow_id=query.target_id,
                data={
                    "query_type": query.query_type.value,
                    "requester_id": query.requester_id,
                    "response_keys": list(response.keys())
                }
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Failed to handle workflow query: {e}")
            self.error_count += 1
            raise
            
    async def attempt_recovery(self, workflow_id: str) -> bool:
        """Attempt recovery for a workflow"""
        try:
            # Attempt recovery through recovery manager
            success = await self.recovery_manager.recover_workflow_state(workflow_id)
            
            self.recovery_attempts += 1
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.RECOVERY_ATTEMPTED,
                source_system="recovery",
                target_system="integration",
                workflow_id=workflow_id,
                data={
                    "success": success,
                    "recovery_attempts": self.recovery_attempts
                }
            )
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to attempt recovery: {e}")
            self.error_count += 1
            return False
            
    async def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        try:
            # Get metrics from all components
            system_metrics = self.state_monitor.get_system_metrics()
            project_status = await self.progress_tracker.get_project_status()
            
            # Calculate performance metrics
            avg_message_latency = sum(self.message_latency.values()) / len(self.message_latency) if self.message_latency else 0
            avg_state_latency = sum(self.state_update_latency.values()) / len(self.state_update_latency) if self.state_update_latency else 0
            avg_progress_latency = sum(self.progress_update_latency.values()) / len(self.progress_update_latency) if self.progress_update_latency else 0
            
            status = {
                "project_id": self.project_id,
                "system_status": "running" if self._running else "stopped",
                "uptime_seconds": (datetime.utcnow() - self._start_time).total_seconds() if self._start_time else 0,
                "active_agents": len(self.active_agents),
                "active_workflows": len(self.active_workflows),
                "total_messages": sum(len(messages) for messages in self.message_history.values()),
                "error_count": self.error_count,
                "recovery_attempts": self.recovery_attempts,
                "performance": {
                    "avg_message_latency_ms": avg_message_latency * 1000,
                    "avg_state_latency_ms": avg_state_latency * 1000,
                    "avg_progress_latency_ms": avg_progress_latency * 1000
                },
                "state_metrics": system_metrics,
                "project_status": project_status,
                "integration_events": len(self.integration_events)
            }
            
            return status
            
        except Exception as e:
            logger.error(f"Failed to get system status: {e}")
            return {"error": str(e)}
            
    async def get_agent_status(self, agent_id: str) -> Dict[str, Any]:
        """Get detailed status for a specific agent"""
        try:
            # Get communication protocol status
            comm_status = self.communication_protocol.get_agent_status(agent_id)
            
            # Get message history
            messages = self.message_history.get(agent_id, [])
            
            # Get recent integration events
            recent_events = [
                event for event in self.integration_events[-100:]  # Last 100 events
                if event.agent_id == agent_id
            ]
            
            status = {
                "agent_id": agent_id,
                "communication_status": comm_status,
                "message_count": len(messages),
                "recent_messages": [
                    {
                        "message_type": msg.message_type.value,
                        "timestamp": msg.timestamp.isoformat(),
                        "status": msg.status.value
                    }
                    for msg in messages[-10:]  # Last 10 messages
                ],
                "recent_events": [
                    {
                        "event_type": event.event_type.value,
                        "timestamp": event.timestamp.isoformat(),
                        "source_system": event.source_system
                    }
                    for event in recent_events[-10:]  # Last 10 events
                ],
                "active": agent_id in self.active_agents
            }
            
            return status
            
        except Exception as e:
            logger.error(f"Failed to get agent status: {e}")
            return {"error": str(e)}
            
    async def get_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Get detailed status for a specific workflow"""
        try:
            # Get state
            state = self.state_store.get_state(workflow_id)
            
            # Get metrics
            metrics = self.state_monitor.get_workflow_metrics(workflow_id)
            
            # Get recent events
            recent_events = [
                event for event in self.integration_events[-100:]  # Last 100 events
                if event.workflow_id == workflow_id
            ]
            
            status = {
                "workflow_id": workflow_id,
                "state": state.dict() if state else None,
                "metrics": metrics,
                "recent_events": [
                    {
                        "event_type": event.event_type.value,
                        "timestamp": event.timestamp.isoformat(),
                        "source_system": event.source_system,
                        "data": event.data
                    }
                    for event in recent_events[-10:]  # Last 10 events
                ],
                "active": workflow_id in self.active_workflows
            }
            
            return status
            
        except Exception as e:
            logger.error(f"Failed to get workflow status: {e}")
            return {"error": str(e)}
            
    async def _record_integration_event(self, event_type: IntegrationEventType,
                                      source_system: str = "",
                                      target_system: str = "",
                                      workflow_id: Optional[str] = None,
                                      agent_id: Optional[str] = None,
                                      task_id: Optional[str] = None,
                                      data: Optional[Dict[str, Any]] = None):
        """Record an integration event"""
        try:
            event = IntegrationEvent(
                event_type=event_type,
                source_system=source_system,
                target_system=target_system,
                workflow_id=workflow_id,
                agent_id=agent_id,
                task_id=task_id,
                data=data or {}
            )
            
            self.integration_events.append(event)
            
            # Keep only last 10000 events to prevent memory issues
            if len(self.integration_events) > 10000:
                self.integration_events = self.integration_events[-10000:]
                
        except Exception as e:
            logger.error(f"Failed to record integration event: {e}")
            
    async def _background_monitoring(self):
        """Background monitoring task"""
        while self._running:
            try:
                # Check for stale workflows
                await self._check_stale_workflows()
                
                # Check for agent health
                await self._check_agent_health()
                
                # Generate system alerts
                await self._generate_system_alerts()
                
                await asyncio.sleep(60)  # Check every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in background monitoring: {e}")
                
    async def _check_stale_workflows(self):
        """Check for stale workflows and attempt recovery"""
        try:
            current_time = datetime.utcnow()
            
            for workflow_id, task_id in self.active_workflows.items():
                state = self.state_store.get_state(workflow_id)
                if state and state.status == TaskStatus.IN_PROGRESS:
                    # Check if workflow has been running too long
                    if (current_time - state.last_activity) > timedelta(hours=2):
                        logger.warning(f"Workflow {workflow_id} appears stale, attempting recovery")
                        await self.attempt_recovery(workflow_id)
                        
        except Exception as e:
            logger.error(f"Error checking stale workflows: {e}")
            
    async def _check_agent_health(self):
        """Check agent health and remove inactive agents"""
        try:
            current_time = datetime.utcnow()
            
            for agent_id, agent_info in self.active_agents.items():
                last_heartbeat = agent_info.get("last_heartbeat")
                if last_heartbeat and (current_time - last_heartbeat) > timedelta(minutes=5):
                    logger.warning(f"Agent {agent_id} appears inactive, removing")
                    await self.unregister_agent(agent_id)
                    
        except Exception as e:
            logger.error(f"Error checking agent health: {e}")
            
    async def _generate_system_alerts(self):
        """Generate system-wide alerts"""
        try:
            # Check error rate
            if self.error_count > 100:
                await self._create_system_alert(
                    AlertSeverity.ERROR,
                    f"High error count: {self.error_count} errors detected"
                )
                
            # Check recovery attempts
            if self.recovery_attempts > 50:
                await self._create_system_alert(
                    AlertSeverity.WARNING,
                    f"High recovery attempts: {self.recovery_attempts} recovery attempts"
                )
                
            # Check message latency
            if self.message_latency:
                avg_latency = sum(self.message_latency.values()) / len(self.message_latency)
                if avg_latency > 1.0:  # More than 1 second
                    await self._create_system_alert(
                        AlertSeverity.WARNING,
                        f"High message latency: {avg_latency:.2f}s average"
                    )
                    
        except Exception as e:
            logger.error(f"Error generating system alerts: {e}")
            
    async def _create_system_alert(self, severity: AlertSeverity, message: str):
        """Create a system alert"""
        try:
            # Create alert in progress tracker
            alert = ProgressAlert(
                id=f"system_alert_{len(self.progress_tracker.alerts) + 1}",
                severity=severity,
                message=message,
                timestamp=datetime.utcnow()
            )
            
            self.progress_tracker.alerts.append(alert)
            
            # Record integration event
            await self._record_integration_event(
                IntegrationEventType.ALERT_GENERATED,
                source_system="integration",
                target_system="progress",
                data={
                    "severity": severity.value,
                    "message": message
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to create system alert: {e}")
            
    async def _cleanup_old_events(self):
        """Clean up old events and metrics"""
        while self._running:
            try:
                # Clean up old latency metrics (keep only last 1000)
                if len(self.message_latency) > 1000:
                    # Keep only recent entries
                    recent_keys = list(self.message_latency.keys())[-1000:]
                    self.message_latency = {k: self.message_latency[k] for k in recent_keys}
                    
                if len(self.state_update_latency) > 1000:
                    recent_keys = list(self.state_update_latency.keys())[-1000:]
                    self.state_update_latency = {k: self.state_update_latency[k] for k in recent_keys}
                    
                if len(self.progress_update_latency) > 1000:
                    recent_keys = list(self.progress_update_latency.keys())[-1000:]
                    self.progress_update_latency = {k: self.progress_update_latency[k] for k in recent_keys}
                    
                await asyncio.sleep(300)  # Clean up every 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup task: {e}")
                
    async def _save_system_state(self):
        """Save system state for persistence"""
        try:
            # State is already persisted by individual components
            # This method can be used for additional system-wide state if needed
            pass
            
        except Exception as e:
            logger.error(f"Failed to save system state: {e}")


# Global inter-agent communication system instance
inter_agent_communication_system: Optional[InterAgentCommunicationSystem] = None


async def get_inter_agent_communication_system(project_id: str) -> InterAgentCommunicationSystem:
    """Get or create the global inter-agent communication system instance"""
    global inter_agent_communication_system
    
    if inter_agent_communication_system is None:
        inter_agent_communication_system = InterAgentCommunicationSystem(project_id)
        await inter_agent_communication_system.start()
        
    return inter_agent_communication_system


# Export key components
__all__ = [
    "InterAgentCommunicationSystem",
    "IntegrationEvent",
    "IntegrationEventType",
    "get_inter_agent_communication_system"
] 