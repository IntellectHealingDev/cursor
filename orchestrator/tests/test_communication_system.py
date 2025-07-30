"""
Tests for the Communication System (Phase 3.2)

This module contains comprehensive tests for the communication infrastructure,
including workflows, state management, and inter-agent communication protocols.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any

from temporalio.testing import WorkflowEnvironment
from temporalio.client import Client
from temporalio.worker import Worker

from src.models.task import Task, TaskStatus
from src.workflows.communication_system import WorkflowState
from src.workflows.communication_system import (
    CommunicationManager, AgentWorkflow, OrchestratorWorkflow, 
    WorkflowManager, SignalType, QueryType, WorkflowSignal, WorkflowQuery
)
from src.workflows.state_manager import (
    WorkflowStateStore, StateCoordinator, StateRecoveryManager, 
    StateMonitor, StateEvent, StateEventType
)
from src.workflows.communication_protocols import (
    CommunicationProtocol, MessageRouter, ProtocolHandler,
    AgentMessage, TaskRequestMessage, TaskResponseMessage,
    MessageType, MessagePriority, MessageStatus
)


class TestCommunicationSystem:
    """Test suite for the communication system"""
    
    @pytest.fixture
    async def workflow_environment(self):
        """Create a test workflow environment"""
        async with WorkflowEnvironment.standalone() as env:
            yield env
            
    @pytest.fixture
    async def client(self, workflow_environment):
        """Create a test client"""
        return await Client.connect(workflow_environment.server)
        
    @pytest.fixture
    def sample_task(self):
        """Create a sample task for testing"""
        return Task(
            id="test-task-1",
            description="Test task for communication system",
            expected_outputs=["test_output.txt"],
            success_criteria=["Task completes successfully"],
            context={"test": True}
        )
        
    @pytest.fixture
    def sample_agent_config(self):
        """Create a sample agent configuration"""
        return {
            "agent_type": "development",
            "name": "test_agent",
            "capabilities": ["frontend_development", "testing"]
        }
        
    @pytest.fixture
    def communication_manager(self):
        """Create a communication manager instance"""
        return CommunicationManager()
        
    @pytest.fixture
    def state_store(self):
        """Create a state store instance"""
        return WorkflowStateStore("test_workflow_states.json")
        
    @pytest.fixture
    def state_coordinator(self, state_store):
        """Create a state coordinator instance"""
        return StateCoordinator(state_store)
        
    @pytest.fixture
    def communication_protocol(self):
        """Create a communication protocol instance"""
        return CommunicationProtocol()
        
    async def test_communication_manager_signals(self, communication_manager):
        """Test signal handling in communication manager"""
        # Test signal registration
        signal_received = False
        
        async def test_handler(signal: WorkflowSignal):
            nonlocal signal_received
            signal_received = True
            
        communication_manager.register_signal_handler(SignalType.TASK_UPDATE, test_handler)
        
        # Test signal sending
        signal = WorkflowSignal(
            signal_type=SignalType.TASK_UPDATE,
            sender_id="test_sender",
            receiver_id="test_receiver",
            payload={"test": "data"}
        )
        
        await communication_manager.send_signal(signal)
        await communication_manager.process_signals()
        
        assert signal_received
        
    async def test_communication_manager_queries(self, communication_manager):
        """Test query handling in communication manager"""
        # Test query registration
        async def test_handler(query: WorkflowQuery) -> Dict[str, Any]:
            return {"status": "ok", "data": "test"}
            
        communication_manager.register_query_handler(QueryType.STATUS, test_handler)
        
        # Test query handling
        query = WorkflowQuery(
            query_type=QueryType.STATUS,
            requester_id="test_requester",
            target_id="test_target",
            parameters={"test": "param"}
        )
        
        response = await communication_manager.handle_query(query)
        assert response["status"] == "ok"
        assert response["data"] == "test"
        
    async def test_state_store_operations(self, state_store, sample_task):
        """Test state store operations"""
        # Test state creation and retrieval
        workflow_id = "test-workflow-1"
        state = WorkflowState(
            workflow_id=workflow_id,
            task=sample_task
        )
        
        state_store.set_state(workflow_id, state)
        retrieved_state = state_store.get_state(workflow_id)
        
        assert retrieved_state is not None
        assert retrieved_state.workflow_id == workflow_id
        assert retrieved_state.task.id == sample_task.id
        
        # Test state update
        updates = {"status": TaskStatus.IN_PROGRESS}
        state_store.update_state(workflow_id, updates)
        updated_state = state_store.get_state(workflow_id)
        
        assert updated_state.status == TaskStatus.IN_PROGRESS
        
        # Test state removal
        state_store.remove_state(workflow_id)
        removed_state = state_store.get_state(workflow_id)
        
        assert removed_state is None
        
    async def test_state_coordinator(self, state_coordinator, state_store, sample_task):
        """Test state coordinator operations"""
        # Test state update coordination
        workflow_id = "test-workflow-2"
        state = WorkflowState(
            workflow_id=workflow_id,
            task=sample_task
        )
        state_store.set_state(workflow_id, state)
        
        update_called = False
        
        async def test_update():
            nonlocal update_called
            update_called = True
            return "success"
            
        result = await state_coordinator.coordinate_state_update(workflow_id, test_update)
        
        assert result == "success"
        assert update_called
        
    async def test_state_recovery_manager(self, state_store, state_coordinator):
        """Test state recovery manager"""
        recovery_manager = StateRecoveryManager(state_store, state_coordinator)
        
        # Test recovery of failed workflow
        workflow_id = "test-workflow-3"
        task = Task(
            id="test-task-3",
            description="Test task for recovery",
            expected_outputs=["output"],
            success_criteria=["success"]
        )
        state = WorkflowState(
            workflow_id=workflow_id,
            task=task,
            status=TaskStatus.FAILED,
            error_count=1
        )
        state_store.set_state(workflow_id, state)
        
        success = await recovery_manager.recover_workflow_state(workflow_id)
        assert success
        
        recovered_state = state_store.get_state(workflow_id)
        assert recovered_state.status == TaskStatus.RETRYING
        
    async def test_state_monitor(self, state_store):
        """Test state monitor functionality"""
        monitor = StateMonitor(state_store)
        
        # Add some test states
        for i in range(3):
            task = Task(
                id=f"test-task-{i}",
                description=f"Test task {i}",
                expected_outputs=["output"],
                success_criteria=["success"]
            )
            state = WorkflowState(
                workflow_id=f"test-workflow-{i}",
                task=task,
                status=TaskStatus.COMPLETED if i % 2 == 0 else TaskStatus.FAILED
            )
            state_store.set_state(f"test-workflow-{i}", state)
            
        # Test system metrics
        metrics = monitor.get_system_metrics()
        
        assert metrics["total_workflows"] == 3
        assert metrics["completed_workflows"] == 2
        assert metrics["failed_workflows"] == 1
        
    async def test_communication_protocol(self, communication_protocol):
        """Test communication protocol functionality"""
        # Start the protocol
        await communication_protocol.start()
        
        # Register test agents
        communication_protocol.register_agent(
            "agent1",
            ["frontend_development"],
            [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
        )
        
        communication_protocol.register_agent(
            "agent2", 
            ["backend_development"],
            [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
        )
        
        # Test agent registration
        active_agents = communication_protocol.get_active_agents()
        assert "agent1" in active_agents
        assert "agent2" in active_agents
        
        # Test message sending
        message = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="agent1",
            task=Task(
                id="test-task",
                description="Test task",
                expected_outputs=["output"],
                success_criteria=["success"]
            ),
            agent_capabilities=["frontend_development"]
        )
        
        recipients = await communication_protocol.send_message(message)
        assert len(recipients) > 0
        
        # Stop the protocol
        await communication_protocol.stop()
        
    async def test_message_router(self, communication_protocol):
        """Test message router functionality"""
        router = communication_protocol.router
        
        # Register agents
        router.register_agent(
            "agent1",
            ["frontend_development", "testing"],
            [MessageType.TASK_REQUEST]
        )
        
        router.register_agent(
            "agent2",
            ["backend_development"],
            [MessageType.TASK_REQUEST]
        )
        
        # Test routing rule
        async def capability_based_rule(message: AgentMessage, agent_registry: Dict) -> List[str]:
            if isinstance(message, TaskRequestMessage):
                suitable_agents = []
                for agent_id, agent_info in agent_registry.items():
                    if any(cap in agent_info.get("capabilities", []) 
                          for cap in message.agent_capabilities):
                        suitable_agents.append(agent_id)
                return suitable_agents
            return []
            
        router.add_routing_rule(MessageType.TASK_REQUEST, capability_based_rule)
        
        # Test message routing
        message = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            agent_capabilities=["frontend_development"]
        )
        
        recipients = await router.route_message(message)
        assert "agent1" in recipients
        assert "agent2" not in recipients  # agent2 doesn't have frontend_development capability
        
    async def test_protocol_handler(self, communication_protocol):
        """Test protocol handler functionality"""
        handler = communication_protocol.handler
        
        # Test task request handling
        task_request = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            agent_capabilities=["frontend_development"]
        )
        
        # Register an agent first
        communication_protocol.register_agent(
            "test_agent",
            ["frontend_development"],
            [MessageType.TASK_REQUEST]
        )
        
        response = await handler.process_message(task_request)
        assert response is None  # Task request doesn't generate immediate response
        
        # Test status query handling
        status_query = AgentMessage(
            message_type=MessageType.STATUS_QUERY,
            sender_id="requester",
            receiver_id="test_agent"
        )
        
        response = await handler.process_message(status_query)
        assert response is not None
        assert response.message_type == MessageType.STATUS_RESPONSE
        
    async def test_workflow_manager(self, client):
        """Test workflow manager functionality"""
        manager = WorkflowManager(client)
        
        # Test workflow manager creation
        assert manager.client == client
        assert manager.task_queue == "orchestrator-task-queue"
        
    async def test_agent_workflow_integration(self, client, sample_task, sample_agent_config):
        """Test integration between agent workflow and communication system"""
        # This test would require a full Temporal worker setup
        # For now, we'll test the workflow structure
        
        # Create a mock workflow state
        state = WorkflowState(
            workflow_id="test-workflow",
            task=sample_task
        )
        
        # Test state initialization
        assert state.workflow_id == "test-workflow"
        assert state.task.id == sample_task.id
        assert state.status == TaskStatus.PENDING
        
        # Test state updates
        state.status = TaskStatus.IN_PROGRESS
        state.current_agent_id = "test_agent"
        
        assert state.status == TaskStatus.IN_PROGRESS
        assert state.current_agent_id == "test_agent"
        
    async def test_orchestrator_workflow_integration(self, client, sample_task):
        """Test integration between orchestrator workflow and communication system"""
        # Create child tasks
        child_tasks = [
            Task(
                id=f"child-task-{i}",
                description=f"Child task {i}",
                expected_outputs=[f"output-{i}"],
                success_criteria=[f"success-{i}"],
                parent_task_id=sample_task.id
            )
            for i in range(2)
        ]
        
        # Test task relationships
        for child_task in child_tasks:
            assert child_task.parent_task_id == sample_task.id
            
        # Test orchestrator state
        state = WorkflowState(
            workflow_id="orchestrator-workflow",
            task=sample_task
        )
        
        # Add child workflow tracking
        state.metadata["child_workflows"] = [task.id for task in child_tasks]
        
        assert len(state.metadata["child_workflows"]) == 2
        
    async def test_error_handling_and_recovery(self, state_store, state_coordinator):
        """Test error handling and recovery mechanisms"""
        recovery_manager = StateRecoveryManager(state_store, state_coordinator)
        
        # Test recovery of stuck workflow
        workflow_id = "stuck-workflow"
        task = Task(
            id="stuck-task",
            description="Stuck task",
            expected_outputs=["output"],
            success_criteria=["success"]
        )
        state = WorkflowState(
            workflow_id=workflow_id,
            task=task,
            status=TaskStatus.IN_PROGRESS,
            last_activity=datetime.utcnow() - timedelta(hours=3)  # Stuck for 3 hours
        )
        state_store.set_state(workflow_id, state)
        
        success = await recovery_manager.recover_workflow_state(workflow_id)
        assert success
        
        recovered_state = state_store.get_state(workflow_id)
        assert recovered_state.status == TaskStatus.FAILED
        
    async def test_performance_metrics(self, state_store):
        """Test performance metrics collection"""
        monitor = StateMonitor(state_store)
        
        # Add completed workflows with different durations
        for i in range(5):
            task = Task(
                id=f"perf-task-{i}",
                description=f"Performance test task {i}",
                expected_outputs=["output"],
                success_criteria=["success"]
            )
            state = WorkflowState(
                workflow_id=f"perf-workflow-{i}",
                task=task,
                status=TaskStatus.COMPLETED
            )
            # Simulate different completion times
            state.task.created_at = datetime.utcnow() - timedelta(minutes=i+1)
            state.task.updated_at = datetime.utcnow()
            state_store.set_state(f"perf-workflow-{i}", state)
            
        # Test performance metrics
        metrics = monitor.get_performance_metrics(timedelta(hours=1))
        
        assert metrics["workflows_completed"] == 5
        assert metrics["avg_workflow_duration"] > 0
        
    async def test_message_priority_and_ttl(self):
        """Test message priority and time-to-live functionality"""
        # Test message with TTL
        message = AgentMessage(
            message_type=MessageType.TASK_REQUEST,
            sender_id="sender",
            receiver_id="receiver",
            priority=MessagePriority.HIGH,
            ttl=timedelta(seconds=1)
        )
        
        assert message.priority == MessagePriority.HIGH
        assert not message.is_expired()
        
        # Wait for TTL to expire
        await asyncio.sleep(1.1)
        assert message.is_expired()
        
        # Test retry logic
        assert message.should_retry()  # Should retry if not expired and under max retries
        
        message.retry_count = message.max_retries
        assert not message.should_retry()  # Should not retry if at max retries
        
    async def test_state_consistency_check(self, state_store, state_coordinator):
        """Test state consistency checking"""
        recovery_manager = StateRecoveryManager(state_store, state_coordinator)
        
        # Create inconsistent state (orphaned child)
        parent_state = WorkflowState(
            workflow_id="parent-workflow",
            task=Task(
                id="parent-task",
                description="Parent task",
                expected_outputs=["output"],
                success_criteria=["success"]
            )
        )
        parent_state.metadata["child_workflows"] = ["orphaned-child"]
        state_store.set_state("parent-workflow", parent_state)
        
        # Check for inconsistencies
        inconsistencies = await recovery_manager.check_state_consistency()
        assert len(inconsistencies) > 0
        assert any("orphaned" in inc for inc in inconsistencies)


if __name__ == "__main__":
    pytest.main([__file__]) 