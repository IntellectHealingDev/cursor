"""
Tests for Phase 10.1.1: Temporal Workflow Core Integration

This test suite validates the complete integration of all Orchestrator AI components
with Temporal workflows, ensuring the cohesive workflow orchestration system
functions correctly.
"""

import pytest
import asyncio
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List
from unittest.mock import Mock, AsyncMock, patch
from loguru import logger

# Add the src directory to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from temporalio.client import Client as TemporalClient
from temporalio.worker import Worker
from temporalio.common import RetryPolicy

from src.workflows.temporal_core_integration import (
    TemporalCoreIntegration,
    create_temporal_worker,
    WorkflowType,
    WorkflowConfiguration,
    WorkflowExecutionState,
    HierarchicalOrchestratorWorkflow
)
from src.models.task import Task, TaskType, TaskStatus, TaskComplexity
from src.agents.hierarchical_orchestrator import HierarchicalOrchestrator
from src.workflows.planning_workflow import PlanningWorkflow
from src.workflows.agent_workflows import AgentWorkflowFactory
from src.workflows.monitoring_workflow import MonitoringWorkflow
from src.workflows.dashboard_workflow import DashboardWorkflow
from src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from src.workflows.hitl_workflow import HITLWorkflow
from src.workflows.communication_system import SignalType


class TestTemporalCoreIntegration:
    """Test suite for Temporal core integration"""
    
    @pytest.fixture
    async def temporal_client(self):
        """Mock Temporal client"""
        client = Mock(spec=TemporalClient)
        client.start_workflow = AsyncMock()
        client.query_workflow = AsyncMock()
        client.signal_workflow = AsyncMock()
        client.cancel_workflow = AsyncMock()
        client.close = AsyncMock()
        return client
    
    @pytest.fixture
    def temporal_integration(self, temporal_client):
        """Temporal integration instance"""
        return TemporalCoreIntegration(temporal_client)
    
    @pytest.fixture
    def sample_task(self):
        """Sample task for testing"""
        return Task(
            id="test-task-123",
            description="Test task for integration testing",
            expected_outputs=["test_output"],
            success_criteria=["Test criteria met"],
            context={"test": True},
            task_type=TaskType.CODE_GENERATION,
            complexity=TaskComplexity.SIMPLE
        )
    
    def test_workflow_configurations_initialization(self, temporal_integration):
        """Test that workflow configurations are properly initialized"""
        # Check that all workflow types have configurations
        expected_types = [
            WorkflowType.HIERARCHICAL_ORCHESTRATOR,
            WorkflowType.PLANNING,
            WorkflowType.DEVELOPMENT,
            WorkflowType.TESTING,
            WorkflowType.INTEGRATION,
            WorkflowType.ERROR_HANDLING,
            WorkflowType.RECOVERY,
            WorkflowType.MONITORING,
            WorkflowType.DASHBOARD,
            WorkflowType.HITL,
            WorkflowType.COOKBOOK,
            WorkflowType.LIBRARY_EVALUATION,
            WorkflowType.PERFORMANCE_OPTIMIZATION,
            WorkflowType.MUTATION_TESTING
        ]
        
        for workflow_type in expected_types:
            assert workflow_type in temporal_integration.workflow_configs
            config = temporal_integration.workflow_configs[workflow_type]
            assert isinstance(config, WorkflowConfiguration)
            assert config.workflow_type == workflow_type
            assert config.task_queue == "orchestrator-task-queue"
            assert config.start_to_close_timeout is not None
    
    def test_workflow_configuration_defaults(self, temporal_integration):
        """Test workflow configuration default values"""
        config = temporal_integration.workflow_configs[WorkflowType.PLANNING]
        
        assert config.task_queue == "orchestrator-task-queue"
        assert isinstance(config.start_to_close_timeout, timedelta)
        assert config.retry_policy is not None
        assert isinstance(config.retry_policy, RetryPolicy)
    
    @pytest.mark.asyncio
    async def test_start_hierarchical_orchestrator_workflow(self, temporal_integration, temporal_client):
        """Test starting hierarchical orchestrator workflow"""
        project_id = "test-project"
        initial_request = "Build a test application"
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_hierarchical_orchestrator_workflow(
            project_id, initial_request
        )
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == HierarchicalOrchestratorWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.HIERARCHICAL_ORCHESTRATOR
        assert execution_state.metadata["project_id"] == project_id
        assert execution_state.metadata["initial_request"] == initial_request
    
    @pytest.mark.asyncio
    async def test_start_planning_workflow(self, temporal_integration, temporal_client, sample_task):
        """Test starting planning workflow"""
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_planning_workflow(sample_task)
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == PlanningWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.PLANNING
        assert execution_state.task_id == sample_task.id
    
    @pytest.mark.asyncio
    async def test_start_development_workflow(self, temporal_integration, temporal_client, sample_task):
        """Test starting development workflow"""
        agent_config = {"agent_type": "backend_dev", "llm_model": "gpt-4o"}
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_development_workflow(
            sample_task, agent_config
        )
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.DEVELOPMENT
        assert execution_state.task_id == sample_task.id
    
    @pytest.mark.asyncio
    async def test_start_error_handling_workflow(self, temporal_integration, temporal_client, sample_task):
        """Test starting error handling workflow"""
        error_context = {"error_message": "Test error", "severity": "high"}
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_error_handling_workflow(
            sample_task, error_context
        )
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == ErrorHandlingWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.ERROR_HANDLING
        assert execution_state.task_id == sample_task.id
    
    @pytest.mark.asyncio
    async def test_start_monitoring_workflow(self, temporal_integration, temporal_client):
        """Test starting monitoring workflow"""
        project_id = "test-project"
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_monitoring_workflow(project_id)
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == MonitoringWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.MONITORING
        assert execution_state.metadata["project_id"] == project_id
    
    @pytest.mark.asyncio
    async def test_start_dashboard_workflow(self, temporal_integration, temporal_client):
        """Test starting dashboard workflow"""
        project_id = "test-project"
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_dashboard_workflow(project_id)
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == DashboardWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.DASHBOARD
        assert execution_state.metadata["project_id"] == project_id
    
    @pytest.mark.asyncio
    async def test_start_hitl_workflow(self, temporal_integration, temporal_client):
        """Test starting HITL workflow"""
        request_data = {
            "request_type": "test_request",
            "question": "Test question?",
            "timeout_minutes": 10
        }
        
        # Mock workflow ID
        temporal_client.start_workflow.return_value = None
        
        workflow_id = await temporal_integration.start_hitl_workflow(request_data)
        
        # Verify workflow was started
        temporal_client.start_workflow.assert_called_once()
        call_args = temporal_client.start_workflow.call_args
        
        # Check that the correct workflow function was called
        assert call_args[0][0] == HITLWorkflow.run
        
        # Check that execution state was created
        assert workflow_id in temporal_integration.execution_states
        execution_state = temporal_integration.execution_states[workflow_id]
        assert execution_state.workflow_type == WorkflowType.HITL
        assert execution_state.metadata == request_data
    
    @pytest.mark.asyncio
    async def test_query_workflow_status(self, temporal_integration, temporal_client):
        """Test querying workflow status"""
        workflow_id = "test-workflow-123"
        mock_status = {"status": "running", "progress": 50}
        
        temporal_client.query_workflow.return_value = mock_status
        
        # Create an execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.PLANNING
        )
        temporal_integration.execution_states[workflow_id] = execution_state
        
        result = await temporal_integration.query_workflow_status(workflow_id)
        
        # Verify query was made
        temporal_client.query_workflow.assert_called_once_with(
            workflow_id, "status", {}
        )
        
        # Verify result
        assert result == mock_status
        
        # Verify execution state was updated
        assert execution_state.status == TaskStatus("running")
    
    @pytest.mark.asyncio
    async def test_signal_workflow(self, temporal_integration, temporal_client):
        """Test sending signal to workflow"""
        workflow_id = "test-workflow-123"
        signal_type = SignalType.TASK_UPDATE
        payload = {"update": "test"}
        
        temporal_client.signal_workflow.return_value = None
        
        result = await temporal_integration.signal_workflow(workflow_id, signal_type, payload)
        
        # Verify signal was sent
        temporal_client.signal_workflow.assert_called_once_with(
            workflow_id, signal_type.value, payload
        )
        
        # Verify result
        assert result is True
    
    @pytest.mark.asyncio
    async def test_cancel_workflow(self, temporal_integration, temporal_client):
        """Test cancelling workflow"""
        workflow_id = "test-workflow-123"
        
        temporal_client.cancel_workflow.return_value = None
        
        # Create an execution state
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.PLANNING
        )
        temporal_integration.execution_states[workflow_id] = execution_state
        
        result = await temporal_integration.cancel_workflow(workflow_id)
        
        # Verify workflow was cancelled
        temporal_client.cancel_workflow.assert_called_once_with(workflow_id)
        
        # Verify result
        assert result is True
        
        # Verify execution state was updated
        assert execution_state.status == TaskStatus.CANCELLED
        assert execution_state.end_time is not None
    
    @pytest.mark.asyncio
    async def test_get_execution_state(self, temporal_integration):
        """Test getting execution state"""
        workflow_id = "test-workflow-123"
        execution_state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=WorkflowType.PLANNING
        )
        temporal_integration.execution_states[workflow_id] = execution_state
        
        result = await temporal_integration.get_execution_state(workflow_id)
        
        assert result == execution_state
    
    @pytest.mark.asyncio
    async def test_get_all_execution_states(self, temporal_integration):
        """Test getting all execution states"""
        # Create multiple execution states
        states = {}
        for i in range(3):
            workflow_id = f"test-workflow-{i}"
            execution_state = WorkflowExecutionState(
                workflow_id=workflow_id,
                workflow_type=WorkflowType.PLANNING
            )
            states[workflow_id] = execution_state
            temporal_integration.execution_states[workflow_id] = execution_state
        
        result = await temporal_integration.get_all_execution_states()
        
        assert len(result) == 3
        for workflow_id, state in states.items():
            assert workflow_id in result
            assert result[workflow_id] == state
    
    @pytest.mark.asyncio
    async def test_cleanup_completed_workflows(self, temporal_integration):
        """Test cleaning up completed workflows"""
        # Create execution states with different statuses
        now = datetime.utcnow()
        
        # Completed workflow (should be cleaned up)
        completed_state = WorkflowExecutionState(
            workflow_id="completed-workflow",
            workflow_type=WorkflowType.PLANNING,
            status=TaskStatus.COMPLETED,
            end_time=now - timedelta(hours=2)  # 2 hours old
        )
        temporal_integration.execution_states["completed-workflow"] = completed_state
        
        # Running workflow (should not be cleaned up)
        running_state = WorkflowExecutionState(
            workflow_id="running-workflow",
            workflow_type=WorkflowType.PLANNING,
            status=TaskStatus.IN_PROGRESS,
            end_time=None
        )
        temporal_integration.execution_states["running-workflow"] = running_state
        
        # Recent completed workflow (should not be cleaned up)
        recent_state = WorkflowExecutionState(
            workflow_id="recent-workflow",
            workflow_type=WorkflowType.PLANNING,
            status=TaskStatus.COMPLETED,
            end_time=now - timedelta(minutes=30)  # 30 minutes old
        )
        temporal_integration.execution_states["recent-workflow"] = recent_state
        
        await temporal_integration.cleanup_completed_workflows(max_age_hours=1)
        
        # Verify only the old completed workflow was removed
        assert "completed-workflow" not in temporal_integration.execution_states
        assert "running-workflow" in temporal_integration.execution_states
        assert "recent-workflow" in temporal_integration.execution_states
    
    @pytest.mark.asyncio
    async def test_workflow_startup_error_handling(self, temporal_integration, temporal_client):
        """Test error handling when starting workflows fails"""
        temporal_client.start_workflow.side_effect = Exception("Connection failed")
        
        project_id = "test-project"
        initial_request = "Build a test application"
        
        with pytest.raises(Exception, match="Connection failed"):
            await temporal_integration.start_hierarchical_orchestrator_workflow(
                project_id, initial_request
            )
        
        # Verify execution state was marked as failed
        workflow_id = f"hierarchical-{project_id}-{datetime.utcnow().timestamp()}"
        # Note: The actual workflow_id generation includes timestamp, so we check the pattern
        failed_states = [
            state for state in temporal_integration.execution_states.values()
            if state.status == TaskStatus.FAILED and "Connection failed" in str(state.last_error)
        ]
        assert len(failed_states) > 0


class TestWorkflowExecutionState:
    """Test suite for WorkflowExecutionState"""
    
    def test_workflow_execution_state_creation(self):
        """Test creating WorkflowExecutionState"""
        workflow_id = "test-workflow"
        workflow_type = WorkflowType.PLANNING
        
        state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=workflow_type
        )
        
        assert state.workflow_id == workflow_id
        assert state.workflow_type == workflow_type
        assert state.status == TaskStatus.PENDING
        assert state.start_time is not None
        assert state.end_time is None
        assert state.child_workflows == []
        assert state.parent_workflow is None
        assert state.task_id is None
        assert state.metadata == {}
        assert state.error_count == 0
        assert state.last_error is None
    
    def test_workflow_execution_state_with_metadata(self):
        """Test creating WorkflowExecutionState with metadata"""
        workflow_id = "test-workflow"
        workflow_type = WorkflowType.DEVELOPMENT
        metadata = {"project_id": "test-project", "priority": "high"}
        
        state = WorkflowExecutionState(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            metadata=metadata
        )
        
        assert state.metadata == metadata
        assert state.metadata["project_id"] == "test-project"
        assert state.metadata["priority"] == "high"


class TestWorkflowConfiguration:
    """Test suite for WorkflowConfiguration"""
    
    def test_workflow_configuration_creation(self):
        """Test creating WorkflowConfiguration"""
        workflow_type = WorkflowType.PLANNING
        config = WorkflowConfiguration(workflow_type=workflow_type)
        
        assert config.workflow_type == workflow_type
        assert config.task_queue == "orchestrator-task-queue"
        assert isinstance(config.start_to_close_timeout, timedelta)
        assert config.retry_policy is None
    
    def test_workflow_configuration_with_custom_values(self):
        """Test creating WorkflowConfiguration with custom values"""
        workflow_type = WorkflowType.DEVELOPMENT
        task_queue = "custom-queue"
        timeout = timedelta(hours=5)
        retry_policy = RetryPolicy(maximum_attempts=3)
        
        config = WorkflowConfiguration(
            workflow_type=workflow_type,
            task_queue=task_queue,
            start_to_close_timeout=timeout,
            retry_policy=retry_policy
        )
        
        assert config.workflow_type == workflow_type
        assert config.task_queue == task_queue
        assert config.start_to_close_timeout == timeout
        assert config.retry_policy == retry_policy


class TestAgentWorkflowFactory:
    """Test suite for AgentWorkflowFactory"""
    
    def test_create_workflow_for_development_tasks(self):
        """Test creating workflows for development tasks"""
        workflow_types = [
            "frontend_development",
            "backend_development",
            "database_development",
            "testing"
        ]
        
        for workflow_type in workflow_types:
            workflow_class = AgentWorkflowFactory.create_workflow(workflow_type)
            assert workflow_class is not None
            # All development workflows should use the same base class
            assert "DevelopmentAgentWorkflow" in workflow_class.__name__
    
    def test_create_workflow_for_planning_tasks(self):
        """Test creating workflows for planning tasks"""
        workflow_class = AgentWorkflowFactory.create_workflow("planning")
        assert workflow_class is not None
        assert "PlanningAgentWorkflow" in workflow_class.__name__
    
    def test_create_workflow_for_qa_tasks(self):
        """Test creating workflows for QA tasks"""
        workflow_types = ["qa", "code_review", "test_quality"]
        
        for workflow_type in workflow_types:
            workflow_class = AgentWorkflowFactory.create_workflow(workflow_type)
            assert workflow_class is not None
            assert "QAAgentWorkflow" in workflow_class.__name__
    
    def test_create_workflow_for_unknown_type(self):
        """Test creating workflow for unknown type defaults to development"""
        workflow_class = AgentWorkflowFactory.create_workflow("unknown_type")
        assert workflow_class is not None
        assert "DevelopmentAgentWorkflow" in workflow_class.__name__


@pytest.mark.asyncio
async def test_create_temporal_worker():
    """Test creating Temporal worker"""
    # Mock client
    client = Mock(spec=TemporalClient)
    
    # Mock worker creation
    with patch('src.workflows.temporal_core_integration.Worker') as mock_worker_class:
        mock_worker = Mock(spec=Worker)
        mock_worker_class.return_value = mock_worker
        
        worker = await create_temporal_worker(client, "test-queue")
        
        # Verify worker was created with correct parameters
        mock_worker_class.assert_called_once()
        call_args = mock_worker_class.call_args
        
        assert call_args[1]["client"] == client
        assert call_args[1]["task_queue"] == "test-queue"
        assert "workflows" in call_args[1]
        assert "activities" in call_args[1]
        
        assert worker == mock_worker


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 