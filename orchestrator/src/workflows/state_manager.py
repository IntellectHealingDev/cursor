"""
State Management System for Orchestrator AI Phase 3.2

This module implements a comprehensive state management system for the communication
infrastructure, handling workflow state persistence, recovery, and coordination.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Set
from enum import Enum
from dataclasses import dataclass, field, asdict
from loguru import logger

from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus
from .communication_system import WorkflowState, SignalType, QueryType, WorkflowSignal, WorkflowQuery


class StateEventType(str, Enum):
    """Types of state events that can occur"""
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_CANCELLED = "workflow_cancelled"
    SIGNAL_SENT = "signal_sent"
    SIGNAL_RECEIVED = "signal_received"
    QUERY_MADE = "query_made"
    QUERY_RESPONDED = "query_responded"
    STATE_UPDATED = "state_updated"
    ERROR_OCCURRED = "error_occurred"


@dataclass
class StateEvent:
    """Represents a state change event"""
    event_type: StateEventType
    workflow_id: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    data: Dict[str, Any] = field(default_factory=dict)
    correlation_id: Optional[str] = None


class WorkflowStateStore:
    """Persistent storage for workflow states"""
    
    def __init__(self, storage_path: str = "workflow_states.json"):
        self.storage_path = storage_path
        self._states: Dict[str, WorkflowState] = {}
        self._events: List[StateEvent] = []
        self._load_states()
        
    def _load_states(self):
        """Load states from persistent storage"""
        try:
            with open(self.storage_path, 'r') as f:
                data = json.load(f)
                for workflow_id, state_data in data.get("states", {}).items():
                    # Reconstruct WorkflowState from dict
                    task_data = state_data.get("task", {})
                    task = Task(**task_data)
                    
                    state = WorkflowState(
                        workflow_id=workflow_id,
                        task=task,
                        status=TaskStatus(state_data.get("status", "pending")),
                        current_agent_id=state_data.get("current_agent_id"),
                        error_count=state_data.get("error_count", 0),
                        last_activity=datetime.fromisoformat(state_data.get("last_activity")),
                        metadata=state_data.get("metadata", {})
                    )
                    self._states[workflow_id] = state
                    
        except FileNotFoundError:
            logger.info(f"No existing state file found at {self.storage_path}")
        except Exception as e:
            logger.error(f"Error loading states: {e}")
            
    def _save_states(self):
        """Save states to persistent storage"""
        try:
            data = {
                "states": {},
                "last_updated": datetime.utcnow().isoformat()
            }
            
            for workflow_id, state in self._states.items():
                # Convert WorkflowState to dict
                state_dict = {
                    "task": state.task.dict(),
                    "status": state.status.value,
                    "current_agent_id": state.current_agent_id,
                    "error_count": state.error_count,
                    "last_activity": state.last_activity.isoformat(),
                    "metadata": state.metadata
                }
                data["states"][workflow_id] = state_dict
                
            with open(self.storage_path, 'w') as f:
                json.dump(data, f, indent=2, default=str)
                
        except Exception as e:
            logger.error(f"Error saving states: {e}")
            
    def get_state(self, workflow_id: str) -> Optional[WorkflowState]:
        """Get workflow state by ID"""
        return self._states.get(workflow_id)
        
    def set_state(self, workflow_id: str, state: WorkflowState):
        """Set workflow state"""
        self._states[workflow_id] = state
        self._save_states()
        
    def update_state(self, workflow_id: str, updates: Dict[str, Any]):
        """Update specific fields in workflow state"""
        if workflow_id in self._states:
            state = self._states[workflow_id]
            for key, value in updates.items():
                if hasattr(state, key):
                    setattr(state, key, value)
            state.last_activity = datetime.utcnow()
            self._save_states()
            
    def remove_state(self, workflow_id: str):
        """Remove workflow state"""
        if workflow_id in self._states:
            del self._states[workflow_id]
            self._save_states()
            
    def get_all_states(self) -> Dict[str, WorkflowState]:
        """Get all workflow states"""
        return self._states.copy()
        
    def get_states_by_status(self, status: TaskStatus) -> List[WorkflowState]:
        """Get all states with a specific status"""
        return [state for state in self._states.values() if state.status == status]
        
    def add_event(self, event: StateEvent):
        """Add a state event"""
        self._events.append(event)
        # Keep only last 1000 events to prevent memory issues
        if len(self._events) > 1000:
            self._events = self._events[-1000:]
            
    def get_events(self, workflow_id: Optional[str] = None, 
                  event_type: Optional[StateEventType] = None,
                  since: Optional[datetime] = None) -> List[StateEvent]:
        """Get events with optional filtering"""
        events = self._events
        
        if workflow_id:
            events = [e for e in events if e.workflow_id == workflow_id]
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if since:
            events = [e for e in events if e.timestamp >= since]
            
        return events


class StateCoordinator:
    """Coordinates state management across multiple workflows"""
    
    def __init__(self, state_store: WorkflowStateStore):
        self.state_store = state_store
        self._coordination_locks: Dict[str, asyncio.Lock] = {}
        self._state_subscribers: Dict[str, List[callable]] = {}
        
    async def coordinate_state_update(self, workflow_id: str, 
                                    update_func: callable) -> Any:
        """Coordinate state updates to prevent race conditions"""
        if workflow_id not in self._coordination_locks:
            self._coordination_locks[workflow_id] = asyncio.Lock()
            
        async with self._coordination_locks[workflow_id]:
            result = await update_func()
            self._notify_subscribers(workflow_id)
            return result
            
    def subscribe_to_state_changes(self, workflow_id: str, callback: callable):
        """Subscribe to state changes for a specific workflow"""
        if workflow_id not in self._state_subscribers:
            self._state_subscribers[workflow_id] = []
        self._state_subscribers[workflow_id].append(callback)
        
    def unsubscribe_from_state_changes(self, workflow_id: str, callback: callable):
        """Unsubscribe from state changes"""
        if workflow_id in self._state_subscribers:
            self._state_subscribers[workflow_id] = [
                cb for cb in self._state_subscribers[workflow_id] 
                if cb != callback
            ]
            
    def _notify_subscribers(self, workflow_id: str):
        """Notify subscribers of state changes"""
        if workflow_id in self._state_subscribers:
            state = self.state_store.get_state(workflow_id)
            for callback in self._state_subscribers[workflow_id]:
                try:
                    callback(state)
                except Exception as e:
                    logger.error(f"Error in state change callback: {e}")
                    
    async def get_workflow_dependencies(self, workflow_id: str) -> List[str]:
        """Get list of workflows that depend on this workflow"""
        state = self.state_store.get_state(workflow_id)
        if not state:
            return []
            
        # Find workflows that have this workflow as a parent
        dependencies = []
        for other_id, other_state in self.state_store.get_all_states().items():
            if (other_state.task.parent_task_id == workflow_id or
                other_id in state.metadata.get("child_workflows", [])):
                dependencies.append(other_id)
                
        return dependencies
        
    async def check_circular_dependencies(self, workflow_id: str) -> bool:
        """Check for circular dependencies in workflow graph"""
        visited = set()
        rec_stack = set()
        
        def has_cycle(node_id: str) -> bool:
            if node_id in rec_stack:
                return True
            if node_id in visited:
                return False
                
            visited.add(node_id)
            rec_stack.add(node_id)
            
            state = self.state_store.get_state(node_id)
            if state:
                for child_id in state.metadata.get("child_workflows", []):
                    if has_cycle(child_id):
                        return True
                        
            rec_stack.remove(node_id)
            return False
            
        return has_cycle(workflow_id)


class StateRecoveryManager:
    """Manages state recovery and consistency"""
    
    def __init__(self, state_store: WorkflowStateStore, coordinator: StateCoordinator):
        self.state_store = state_store
        self.coordinator = coordinator
        self._recovery_strategies: Dict[TaskStatus, callable] = {}
        self._setup_recovery_strategies()
        
    def _setup_recovery_strategies(self):
        """Setup recovery strategies for different task statuses"""
        self._recovery_strategies = {
            TaskStatus.IN_PROGRESS: self._recover_in_progress,
            TaskStatus.FAILED: self._recover_failed,
            TaskStatus.RETRYING: self._recover_retrying,
            TaskStatus.CANCELLED: self._recover_cancelled
        }
        
    async def recover_workflow_state(self, workflow_id: str) -> bool:
        """Recover workflow state based on current status"""
        state = self.state_store.get_state(workflow_id)
        if not state:
            logger.warning(f"No state found for workflow {workflow_id}")
            return False
            
        strategy = self._recovery_strategies.get(state.status)
        if strategy:
            try:
                await strategy(workflow_id, state)
                return True
            except Exception as e:
                logger.error(f"Error recovering workflow {workflow_id}: {e}")
                return False
        else:
            logger.info(f"No recovery strategy for status {state.status}")
            return True
            
    async def _recover_in_progress(self, workflow_id: str, state: WorkflowState):
        """Recover in-progress workflow"""
        # Check if workflow has been running too long
        if (datetime.utcnow() - state.last_activity) > timedelta(hours=2):
            logger.warning(f"Workflow {workflow_id} has been in progress too long, marking as failed")
            state.status = TaskStatus.FAILED
            state.task.mark_failed("Recovery timeout", agent_id=state.current_agent_id)
            self.state_store.set_state(workflow_id, state)
        else:
            logger.info(f"Workflow {workflow_id} is still within acceptable time limits")
            
    async def _recover_failed(self, workflow_id: str, state: WorkflowState):
        """Recover failed workflow"""
        # Check if we should retry
        if state.error_count < 3:
            state.status = TaskStatus.RETRYING
            state.error_count += 1
            self.state_store.set_state(workflow_id, state)
            logger.info(f"Marking workflow {workflow_id} for retry (attempt {state.error_count})")
        else:
            logger.warning(f"Workflow {workflow_id} has exceeded retry limit")
            
    async def _recover_retrying(self, workflow_id: str, state: WorkflowState):
        """Recover retrying workflow"""
        # Reset to pending for retry
        state.status = TaskStatus.PENDING
        self.state_store.set_state(workflow_id, state)
        logger.info(f"Resetting workflow {workflow_id} to pending for retry")
        
    async def _recover_cancelled(self, workflow_id: str, state: WorkflowState):
        """Recover cancelled workflow"""
        # Clean up any child workflows
        child_workflows = state.metadata.get("child_workflows", [])
        for child_id in child_workflows:
            child_state = self.state_store.get_state(child_id)
            if child_state and child_state.status not in [TaskStatus.COMPLETED, TaskStatus.CANCELLED]:
                child_state.status = TaskStatus.CANCELLED
                self.state_store.set_state(child_id, child_state)
                logger.info(f"Cancelled child workflow {child_id} due to parent cancellation")
                
    async def check_state_consistency(self) -> List[str]:
        """Check for state inconsistencies across workflows"""
        inconsistencies = []
        
        for workflow_id, state in self.state_store.get_all_states().items():
            # Check for orphaned child workflows
            child_workflows = state.metadata.get("child_workflows", [])
            for child_id in child_workflows:
                child_state = self.state_store.get_state(child_id)
                if not child_state:
                    inconsistencies.append(f"Orphaned child workflow {child_id} referenced by {workflow_id}")
                elif child_state.task.parent_task_id != workflow_id:
                    inconsistencies.append(f"Parent-child relationship mismatch: {child_id} -> {workflow_id}")
                    
            # Check for circular dependencies
            if await self.coordinator.check_circular_dependencies(workflow_id):
                inconsistencies.append(f"Circular dependency detected in workflow {workflow_id}")
                
        return inconsistencies


class StateMonitor:
    """Monitors state changes and provides analytics"""
    
    def __init__(self, state_store: WorkflowStateStore):
        self.state_store = state_store
        self._metrics: Dict[str, Any] = {}
        
    def get_workflow_metrics(self, workflow_id: str) -> Dict[str, Any]:
        """Get metrics for a specific workflow"""
        state = self.state_store.get_state(workflow_id)
        if not state:
            return {}
            
        events = self.state_store.get_events(workflow_id)
        
        metrics = {
            "workflow_id": workflow_id,
            "status": state.status.value,
            "duration": (datetime.utcnow() - state.task.created_at).total_seconds(),
            "error_count": state.error_count,
            "attempt_count": len(state.task.attempt_history),
            "signal_count": len([e for e in events if e.event_type in [StateEventType.SIGNAL_SENT, StateEventType.SIGNAL_RECEIVED]]),
            "query_count": len([e for e in events if e.event_type in [StateEventType.QUERY_MADE, StateEventType.QUERY_RESPONDED]]),
            "last_activity": state.last_activity.isoformat()
        }
        
        return metrics
        
    def get_system_metrics(self) -> Dict[str, Any]:
        """Get system-wide metrics"""
        all_states = self.state_store.get_all_states()
        all_events = self.state_store.get_events()
        
        status_counts = {}
        for state in all_states.values():
            status = state.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
            
        metrics = {
            "total_workflows": len(all_states),
            "status_distribution": status_counts,
            "total_events": len(all_events),
            "active_workflows": len([s for s in all_states.values() if s.status == TaskStatus.IN_PROGRESS]),
            "failed_workflows": len([s for s in all_states.values() if s.status == TaskStatus.FAILED]),
            "completed_workflows": len([s for s in all_states.values() if s.status == TaskStatus.COMPLETED])
        }
        
        return metrics
        
    def get_performance_metrics(self, time_window: timedelta = timedelta(hours=1)) -> Dict[str, Any]:
        """Get performance metrics for the specified time window"""
        since = datetime.utcnow() - time_window
        recent_events = self.state_store.get_events(since=since)
        
        # Calculate average workflow duration
        completed_workflows = self.state_store.get_states_by_status(TaskStatus.COMPLETED)
        durations = []
        for state in completed_workflows:
            if state.task.updated_at >= since:
                duration = (state.task.updated_at - state.task.created_at).total_seconds()
                durations.append(duration)
                
        avg_duration = sum(durations) / len(durations) if durations else 0
        
        metrics = {
            "time_window": time_window.total_seconds(),
            "events_in_window": len(recent_events),
            "avg_workflow_duration": avg_duration,
            "workflows_completed": len(durations),
            "error_rate": len([e for e in recent_events if e.event_type == StateEventType.ERROR_OCCURRED]) / max(len(recent_events), 1)
        }
        
        return metrics


# Global state management components
state_store = WorkflowStateStore()
state_coordinator = StateCoordinator(state_store)
recovery_manager = StateRecoveryManager(state_store, state_coordinator)
state_monitor = StateMonitor(state_store)


# Export key components
__all__ = [
    "WorkflowStateStore",
    "StateCoordinator", 
    "StateRecoveryManager",
    "StateMonitor",
    "StateEvent",
    "StateEventType",
    "state_store",
    "state_coordinator",
    "recovery_manager", 
    "state_monitor"
] 