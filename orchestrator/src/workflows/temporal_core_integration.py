"""
Temporal Workflow Core Integration for Phase 10.1.1

This module implements the core Temporal workflow integration that connects all
components of the Orchestrator AI system into cohesive, durable workflows.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from enum import Enum
from dataclasses import dataclass, field
import json
from loguru import logger

from temporalio import workflow, activity, exceptions
from temporalio.common import RetryPolicy, WorkflowIDReusePolicy
from temporalio.client import Client as TemporalClient
from temporalio.worker import Worker
from pydantic import BaseModel, Field

from ..models.task import Task, TaskStatus, TaskType, TaskComplexity
from ..agents.base import BaseDevAgent, DevOrchestrator
from ..agents.hierarchical_orchestrator import HierarchicalOrchestrator
from ..agents.requirements import RequirementsAgent
from ..agents.planner import PlannerAgent, CriticAgent
from ..agents.development import (
    FrontendDevAgent, BackendDevAgent, DatabaseDevAgent, 
    TestingAgent, CodeIntegrationAgent
)
from ..agents.test_quality_critic import TestQualityCriticAgent
from ..agents.error_analysis import ErrorAnalysisAgent
from ..agents.cost_monitor import CostMonitoringAgent
from ..agents.classifier_agent import ClassifierAgentSystem
from ..agents.hitl_manager import HITLManager
from ..workflows.planning_workflow import PlanningWorkflow
from ..workflows.agent_workflows import AgentWorkflowFactory
from ..workflows.communication_system import (
    CommunicationManager, WorkflowManager, SignalType, QueryType
)
from ..workflows.error_handling_workflow import ErrorHandlingWorkflow
from ..workflows.recovery_workflow import RecoveryWorkflow
from ..workflows.monitoring_workflow import MonitoringWorkflow
from ..workflows.dashboard_workflow import DashboardWorkflow
from ..workflows.hitl_workflow import HITLWorkflow
from ..workflows.cookbook_workflow import CookbookWorkflow
from ..workflows.library_evaluation_workflow import LibraryEvaluationWorkflow
from ..workflows.library_evaluation_integration import LibraryEvaluationIntegrationWorkflow
from ..workflows.performance_optimization_workflow import PerformanceOptimizationWorkflow
from ..workflows.mutation_testing_workflow import MutationTestingWorkflow
from ..workflows.requirements_integration_workflow import RequirementsIntegrationWorkflow, RequirementsIntegrationManager


class WorkflowType(str, Enum):
    """Types of workflows in the system"""
    HIERARCHICAL_ORCHESTRATOR = "hierarchical_orchestrator"
    PLANNING = "planning"
    DEVELOPMENT = "development"
    TESTING = "testing"
    INTEGRATION = "integration"
    ERROR_HANDLING = "error_handling"
    RECOVERY = "recovery"
    MONITORING = "monitoring"
    DASHBOARD = "dashboard"
    HITL = "hitl"
    COOKBOOK = "cookbook"
    LIBRARY_EVALUATION = "library_evaluation"
    LIBRARY_EVALUATION_INTEGRATION = "library_evaluation_integration"
    PERFORMANCE_OPTIMIZATION = "performance_optimization"
    MUTATION_TESTING = "mutation_testing"
    REQUIREMENTS_INTEGRATION = "requirements_integration"


@dataclass
class WorkflowConfiguration:
    """Configuration for workflow execution"""
    workflow_type: WorkflowType
    task_queue: str = "orchestrator-task-queue"
    start_to_close_timeout: timedelta = field(default_factory=lambda: timedelta(hours=2))
    retry_policy: Optional[RetryPolicy] = None
    workflow_id_reuse_policy: WorkflowIDReusePolicy = WorkflowIDReusePolicy.ALLOW_DUPLICATE


class WorkflowExecutionState(BaseModel):
    """State tracking for workflow execution"""
    workflow_id: str
    workflow_type: WorkflowType
    status: TaskStatus = TaskStatus.PENDING
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    child_workflows: List[str] = Field(default_factory=list)
    parent_workflow: Optional[str] = None
    task_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    error_count: int = 0
    last_error: Optional[str] = None


class TemporalCoreIntegration:
    """Core integration class that manages all Temporal workflows"""
    
    def __init__(self, temporal_client: TemporalClient):
        self.client = temporal_client
        self.workflow_manager = WorkflowManager(temporal_client)
        self.requirements_integration_manager = RequirementsIntegrationManager(temporal_client)
        self.communication_manager = CommunicationManager()
        self.execution_states: Dict[str, WorkflowExecutionState] = {}
        self.task_queue = "orchestrator-task-queue"
        
        # Initialize workflow configurations
        self._initialize_workflow_configurations()
        
    def _initialize_workflow_configurations(self):
        """Initialize default workflow configurations"""
        self.workflow_configs = {
            WorkflowType.HIERARCHICAL_ORCHESTRATOR: WorkflowConfiguration(
                workflow_type=WorkflowType.HIERARCHICAL_ORCHESTRATOR,
                start_to_close_timeout=timedelta(hours=8),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=30),
                    maximum_attempts=3
                )
            ),
            WorkflowType.PLANNING: WorkflowConfiguration(
                workflow_type=WorkflowType.PLANNING,
                start_to_close_timeout=timedelta(hours=4),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=3
                )
            ),
            WorkflowType.DEVELOPMENT: WorkflowConfiguration(
                workflow_type=WorkflowType.DEVELOPMENT,
                start_to_close_timeout=timedelta(hours=6),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=15),
                    maximum_attempts=5
                )
            ),
            WorkflowType.TESTING: WorkflowConfiguration(
                workflow_type=WorkflowType.TESTING,
                start_to_close_timeout=timedelta(hours=3),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            ),
            WorkflowType.INTEGRATION: WorkflowConfiguration(
                workflow_type=WorkflowType.INTEGRATION,
                start_to_close_timeout=timedelta(hours=4),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=3
                )
            ),
            WorkflowType.ERROR_HANDLING: WorkflowConfiguration(
                workflow_type=WorkflowType.ERROR_HANDLING,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=2
                )
            ),
            WorkflowType.RECOVERY: WorkflowConfiguration(
                workflow_type=WorkflowType.RECOVERY,
                start_to_close_timeout=timedelta(hours=3),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=2
                )
            ),
            WorkflowType.MONITORING: WorkflowConfiguration(
                workflow_type=WorkflowType.MONITORING,
                start_to_close_timeout=timedelta(hours=1),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=10),
                    maximum_interval=timedelta(minutes=1),
                    maximum_attempts=5
                )
            ),
            WorkflowType.DASHBOARD: WorkflowConfiguration(
                workflow_type=WorkflowType.DASHBOARD,
                start_to_close_timeout=timedelta(hours=24),  # Long-running
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            ),
            WorkflowType.HITL: WorkflowConfiguration(
                workflow_type=WorkflowType.HITL,
                start_to_close_timeout=timedelta(hours=1),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=10),
                    maximum_interval=timedelta(minutes=2),
                    maximum_attempts=3
                )
            ),
            WorkflowType.COOKBOOK: WorkflowConfiguration(
                workflow_type=WorkflowType.COOKBOOK,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            ),
            WorkflowType.LIBRARY_EVALUATION: WorkflowConfiguration(
                workflow_type=WorkflowType.LIBRARY_EVALUATION,
                start_to_close_timeout=timedelta(hours=3),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=3
                )
            ),
            WorkflowType.LIBRARY_EVALUATION_INTEGRATION: WorkflowConfiguration(
                workflow_type=WorkflowType.LIBRARY_EVALUATION_INTEGRATION,
                start_to_close_timeout=timedelta(hours=3),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=3
                )
            ),
            WorkflowType.PERFORMANCE_OPTIMIZATION: WorkflowConfiguration(
                workflow_type=WorkflowType.PERFORMANCE_OPTIMIZATION,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            ),
            WorkflowType.MUTATION_TESTING: WorkflowConfiguration(
                workflow_type=WorkflowType.MUTATION_TESTING,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            )
        }
    
    async def start_hierarchical_orchestrator_workflow(
        self, 
        project_id: str, 
        initial_request: str,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start the main hierarchical orchestrator workflow"""
        workflow_id = f"hierarchical-{project_id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.HIERARCHICAL_ORCHESTRATOR]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.HIERARCHICAL_ORCHESTRATOR,
            parent_workflow=parent_workflow_id,
            metadata={
                "project_id": project_id,
                "initial_request": initial_request
            }
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                HierarchicalOrchestratorWorkflow.run,
                project_id,
                initial_request,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started hierarchical orchestrator workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start hierarchical orchestrator workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_planning_workflow(
        self, 
        task: Task,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a planning workflow"""
        workflow_id = f"planning-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.PLANNING]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.PLANNING,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                PlanningWorkflow.run,
                task,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started planning workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start planning workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_development_workflow(
        self, 
        task: Task,
        agent_config: Dict[str, Any],
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a development workflow"""
        workflow_id = f"development-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.DEVELOPMENT]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.DEVELOPMENT,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            # Use the agent workflow factory to get the appropriate workflow
            workflow_class = AgentWorkflowFactory.create_workflow(task.task_type.value)
            
            await self.client.start_workflow(
                workflow_class.run,
                task,
                agent_config,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started development workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start development workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_error_handling_workflow(
        self, 
        task: Task,
        error_context: Dict[str, Any],
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start an error handling workflow"""
        workflow_id = f"error-handling-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.ERROR_HANDLING]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.ERROR_HANDLING,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                ErrorHandlingWorkflow.run,
                task,
                error_context,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started error handling workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start error handling workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_monitoring_workflow(
        self, 
        project_id: str,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a monitoring workflow"""
        workflow_id = f"monitoring-{project_id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.MONITORING]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.MONITORING,
            parent_workflow=parent_workflow_id,
            metadata={"project_id": project_id}
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                MonitoringWorkflow.run,
                project_id,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started monitoring workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start monitoring workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_dashboard_workflow(
        self, 
        project_id: str,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a dashboard workflow"""
        workflow_id = f"dashboard-{project_id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.DASHBOARD]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.DASHBOARD,
            parent_workflow=parent_workflow_id,
            metadata={"project_id": project_id}
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                DashboardWorkflow.run,
                project_id,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started dashboard workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start dashboard workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_requirements_integration_workflow(
        self,
        project_id: str,
        initial_request: str,
        stakeholders: List[str] = None,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a requirements integration workflow"""
        try:
            workflow_id = await self.requirements_integration_manager.start_requirements_integration(
                project_id,
                initial_request,
                stakeholders
            )
            
            # Track execution state
            execution_state = WorkflowExecutionState(
                workflow_id=workflow_id,
                workflow_type=WorkflowType.REQUIREMENTS_INTEGRATION,
                status=TaskStatus.IN_PROGRESS,
                parent_workflow=parent_workflow_id,
                metadata={
                    "project_id": project_id,
                    "initial_request": initial_request,
                    "stakeholders": stakeholders or []
                }
            )
            
            self.execution_states[workflow_id] = execution_state
            logger.info(f"Started requirements integration workflow {workflow_id} for project {project_id}")
            
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start requirements integration workflow: {e}")
            raise

    async def start_hitl_workflow(
        self, 
        request_data: Dict[str, Any],
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a HITL workflow"""
        workflow_id = f"hitl-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.HITL]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.HITL,
            parent_workflow=parent_workflow_id,
            metadata=request_data
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                HITLWorkflow.run,
                request_data,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started HITL workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start HITL workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_library_evaluation_workflow(
        self,
        task: Task,
        agent_config: Dict[str, Any],
        requirements: List[str],
        tech_stack: Dict[str, str],
        evaluation_criteria: Optional[Dict[str, Any]] = None,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a library evaluation workflow"""
        workflow_id = f"library-evaluation-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.LIBRARY_EVALUATION]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.LIBRARY_EVALUATION,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                LibraryEvaluationWorkflow.run,
                task,
                agent_config,
                requirements,
                tech_stack,
                evaluation_criteria,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started library evaluation workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start library evaluation workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise

    async def start_buy_vs_build_workflow(
        self,
        task: Task,
        agent_configs: Dict[str, Any],
        context: Dict[str, Any],
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a buy vs build decision workflow"""
        workflow_id = f"buy-vs-build-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.LIBRARY_EVALUATION]  # Use same config
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.LIBRARY_EVALUATION,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            from .buy_vs_build_orchestrator import BuyVsBuildOrchestrator
            
            await self.client.start_workflow(
                BuyVsBuildOrchestrator.run,
                task,
                agent_configs,
                context,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started buy vs build workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start buy vs build workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def start_library_evaluation_integration_workflow(
        self,
        task: Task,
        agent_configs: Dict[str, Any],
        project_description: str,
        tech_stack: Dict[str, str],
        evaluation_criteria: Optional[Dict[str, Any]] = None,
        parent_workflow_id: Optional[str] = None
    ) -> str:
        """Start a library evaluation integration workflow"""
        workflow_id = f"library-evaluation-integration-{task.id}-{datetime.utcnow().timestamp()}"
        
        config = self.workflow_configs[WorkflowType.LIBRARY_EVALUATION_INTEGRATION]
        
        # Create execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.LIBRARY_EVALUATION_INTEGRATION,
            parent_workflow=parent_workflow_id,
            task_id=task.id
        )
        self.execution_states[workflow_id] = execution_state
        
        try:
            await self.client.start_workflow(
                LibraryEvaluationIntegrationWorkflow.run,
                task,
                agent_configs,
                project_description,
                tech_stack,
                evaluation_criteria,
                id=workflow_id,
                task_queue=self.task_queue,
                start_to_close_timeout=config.start_to_close_timeout,
                retry_policy=config.retry_policy,
                workflow_id_reuse_policy=config.workflow_id_reuse_policy
            )
            
            logger.info(f"Started library evaluation integration workflow: {workflow_id}")
            return workflow_id
            
        except Exception as e:
            logger.error(f"Failed to start library evaluation integration workflow: {e}")
            execution_state.status = TaskStatus.FAILED
            execution_state.last_error = str(e)
            raise
    
    async def query_workflow_status(self, workflow_id: str) -> Dict[str, Any]:
        """Query the status of a workflow"""
        try:
            # Query the workflow directly
            result = await self.client.query_workflow(
                workflow_id,
                "status",
                {}
            )
            
            # Update execution state
            if workflow_id in self.execution_states:
                execution_state = self.execution_states[workflow_id]
                execution_state.status = TaskStatus(result.get("status", "unknown"))
                execution_state.metadata.update(result.get("metadata", {}))
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to query workflow {workflow_id}: {e}")
            return {"error": str(e)}
    
    async def signal_workflow(
        self, 
        workflow_id: str, 
        signal_type: SignalType, 
        payload: Dict[str, Any]
    ) -> bool:
        """Send a signal to a workflow"""
        try:
            await self.client.signal_workflow(
                workflow_id,
                signal_type.value,
                payload
            )
            
            logger.info(f"Sent signal {signal_type.value} to workflow {workflow_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send signal to workflow {workflow_id}: {e}")
            return False
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a workflow"""
        try:
            await self.client.cancel_workflow(workflow_id)
            
            # Update execution state
            if workflow_id in self.execution_states:
                execution_state = self.execution_states[workflow_id]
                execution_state.status = TaskStatus.CANCELLED
                execution_state.end_time = datetime.utcnow()
            
            logger.info(f"Cancelled workflow: {workflow_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to cancel workflow {workflow_id}: {e}")
            return False
    
    async def get_execution_state(self, workflow_id: str) -> Optional[WorkflowExecutionState]:
        """Get the execution state of a workflow"""
        return self.execution_states.get(workflow_id)
    
    async def get_all_execution_states(self) -> Dict[str, WorkflowExecutionState]:
        """Get all execution states"""
        return self.execution_states.copy()
    
    async def cleanup_completed_workflows(self, max_age_hours: int = 24):
        """Clean up completed workflows older than max_age_hours"""
        cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
        
        workflows_to_remove = []
        for workflow_id, execution_state in self.execution_states.items():
            if (execution_state.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED] and
                execution_state.end_time and execution_state.end_time < cutoff_time):
                workflows_to_remove.append(workflow_id)
        
        for workflow_id in workflows_to_remove:
            del self.execution_states[workflow_id]
            logger.info(f"Cleaned up completed workflow: {workflow_id}")


# Temporal Workflow Definitions

@workflow.defn
class HierarchicalOrchestratorWorkflow:
    """Main hierarchical orchestrator workflow that coordinates the entire development process"""
    
    @workflow.run
    async def run(self, project_id: str, initial_request: str) -> Dict[str, Any]:
        """Main workflow execution for hierarchical orchestration"""
        workflow_id = workflow.info().workflow_id
        
        try:
            # Initialize the hierarchical orchestrator
            orchestrator = HierarchicalOrchestrator()
            
            # Start requirements integration workflow (Phase C1.1.1)
            requirements_integration_workflow_id = await workflow.start_child_workflow(
                RequirementsIntegrationWorkflow.run,
                project_id,
                initial_request,
                ["Project Manager", "Technical Lead", "Product Owner"],
                id=f"requirements-integration-{project_id}",
                start_to_close_timeout=timedelta(hours=2)
            )
            
            # Wait for requirements integration to complete
            requirements_result = await workflow.wait_for_child_workflow(requirements_integration_workflow_id)
            
            # Start planning workflow with formalized requirements
            planning_task = Task(
                id=f"planning-{project_id}",
                description=f"Create project plan based on formalized requirements for project {project_id}",
                expected_outputs=["project_plan"],
                success_criteria=["Complete project plan with tasks and timeline"],
                context={
                    "project_id": project_id, 
                    "requirements_spec": requirements_result.requirements_spec.dict(),
                    "requirements_document": requirements_result.requirements_document
                },
                task_type=TaskType.PLANNING
            )
            
            planning_workflow_id = await workflow.start_child_workflow(
                PlanningWorkflow.run,
                planning_task,
                id=f"planning-{project_id}",
                start_to_close_timeout=timedelta(hours=4)
            )
            
            # Wait for planning to complete
            planning_result = await workflow.wait_for_child_workflow(planning_workflow_id)
            
            # Start monitoring workflow
            monitoring_workflow_id = await workflow.start_child_workflow(
                MonitoringWorkflow.run,
                project_id,
                id=f"monitoring-{project_id}",
                start_to_close_timeout=timedelta(hours=24)
            )
            
            # Start dashboard workflow
            dashboard_workflow_id = await workflow.start_child_workflow(
                DashboardWorkflow.run,
                project_id,
                id=f"dashboard-{project_id}",
                start_to_close_timeout=timedelta(hours=24)
            )
            
            # Execute the main project orchestration
            project_result = await workflow.execute_activity(
                execute_hierarchical_orchestration,
                project_id,
                planning_result,
                start_to_close_timeout=timedelta(hours=6),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(minutes=1),
                    maximum_interval=timedelta(minutes=30),
                    maximum_attempts=3
                )
            )
            
            return {
                "status": "completed",
                "project_id": project_id,
                "requirements_result": requirements_result.dict() if requirements_result else None,
                "planning_result": planning_result,
                "project_result": project_result,
                "monitoring_workflow_id": monitoring_workflow_id,
                "dashboard_workflow_id": dashboard_workflow_id
            }
            
        except Exception as e:
            logger.error(f"Hierarchical orchestrator workflow failed: {e}")
            
            # Start error handling workflow
            error_task = Task(
                id=f"error-handling-{project_id}",
                description=f"Handle error in project {project_id}",
                expected_outputs=["error_resolution"],
                success_criteria=["Error resolved or escalated"],
                context={"project_id": project_id, "error": str(e)},
                task_type=TaskType.ANALYSIS
            )
            
            error_context = {
                "project_id": project_id,
                "error_message": str(e),
                "workflow_id": workflow_id
            }
            
            await workflow.start_child_workflow(
                ErrorHandlingWorkflow.run,
                error_task,
                error_context,
                id=f"error-handling-{project_id}",
                start_to_close_timeout=timedelta(hours=2)
            )
            
            raise


@activity.defn
async def execute_hierarchical_orchestration(
    project_id: str, 
    planning_result: Dict[str, Any]
) -> Dict[str, Any]:
    """Activity to execute the hierarchical orchestration"""
    try:
        # Initialize the hierarchical orchestrator
        orchestrator = HierarchicalOrchestrator()
        
        # Execute the project orchestration
        result = await orchestrator.execute_project()
        
        return {
            "status": "success",
            "project_state": result.dict() if hasattr(result, 'dict') else str(result)
        }
        
    except Exception as e:
        logger.error(f"Error in hierarchical orchestration: {e}")
        raise


# Worker setup function
async def create_temporal_worker(
    client: TemporalClient,
    task_queue: str = "orchestrator-task-queue"
) -> Worker:
    """Create a Temporal worker with all workflows and activities"""
    
    # Collect all workflow classes
    workflows = [
        HierarchicalOrchestratorWorkflow,
        RequirementsIntegrationWorkflow,
        PlanningWorkflow,
        ErrorHandlingWorkflow,
        RecoveryWorkflow,
        MonitoringWorkflow,
        DashboardWorkflow,
        HITLWorkflow,
        CookbookWorkflow,
        LibraryEvaluationWorkflow,
        PerformanceOptimizationWorkflow,
        MutationTestingWorkflow
    ]
    
    # Add agent workflows from factory
    agent_workflow_types = [
        "frontend_development",
        "backend_development", 
        "database_development",
        "testing",
        "planning",
        "requirements",
        "qa",
        "code_integration",
        "code_review",
        "test_quality"
    ]
    
    for workflow_type in agent_workflow_types:
        workflow_class = AgentWorkflowFactory.create_workflow(workflow_type)
        workflows.append(workflow_class)
    
    # Collect all activities
    activities = [
        execute_hierarchical_orchestration,
        # Requirements integration activities
        initialize_requirements_agent,
        start_requirements_dialogue,
        process_stakeholder_response,
        formalize_requirements,
        request_stakeholder_approval,
        process_stakeholder_approvals,
        generate_requirements_documentation,
        create_traceability_records,
        # Add other activities as needed
    ]
    
    # Create worker
    worker = Worker(
        client=client,
        task_queue=task_queue,
        workflows=workflows,
        activities=activities
    )
    
    return worker


# Export key components
__all__ = [
    "TemporalCoreIntegration",
    "WorkflowType",
    "WorkflowConfiguration", 
    "WorkflowExecutionState",
    "HierarchicalOrchestratorWorkflow",
    "execute_hierarchical_orchestration",
    "create_temporal_worker"
] 