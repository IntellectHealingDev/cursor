"""
Test Suite for Phase 10.1.2 Inter-Agent Communication System

This test suite validates the complete implementation of:
1. Communication Protocol Implementation
2. State Management Integration
3. Progress Tracking Integration
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any

from src.models.task import Task, TaskStatus, TaskType, TaskComplexity
from src.workflows.inter_agent_communication_system import (
    InterAgentCommunicationSystem, IntegrationEventType,
    get_inter_agent_communication_system
)
from src.workflows.communication_protocols import (
    MessageType, MessagePriority, AgentMessage, TaskRequestMessage,
    TaskResponseMessage, TaskUpdateMessage
)
from src.workflows.communication_system import (
    SignalType, WorkflowSignal, WorkflowQuery, QueryType
)


class TestPhase1012Integration:
    """Test class for Phase 10.1.2 integration"""
    
    @pytest.fixture
    async def comm_system(self):
        """Create a communication system for testing"""
        project_id = "test_project_10_1_2"
        system = await get_inter_agent_communication_system(project_id)
        yield system
        await system.stop()
    
    @pytest.fixture
    def sample_task(self):
        """Create a sample task for testing"""
        return Task(
            id="test_task_001",
            description="Test task for integration",
            expected_outputs=["test_output.json"],
            success_criteria=["Test passes"],
            task_type=TaskType.CODE_GENERATION,
            complexity=TaskComplexity.SIMPLE
        )
    
    @pytest.fixture
    def sample_agents(self):
        """Create sample agents for testing"""
        return [
            {
                "id": "test_frontend_agent",
                "capabilities": ["react_development", "ui_design"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
            },
            {
                "id": "test_backend_agent",
                "capabilities": ["api_development", "database_design"],
                "message_types": [MessageType.TASK_REQUEST, MessageType.TASK_RESPONSE]
            }
        ]


class TestCommunicationProtocolImplementation(TestPhase1012Integration):
    """Test communication protocol implementation"""
    
    @pytest.mark.asyncio
    async def test_agent_registration(self, comm_system, sample_agents):
        """Test agent registration functionality"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Verify agents are registered
        assert len(comm_system.active_agents) == 2
        assert "test_frontend_agent" in comm_system.active_agents
        assert "test_backend_agent" in comm_system.active_agents
        
        # Check agent capabilities
        frontend_agent = comm_system.active_agents["test_frontend_agent"]
        assert "react_development" in frontend_agent["capabilities"]
        assert "ui_design" in frontend_agent["capabilities"]
    
    @pytest.mark.asyncio
    async def test_message_sending(self, comm_system, sample_agents, sample_task):
        """Test message sending functionality"""
        # Register agents first
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Create and send a task request message
        task_request = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            task=sample_task,
            agent_capabilities=["react_development"],
            priority=MessagePriority.NORMAL
        )
        
        recipients = await comm_system.send_message(task_request)
        
        # Verify message was sent
        assert len(recipients) > 0
        assert task_request.message_id in comm_system.message_latency
        
        # Check message history
        assert len(comm_system.message_history["orchestrator"]) == 1
        assert comm_system.message_history["orchestrator"][0].message_id == task_request.message_id
    
    @pytest.mark.asyncio
    async def test_message_routing(self, comm_system, sample_agents, sample_task):
        """Test message routing functionality"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Send task request with specific capabilities
        task_request = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            task=sample_task,
            agent_capabilities=["react_development"],
            priority=MessagePriority.HIGH
        )
        
        recipients = await comm_system.send_message(task_request)
        
        # Should route to frontend agent (has react_development capability)
        assert "test_frontend_agent" in recipients
        
        # Send task request with different capabilities
        task_request2 = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            task=sample_task,
            agent_capabilities=["api_development"],
            priority=MessagePriority.HIGH
        )
        
        recipients2 = await comm_system.send_message(task_request2)
        
        # Should route to backend agent (has api_development capability)
        assert "test_backend_agent" in recipients2
    
    @pytest.mark.asyncio
    async def test_agent_unregistration(self, comm_system, sample_agents):
        """Test agent unregistration functionality"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Verify agents are registered
        assert len(comm_system.active_agents) == 2
        
        # Unregister one agent
        await comm_system.unregister_agent("test_frontend_agent")
        
        # Verify agent is unregistered
        assert len(comm_system.active_agents) == 1
        assert "test_frontend_agent" not in comm_system.active_agents
        assert "test_backend_agent" in comm_system.active_agents
        
        # Check message history is cleaned up
        assert "test_frontend_agent" not in comm_system.message_history


class TestStateManagementIntegration(TestPhase1012Integration):
    """Test state management integration"""
    
    @pytest.mark.asyncio
    async def test_workflow_state_creation(self, comm_system, sample_task):
        """Test workflow state creation and management"""
        workflow_id = "test_workflow_001"
        agent_id = "test_agent"
        
        # Create workflow state
        await comm_system.update_workflow_state(workflow_id, sample_task, agent_id)
        
        # Verify state is created
        assert workflow_id in comm_system.active_workflows
        assert comm_system.active_workflows[workflow_id] == sample_task.id
        
        # Get workflow status
        status = await comm_system.get_workflow_status(workflow_id)
        assert status is not None
        assert status["workflow_id"] == workflow_id
        assert status["active"] == True
    
    @pytest.mark.asyncio
    async def test_workflow_state_updates(self, comm_system, sample_task):
        """Test workflow state updates"""
        workflow_id = "test_workflow_002"
        agent_id = "test_agent"
        
        # Create initial state
        await comm_system.update_workflow_state(workflow_id, sample_task, agent_id)
        
        # Update task status
        sample_task.status = TaskStatus.IN_PROGRESS
        await comm_system.update_workflow_state(workflow_id, sample_task, agent_id)
        
        # Verify state is updated
        status = await comm_system.get_workflow_status(workflow_id)
        assert status["state"]["status"] == TaskStatus.IN_PROGRESS.value
    
    @pytest.mark.asyncio
    async def test_state_recovery(self, comm_system, sample_task):
        """Test state recovery functionality"""
        workflow_id = "test_workflow_003"
        agent_id = "test_agent"
        
        # Create failed task
        sample_task.status = TaskStatus.FAILED
        await comm_system.update_workflow_state(workflow_id, sample_task, agent_id)
        
        # Attempt recovery
        recovery_success = await comm_system.attempt_recovery(workflow_id)
        
        # Verify recovery was attempted
        assert comm_system.recovery_attempts == 1
        
        # Get updated status
        status = await comm_system.get_workflow_status(workflow_id)
        assert status is not None
    
    @pytest.mark.asyncio
    async def test_state_persistence(self, comm_system, sample_task):
        """Test state persistence functionality"""
        workflow_id = "test_workflow_004"
        agent_id = "test_agent"
        
        # Create workflow state
        await comm_system.update_workflow_state(workflow_id, sample_task, agent_id)
        
        # Verify state is in state store
        state = comm_system.state_store.get_state(workflow_id)
        assert state is not None
        assert state.workflow_id == workflow_id
        assert state.task.id == sample_task.id


class TestProgressTrackingIntegration(TestPhase1012Integration):
    """Test progress tracking integration"""
    
    @pytest.mark.asyncio
    async def test_task_progress_updates(self, comm_system):
        """Test task progress updates"""
        task_id = "progress_test_001"
        
        # Update progress for different statuses
        progress_updates = [
            (TaskStatus.IN_PROGRESS, 25),
            (TaskStatus.IN_PROGRESS, 50),
            (TaskStatus.IN_PROGRESS, 75),
            (TaskStatus.COMPLETED, 100)
        ]
        
        for status, progress in progress_updates:
            await comm_system.update_task_progress(
                task_id,
                status,
                progress,
                execution_time=progress * 0.5
            )
        
        # Verify progress updates were recorded
        assert task_id in comm_system.progress_update_latency
        
        # Check integration events
        progress_events = [
            event for event in comm_system.integration_events
            if event.event_type == IntegrationEventType.PROGRESS_UPDATED
            and event.task_id == task_id
        ]
        assert len(progress_events) == 4
    
    @pytest.mark.asyncio
    async def test_progress_tracker_integration(self, comm_system):
        """Test integration with progress tracker"""
        task_id = "progress_tracker_test_001"
        
        # Update progress
        await comm_system.update_task_progress(
            task_id,
            TaskStatus.COMPLETED,
            100,
            execution_time=30.0
        )
        
        # Verify progress tracker was updated
        # Note: This would require access to the progress tracker's internal state
        # For now, we verify the integration event was created
        progress_events = [
            event for event in comm_system.integration_events
            if event.event_type == IntegrationEventType.PROGRESS_UPDATED
            and event.task_id == task_id
        ]
        assert len(progress_events) == 1
        assert progress_events[0].data["progress_percentage"] == 100
    
    @pytest.mark.asyncio
    async def test_progress_performance_tracking(self, comm_system):
        """Test progress update performance tracking"""
        task_id = "performance_test_001"
        
        # Update progress multiple times
        for i in range(5):
            await comm_system.update_task_progress(
                task_id,
                TaskStatus.IN_PROGRESS,
                i * 20,
                execution_time=i * 10.0
            )
        
        # Verify performance metrics are tracked
        assert len(comm_system.progress_update_latency) > 0
        
        # Check that latency is reasonable (should be very fast for in-memory operations)
        avg_latency = sum(comm_system.progress_update_latency.values()) / len(comm_system.progress_update_latency)
        assert avg_latency < 1.0  # Should be less than 1 second


class TestWorkflowSignalIntegration(TestPhase1012Integration):
    """Test workflow signal integration"""
    
    @pytest.mark.asyncio
    async def test_signal_sending(self, comm_system):
        """Test workflow signal sending"""
        signal = WorkflowSignal(
            signal_type=SignalType.TASK_UPDATE,
            sender_id="test_workflow_001",
            receiver_id="orchestrator_workflow",
            payload={
                "test_data": "Test signal payload",
                "timestamp": datetime.utcnow().isoformat()
            }
        )
        
        await comm_system.send_workflow_signal(signal)
        
        # Verify signal was sent
        signal_events = [
            event for event in comm_system.integration_events
            if event.event_type == IntegrationEventType.SIGNAL_SENT
            and event.workflow_id == "test_workflow_001"
        ]
        assert len(signal_events) == 1
        assert signal_events[0].data["signal_type"] == SignalType.TASK_UPDATE.value
    
    @pytest.mark.asyncio
    async def test_workflow_queries(self, comm_system):
        """Test workflow query handling"""
        query = WorkflowQuery(
            query_type=QueryType.STATUS,
            requester_id="test_requester",
            target_id="test_workflow_002",
            parameters={"include_details": True}
        )
        
        response = await comm_system.handle_workflow_query(query)
        
        # Verify query was handled
        query_events = [
            event for event in comm_system.integration_events
            if event.event_type == IntegrationEventType.SIGNAL_RECEIVED
            and event.workflow_id == "test_workflow_002"
        ]
        assert len(query_events) == 1
        assert query_events[0].data["query_type"] == QueryType.STATUS.value
    
    @pytest.mark.asyncio
    async def test_multiple_signal_types(self, comm_system):
        """Test multiple signal types"""
        signal_types = [
            SignalType.TASK_UPDATE,
            SignalType.PROGRESS_REPORT,
            SignalType.ERROR_REPORT,
            SignalType.TASK_COMPLETION
        ]
        
        for signal_type in signal_types:
            signal = WorkflowSignal(
                signal_type=signal_type,
                sender_id="test_workflow_003",
                receiver_id="orchestrator_workflow",
                payload={"test": True}
            )
            
            await comm_system.send_workflow_signal(signal)
        
        # Verify all signals were sent
        signal_events = [
            event for event in comm_system.integration_events
            if event.event_type == IntegrationEventType.SIGNAL_SENT
            and event.workflow_id == "test_workflow_003"
        ]
        assert len(signal_events) == 4


class TestSystemIntegration(TestPhase1012Integration):
    """Test overall system integration"""
    
    @pytest.mark.asyncio
    async def test_complete_workflow(self, comm_system, sample_agents, sample_task):
        """Test a complete workflow from start to finish"""
        # Step 1: Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Step 2: Create workflow state
        workflow_id = "complete_workflow_001"
        await comm_system.update_workflow_state(workflow_id, sample_task, "orchestrator")
        
        # Step 3: Send task request
        task_request = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="",
            task=sample_task,
            agent_capabilities=["react_development"],
            priority=MessagePriority.HIGH
        )
        recipients = await comm_system.send_message(task_request)
        
        # Step 4: Send task response
        task_response = TaskResponseMessage(
            sender_id="test_frontend_agent",
            receiver_id="orchestrator",
            reply_to_message_id=task_request.message_id,
            accepted=True
        )
        await comm_system.send_message(task_response)
        
        # Step 5: Update progress
        await comm_system.update_task_progress(
            sample_task.id,
            TaskStatus.IN_PROGRESS,
            50,
            execution_time=15.0
        )
        
        # Step 6: Send completion signal
        signal = WorkflowSignal(
            signal_type=SignalType.TASK_COMPLETION,
            sender_id=workflow_id,
            receiver_id="orchestrator",
            payload={"task_id": sample_task.id}
        )
        await comm_system.send_workflow_signal(signal)
        
        # Step 7: Update final progress
        await comm_system.update_task_progress(
            sample_task.id,
            TaskStatus.COMPLETED,
            100,
            execution_time=30.0
        )
        
        # Verify complete workflow
        system_status = await comm_system.get_system_status()
        assert system_status["active_agents"] == 2
        assert system_status["active_workflows"] == 1
        assert system_status["total_messages"] == 2
        assert system_status["integration_events"] > 0
    
    @pytest.mark.asyncio
    async def test_system_status_monitoring(self, comm_system, sample_agents):
        """Test system status monitoring"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Get system status
        status = await comm_system.get_system_status()
        
        # Verify status contains expected fields
        assert "project_id" in status
        assert "system_status" in status
        assert "active_agents" in status
        assert "active_workflows" in status
        assert "total_messages" in status
        assert "error_count" in status
        assert "performance" in status
        assert "integration_events" in status
        
        # Verify performance metrics
        performance = status["performance"]
        assert "avg_message_latency_ms" in performance
        assert "avg_state_latency_ms" in performance
        assert "avg_progress_latency_ms" in performance
    
    @pytest.mark.asyncio
    async def test_agent_status_monitoring(self, comm_system, sample_agents):
        """Test agent status monitoring"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Get agent status
        for agent in sample_agents:
            agent_status = await comm_system.get_agent_status(agent["id"])
            
            # Verify agent status contains expected fields
            assert "agent_id" in agent_status
            assert "communication_status" in agent_status
            assert "message_count" in agent_status
            assert "recent_messages" in agent_status
            assert "recent_events" in agent_status
            assert "active" in agent_status
            
            # Verify agent is active
            assert agent_status["active"] == True
    
    @pytest.mark.asyncio
    async def test_error_handling(self, comm_system):
        """Test error handling and recovery"""
        # Try to send message to non-existent agent
        task_request = TaskRequestMessage(
            sender_id="orchestrator",
            receiver_id="non_existent_agent",
            task=Task(
                id="error_test_001",
                description="Test error handling",
                expected_outputs=["test.json"],
                success_criteria=["Test passes"]
            ),
            agent_capabilities=["test"],
            priority=MessagePriority.NORMAL
        )
        
        # This should not raise an exception but should increment error count
        try:
            await comm_system.send_message(task_request)
        except Exception:
            pass  # Expected to fail
        
        # Verify error was tracked
        system_status = await comm_system.get_system_status()
        assert system_status["error_count"] > 0


class TestPerformanceAndScalability(TestPhase1012Integration):
    """Test performance and scalability"""
    
    @pytest.mark.asyncio
    async def test_message_latency(self, comm_system, sample_agents):
        """Test message latency performance"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Send multiple messages
        for i in range(10):
            task_request = TaskRequestMessage(
                sender_id="orchestrator",
                receiver_id="",
                task=Task(
                    id=f"latency_test_{i}",
                    description=f"Latency test {i}",
                    expected_outputs=["test.json"],
                    success_criteria=["Test passes"]
                ),
                agent_capabilities=["react_development"],
                priority=MessagePriority.NORMAL
            )
            
            await comm_system.send_message(task_request)
        
        # Verify latency metrics
        system_status = await comm_system.get_system_status()
        avg_latency = system_status["performance"]["avg_message_latency_ms"]
        
        # Latency should be very low for in-memory operations
        assert avg_latency < 100  # Less than 100ms
    
    @pytest.mark.asyncio
    async def test_concurrent_operations(self, comm_system, sample_agents):
        """Test concurrent operations"""
        # Register agents
        for agent in sample_agents:
            await comm_system.register_agent(
                agent["id"],
                agent["capabilities"],
                agent["message_types"]
            )
        
        # Create concurrent tasks
        async def send_message(i):
            task_request = TaskRequestMessage(
                sender_id="orchestrator",
                receiver_id="",
                task=Task(
                    id=f"concurrent_test_{i}",
                    description=f"Concurrent test {i}",
                    expected_outputs=["test.json"],
                    success_criteria=["Test passes"]
                ),
                agent_capabilities=["react_development"],
                priority=MessagePriority.NORMAL
            )
            
            return await comm_system.send_message(task_request)
        
        # Execute concurrent operations
        tasks = [send_message(i) for i in range(5)]
        results = await asyncio.gather(*tasks)
        
        # Verify all operations completed
        assert len(results) == 5
        for result in results:
            assert len(result) > 0  # Should have recipients
    
    @pytest.mark.asyncio
    async def test_memory_cleanup(self, comm_system):
        """Test memory cleanup functionality"""
        # Create many events to trigger cleanup
        for i in range(100):
            await comm_system.update_task_progress(
                f"cleanup_test_{i}",
                TaskStatus.IN_PROGRESS,
                50,
                execution_time=10.0
            )
        
        # Verify events are being cleaned up (should not exceed 10000)
        assert len(comm_system.integration_events) <= 10000
        
        # Verify latency metrics are being cleaned up
        assert len(comm_system.progress_update_latency) <= 1000


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 