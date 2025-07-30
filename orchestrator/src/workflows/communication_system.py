"""
Communication System for Orchestrator AI Phase 3.2

This module implements the core communication infrastructure for the Orchestrator AI system,
including Temporal workflows, signal and query systems, state management, and inter-agent
communication protocols.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from dataclasses import dataclass, field
import json
from loguru import logger

from temporalio import workflow, activity, exceptions
from temporalio.common import RetryPolicy
from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus, AttemptRecord
from ..agents.base import BaseDevAgent, DevOrchestrator


class SignalType(str, Enum):
    """Types of signals that can be sent between workflows"""
    TASK_UPDATE = "task_update"
    PROGRESS_REPORT = "progress_report"
    ERROR_REPORT = "error_report"
    HUMAN_INTERVENTION_REQUEST = "human_intervention_request"
    TASK_COMPLETION = "task_completion"
    TASK_FAILURE = "task_failure"
    STATUS_QUERY = "status_query"
    CANCEL_REQUEST = "cancel_request"


class QueryType(str, Enum):
    """Types of queries that can be made to workflows"""
    STATUS = "status"
    PROGRESS = "progress"
    TASK_DETAILS = "task_details"
    AGENT_STATUS = "agent_status"
    ERROR_HISTORY = "error_history"


@dataclass
class WorkflowSignal:
    """Represents a signal sent between workflows"""
    signal_type: SignalType
    sender_id: str
    receiver_id: str
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    correlation_id: Optional[str] = None


@dataclass
class WorkflowQuery:
    """Represents a query made to a workflow"""
    query_type: QueryType
    requester_id: str
    target_id: str
    parameters: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)


class WorkflowState(BaseModel):
    """State management for workflows"""
    workflow_id: str
    task: Task
    status: TaskStatus = TaskStatus.PENDING
    current_agent_id: Optional[str] = None
    signals_received: List[WorkflowSignal] = Field(default_factory=list)
    queries_received: List[WorkflowQuery] = Field(default_factory=list)
    error_count: int = 0
    last_activity: datetime = Field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        arbitrary_types_allowed = True


class CommunicationManager:
    """Manages communication between workflows and agents"""
    
    def __init__(self):
        self._signal_handlers: Dict[SignalType, List[Callable]] = {}
        self._query_handlers: Dict[QueryType, List[Callable]] = {}
        self._workflow_states: Dict[str, WorkflowState] = {}
        self._message_queue: asyncio.Queue = asyncio.Queue()
        
    def register_signal_handler(self, signal_type: SignalType, handler: Callable):
        """Register a handler for a specific signal type"""
        if signal_type not in self._signal_handlers:
            self._signal_handlers[signal_type] = []
        self._signal_handlers[signal_type].append(handler)
        
    def register_query_handler(self, query_type: QueryType, handler: Callable):
        """Register a handler for a specific query type"""
        if query_type not in self._query_handlers:
            self._query_handlers[query_type] = []
        self._query_handlers[query_type].append(handler)
        
    async def send_signal(self, signal: WorkflowSignal):
        """Send a signal to a workflow"""
        await self._message_queue.put(signal)
        logger.info(f"Signal sent: {signal.signal_type} from {signal.sender_id} to {signal.receiver_id}")
        
    async def process_signals(self):
        """Process pending signals"""
        while not self._message_queue.empty():
            signal = await self._message_queue.get()
            await self._handle_signal(signal)
            
    async def _handle_signal(self, signal: WorkflowSignal):
        """Handle a specific signal"""
        handlers = self._signal_handlers.get(signal.signal_type, [])
        for handler in handlers:
            try:
                await handler(signal)
            except Exception as e:
                logger.error(f"Error handling signal {signal.signal_type}: {e}")
                
    async def handle_query(self, query: WorkflowQuery) -> Dict[str, Any]:
        """Handle a query and return response"""
        handlers = self._query_handlers.get(query.query_type, [])
        responses = []
        
        for handler in handlers:
            try:
                response = await handler(query)
                responses.append(response)
            except Exception as e:
                logger.error(f"Error handling query {query.query_type}: {e}")
                
        # Return the first valid response or empty dict
        return responses[0] if responses else {}


# Global communication manager instance
communication_manager = CommunicationManager()


@activity.defn
async def send_workflow_signal(signal_data: Dict[str, Any]) -> None:
    """Activity to send a signal between workflows"""
    signal = WorkflowSignal(
        signal_type=SignalType(signal_data["signal_type"]),
        sender_id=signal_data["sender_id"],
        receiver_id=signal_data["receiver_id"],
        payload=signal_data["payload"],
        correlation_id=signal_data.get("correlation_id")
    )
    await communication_manager.send_signal(signal)


@activity.defn
async def handle_workflow_query(query_data: Dict[str, Any]) -> Dict[str, Any]:
    """Activity to handle a query to a workflow"""
    query = WorkflowQuery(
        query_type=QueryType(query_data["query_type"]),
        requester_id=query_data["requester_id"],
        target_id=query_data["target_id"],
        parameters=query_data["parameters"]
    )
    return await communication_manager.handle_query(query)


@workflow.defn
class AgentWorkflow:
    """Base workflow for agent execution with communication capabilities"""
    
    def __init__(self):
        self._state: Optional[WorkflowState] = None
        self._agent: Optional[BaseDevAgent] = None
        
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register signal and query handlers
        self._register_handlers()
        
        try:
            # Execute the task
            result = await self._execute_task(task, agent_config)
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise
            
    async def _execute_task(self, task: Task, agent_config: Dict[str, Any]) -> str:
        """Execute the actual task"""
        # This will be overridden by specific agent workflows
        raise NotImplementedError
        
    def _register_handlers(self):
        """Register signal and query handlers"""
        # Register signal handlers
        communication_manager.register_signal_handler(
            SignalType.TASK_UPDATE,
            self._handle_task_update
        )
        communication_manager.register_signal_handler(
            SignalType.CANCEL_REQUEST,
            self._handle_cancel_request
        )
        
        # Register query handlers
        communication_manager.register_query_handler(
            QueryType.STATUS,
            self._handle_status_query
        )
        communication_manager.register_query_handler(
            QueryType.PROGRESS,
            self._handle_progress_query
        )
        
    async def _handle_task_update(self, signal: WorkflowSignal):
        """Handle task update signal"""
        if self._state and signal.receiver_id == self._state.workflow_id:
            # Update task with new information
            if "task_updates" in signal.payload:
                for update in signal.payload["task_updates"]:
                    if hasattr(self._state.task, update["field"]):
                        setattr(self._state.task, update["field"], update["value"])
                        
            self._state.last_activity = datetime.utcnow()
            logger.info(f"Task updated in workflow {self._state.workflow_id}")
            
    async def _handle_cancel_request(self, signal: WorkflowSignal):
        """Handle cancel request signal"""
        if self._state and signal.receiver_id == self._state.workflow_id:
            self._state.task.status = TaskStatus.CANCELLED
            self._state.task.updated_at = datetime.utcnow()
            logger.info(f"Workflow {self._state.workflow_id} cancelled")
            
    async def _handle_status_query(self, query: WorkflowQuery) -> Dict[str, Any]:
        """Handle status query"""
        if self._state and query.target_id == self._state.workflow_id:
            return {
                "workflow_id": self._state.workflow_id,
                "status": self._state.task.status.value,
                "current_agent": self._state.current_agent_id,
                "last_activity": self._state.last_activity.isoformat(),
                "error_count": self._state.error_count
            }
        return {}
        
    async def _handle_progress_query(self, query: WorkflowQuery) -> Dict[str, Any]:
        """Handle progress query"""
        if self._state and query.target_id == self._state.workflow_id:
            return {
                "workflow_id": self._state.workflow_id,
                "task_description": self._state.task.description,
                "attempt_count": len(self._state.task.attempt_history),
                "status": self._state.task.status.value,
                "created_at": self._state.task.created_at.isoformat(),
                "updated_at": self._state.task.updated_at.isoformat()
            }
        return {}
        
    async def _send_completion_signal(self, task: Task):
        """Send task completion signal"""
        signal = WorkflowSignal(
            signal_type=SignalType.TASK_COMPLETION,
            sender_id=self._state.workflow_id,
            receiver_id=task.parent_task_id or "orchestrator",
            payload={
                "task_id": task.id,
                "result": "completed",
                "completion_time": datetime.utcnow().isoformat()
            }
        )
        await workflow.execute_activity(
            send_workflow_signal,
            signal.__dict__,
            start_to_close_timeout=timedelta(seconds=30)
        )
        
    async def _send_failure_signal(self, task: Task, error_message: str):
        """Send task failure signal"""
        signal = WorkflowSignal(
            signal_type=SignalType.TASK_FAILURE,
            sender_id=self._state.workflow_id,
            receiver_id=task.parent_task_id or "orchestrator",
            payload={
                "task_id": task.id,
                "error_message": error_message,
                "failure_time": datetime.utcnow().isoformat()
            }
        )
        await workflow.execute_activity(
            send_workflow_signal,
            signal.__dict__,
            start_to_close_timeout=timedelta(seconds=30)
        )


@workflow.defn
class OrchestratorWorkflow:
    """Workflow for orchestrating multiple agent workflows"""
    
    def __init__(self):
        self._state: Optional[WorkflowState] = None
        self._child_workflows: Dict[str, str] = {}  # task_id -> workflow_id
        
    @workflow.run
    async def run(self, task: Task, child_tasks: List[Task]) -> Task:
        """Main orchestrator workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Start child workflows
            await self._start_child_workflows(child_tasks)
            
            # Wait for all children to complete
            await self._wait_for_completion()
            
            # Aggregate results
            result = await self._aggregate_results()
            
            # Update task
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            
            return task
            
        except Exception as e:
            task.mark_failed(str(e))
            raise
            
    async def _start_child_workflows(self, child_tasks: List[Task]):
        """Start child workflows for each task"""
        for child_task in child_tasks:
            # Start child workflow
            child_workflow_id = await workflow.start_child_workflow(
                AgentWorkflow.run,
                child_task,
                {"agent_type": "development"},  # Default config
                id=f"child-{child_task.id}",
                start_to_close_timeout=timedelta(hours=2)
            )
            
            self._child_workflows[child_task.id] = child_workflow_id
            logger.info(f"Started child workflow {child_workflow_id} for task {child_task.id}")
            
    async def _wait_for_completion(self):
        """Wait for all child workflows to complete"""
        # Wait for all child workflows
        for task_id, workflow_id in self._child_workflows.items():
            try:
                result = await workflow.wait_for_child_workflow(workflow_id)
                logger.info(f"Child workflow {workflow_id} completed for task {task_id}")
            except exceptions.ChildWorkflowError as e:
                logger.error(f"Child workflow {workflow_id} failed: {e}")
                raise
                
    async def _aggregate_results(self) -> Dict[str, Any]:
        """Aggregate results from child workflows"""
        # This would typically involve collecting and combining results
        # from all child workflows
        return {"status": "aggregated", "child_count": len(self._child_workflows)}
        
    def _register_handlers(self):
        """Register signal and query handlers"""
        communication_manager.register_signal_handler(
            SignalType.TASK_COMPLETION,
            self._handle_child_completion
        )
        communication_manager.register_signal_handler(
            SignalType.TASK_FAILURE,
            self._handle_child_failure
        )
        
    async def _handle_child_completion(self, signal: WorkflowSignal):
        """Handle child workflow completion"""
        if self._state and signal.payload.get("task_id") in self._child_workflows:
            logger.info(f"Child task {signal.payload['task_id']} completed")
            
    async def _handle_child_failure(self, signal: WorkflowSignal):
        """Handle child workflow failure"""
        if self._state and signal.payload.get("task_id") in self._child_workflows:
            logger.error(f"Child task {signal.payload['task_id']} failed: {signal.payload['error_message']}")
            # Could implement retry logic here


class WorkflowManager:
    """Manages workflow lifecycle and communication"""
    
    def __init__(self, client):
        self.client = client
        self.task_queue = "orchestrator-task-queue"
        
    async def start_agent_workflow(self, task: Task, agent_config: Dict[str, Any]) -> str:
        """Start an agent workflow"""
        workflow_id = f"agent-{task.id}-{datetime.utcnow().timestamp()}"
        
        await self.client.start_workflow(
            AgentWorkflow.run,
            task,
            agent_config,
            id=workflow_id,
            task_queue=self.task_queue,
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(minutes=1),
                maximum_attempts=3
            )
        )
        
        return workflow_id
        
    async def start_orchestrator_workflow(self, task: Task, child_tasks: List[Task]) -> str:
        """Start an orchestrator workflow"""
        workflow_id = f"orchestrator-{task.id}-{datetime.utcnow().timestamp()}"
        
        await self.client.start_workflow(
            OrchestratorWorkflow.run,
            task,
            child_tasks,
            id=workflow_id,
            task_queue=self.task_queue,
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=5),
                maximum_interval=timedelta(minutes=5),
                maximum_attempts=2
            )
        )
        
        return workflow_id
        
    async def query_workflow(self, workflow_id: str, query_type: QueryType, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Query a workflow"""
        return await self.client.query_workflow(
            workflow_id,
            query_type.value,
            parameters
        )
        
    async def signal_workflow(self, workflow_id: str, signal_type: SignalType, payload: Dict[str, Any]):
        """Send a signal to a workflow"""
        await self.client.signal_workflow(
            workflow_id,
            signal_type.value,
            payload
        )


# Export key components
__all__ = [
    "CommunicationManager",
    "AgentWorkflow",
    "OrchestratorWorkflow",
    "WorkflowManager",
    "SignalType",
    "QueryType",
    "WorkflowSignal",
    "WorkflowQuery",
    "WorkflowState"
] 