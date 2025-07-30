"""
Specialized Agent Workflows for Orchestrator AI Phase 3.2

This module implements specialized workflows for different types of agents,
extending the base AgentWorkflow with agent-specific functionality.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from loguru import logger

from temporalio import workflow, activity
from temporalio.common import RetryPolicy

from ..models.task import Task, TaskStatus
from ..agents.base import BaseDevAgent
from ..agents.development import (
    FrontendDevAgent, BackendDevAgent, DatabaseDevAgent, 
    TestingAgent, CodeIntegrationAgent
)
from ..agents.planner import PlannerAgent
from ..agents.requirements import RequirementsAgent
from ..agents.test_quality_critic import TestQualityCriticAgent
from ..agents.code_reviewer import CodeReviewerAgent
from ..agents.library_evaluation import LibraryEvaluationAgent
from .communication_system import AgentWorkflow, SignalType, WorkflowSignal, WorkflowState


@activity.defn
async def create_agent(agent_type: str, agent_config: Dict[str, Any]) -> BaseDevAgent:
    """Activity to create an agent instance"""
    try:
        if agent_type == "frontend_dev":
            return FrontendDevAgent(**agent_config)
        elif agent_type == "backend_dev":
            return BackendDevAgent(**agent_config)
        elif agent_type == "database_dev":
            return DatabaseDevAgent(**agent_config)
        elif agent_type == "testing":
            return TestingAgent(**agent_config)
        elif agent_type == "code_integration":
            return CodeIntegrationAgent(**agent_config)
        elif agent_type == "planner":
            return PlannerAgent(**agent_config)
        elif agent_type == "requirements":
            return RequirementsAgent(**agent_config)
        elif agent_type == "test_quality_critic":
            return TestQualityCriticAgent(**agent_config)
        elif agent_type == "code_reviewer":
            return CodeReviewerAgent(**agent_config)
        elif agent_type == "library_evaluation":
            return LibraryEvaluationAgent(**agent_config)
        else:
            raise ValueError(f"Unknown agent type: {agent_type}")
    except Exception as e:
        logger.error(f"Error creating agent {agent_type}: {e}")
        raise


@activity.defn
async def execute_agent_task(agent: BaseDevAgent, task: Task) -> str:
    """Activity to execute a task with an agent"""
    try:
        result = await agent.execute(
            task.description,
            task_id=task.id,
            **task.context
        )
        return result
    except Exception as e:
        logger.error(f"Error executing task {task.id} with agent {agent.name}: {e}")
        raise


@workflow.defn
class DevelopmentAgentWorkflow(AgentWorkflow):
    """Workflow for development agents (frontend, backend, database, testing)"""
    
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main development workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create agent
            agent_type = agent_config.get("agent_type", "development")
            agent = await workflow.execute_activity(
                create_agent,
                agent_type,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Execute task
            result = await workflow.execute_activity(
                execute_agent_task,
                agent,
                task,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            )
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            task.context["result"] = result
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise


@workflow.defn
class PlanningAgentWorkflow(AgentWorkflow):
    """Workflow for planning agents (requirements, planner, critic)"""
    
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main planning workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create agent
            agent_type = agent_config.get("agent_type", "planner")
            agent = await workflow.execute_activity(
                create_agent,
                agent_type,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Execute task
            result = await workflow.execute_activity(
                execute_agent_task,
                agent,
                task,
                start_to_close_timeout=timedelta(hours=1),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=3),
                    maximum_attempts=3
                )
            )
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            task.context["result"] = result
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise


@workflow.defn
class QAAgentWorkflow(AgentWorkflow):
    """Workflow for QA agents (test quality critic, code reviewer)"""
    
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main QA workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create agent
            agent_type = agent_config.get("agent_type", "test_quality_critic")
            agent = await workflow.execute_activity(
                create_agent,
                agent_type,
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Execute task
            result = await workflow.execute_activity(
                execute_agent_task,
                agent,
                task,
                start_to_close_timeout=timedelta(hours=1),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=3),
                    maximum_attempts=3
                )
            )
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            task.context["result"] = result
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise


@workflow.defn
class CodeIntegrationWorkflow(AgentWorkflow):
    """Workflow for code integration and conflict resolution"""
    
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main code integration workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create code integration agent
            agent = await workflow.execute_activity(
                create_agent,
                "code_integration",
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Execute integration task
            result = await workflow.execute_activity(
                execute_agent_task,
                agent,
                task,
                start_to_close_timeout=timedelta(hours=3),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=60),
                    maximum_interval=timedelta(minutes=10),
                    maximum_attempts=5
                )
            )
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            task.context["result"] = result
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise


@workflow.defn
class RequirementsWorkflow(AgentWorkflow):
    """Workflow for requirements elicitation and formalization"""
    
    @workflow.run
    async def run(self, task: Task, agent_config: Dict[str, Any]) -> Task:
        """Main requirements workflow execution"""
        # Initialize state
        self._state = WorkflowState(
            workflow_id=workflow.info().workflow_id,
            task=task
        )
        
        # Register handlers
        self._register_handlers()
        
        try:
            # Create requirements agent
            agent = await workflow.execute_activity(
                create_agent,
                "requirements",
                agent_config,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=2)
            )
            
            self._state.current_agent_id = agent.name
            
            # Execute requirements task
            result = await workflow.execute_activity(
                execute_agent_task,
                agent,
                task,
                start_to_close_timeout=timedelta(hours=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=30),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3
                )
            )
            
            # Update task with result
            task.status = TaskStatus.COMPLETED
            task.updated_at = datetime.utcnow()
            task.context["result"] = result
            
            # Send completion signal
            await self._send_completion_signal(task)
            
            return task
            
        except Exception as e:
            # Handle failure
            task.mark_failed(str(e), agent_id=self._state.current_agent_id)
            await self._send_failure_signal(task, str(e))
            raise


# Agent workflow factory
class AgentWorkflowFactory:
    """Factory for creating appropriate agent workflows based on task type"""
    
    @staticmethod
    def create_workflow(task_type: str):
        """Create the appropriate workflow based on task type"""
        workflow_map = {
            "frontend_development": DevelopmentAgentWorkflow,
            "backend_development": DevelopmentAgentWorkflow,
            "database_development": DevelopmentAgentWorkflow,
            "testing": DevelopmentAgentWorkflow,
            "planning": PlanningAgentWorkflow,
            "requirements": RequirementsWorkflow,
            "qa": QAAgentWorkflow,
            "code_integration": CodeIntegrationWorkflow,
            "code_review": QAAgentWorkflow,
            "test_quality": QAAgentWorkflow
        }
        
        return workflow_map.get(task_type, DevelopmentAgentWorkflow)


# Export key components
__all__ = [
    "DevelopmentAgentWorkflow",
    "PlanningAgentWorkflow", 
    "QAAgentWorkflow",
    "CodeIntegrationWorkflow",
    "RequirementsWorkflow",
    "AgentWorkflowFactory",
    "create_agent",
    "execute_agent_task"
] 