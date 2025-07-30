"""
Tests for Phase 6.1 HITL System.

This module contains comprehensive tests for the Human-in-the-Loop system,
including models, agents, workflows, and tools.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType,
    HITLWorkloadMetrics, HITLSystemMetrics, HITLConfiguration,
    HITLRequestSummary
)
from src.agents.hitl_manager import HITLManagerAgent
from src.agents.hitl_load_balancer import HITLLoadBalancerAgent, LoadBalancingStrategy, OperatorState
from src.workflows.hitl_workflow import HITLWorkflowInput, HITLWorkflowOutput, HITLWorkflowManager
from src.tools.hitl_tools import HITLTools


class TestHITLModels:
    """Test HITL data models"""
    
    def test_hitl_request_creation(self):
        """Test HITL request creation"""
        request = HITLRequest(
            id="test-request-1",
            type=HITLRequestType.APPROVAL,
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test-agent"
        )
        
        assert request.id == "test-request-1"
        assert request.type == HITLRequestType.APPROVAL
        assert request.severity == HITLRequestSeverity.MEDIUM
        assert request.urgency == HITLRequestUrgency.NORMAL
        assert request.status == HITLRequestStatus.PENDING
        assert request.source_agent_id == "test-agent"
    
    def test_hitl_response_creation(self):
        """Test HITL response creation"""
        response = HITLResponse(
            id="test-response-1",
            request_id="test-request-1",
            type=HITLResponseType.APPROVED,
            decision="Approved",
            responder_id="human-1",
            responder_name="John Doe"
        )
        
        assert response.id == "test-response-1"
        assert response.request_id == "test-request-1"
        assert response.type == HITLResponseType.APPROVED
        assert response.decision == "Approved"
        assert response.responder_id == "human-1"
        assert response.responder_name == "John Doe"
    
    def test_hitl_workload_metrics(self):
        """Test HITL workload metrics"""
        metrics = HITLWorkloadMetrics(
            operator_id="operator-1",
            operator_name="Test Operator",
            pending_requests=2,
            in_progress_requests=3,
            completed_today=10,
            specializations=["approval", "decision"],
            max_concurrent_requests=5
        )
        
        assert metrics.operator_id == "operator-1"
        assert metrics.operator_name == "Test Operator"
        assert metrics.pending_requests == 2
        assert metrics.in_progress_requests == 3
        assert metrics.completed_today == 10
        assert "approval" in metrics.specializations
        assert metrics.max_concurrent_requests == 5
    
    def test_hitl_system_metrics(self):
        """Test HITL system metrics"""
        metrics = HITLSystemMetrics(
            total_requests=100,
            active_requests=10,
            pending_requests=5,
            completed_requests=80,
            timed_out_requests=5,
            active_operators=3,
            total_operators=5,
            operator_utilization=0.6
        )
        
        assert metrics.total_requests == 100
        assert metrics.active_requests == 10
        assert metrics.pending_requests == 5
        assert metrics.completed_requests == 80
        assert metrics.timed_out_requests == 5
        assert metrics.active_operators == 3
        assert metrics.total_operators == 5
        assert metrics.operator_utilization == 0.6


class TestHITLManagerAgent:
    """Test HITL Manager Agent"""
    
    @pytest.fixture
    async def hitl_manager(self):
        """Create HITL manager for testing"""
        manager = HITLManagerAgent()
        await manager.start()
        yield manager
        await manager.stop()
    
    @pytest.mark.asyncio
    async def test_create_request(self, hitl_manager):
        """Test creating a HITL request"""
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Test Approval",
            description="Test approval request",
            source_agent_id="test-agent"
        )
        
        assert request.id is not None
        assert request.type == HITLRequestType.APPROVAL
        assert request.title == "Test Approval"
        assert request.status == HITLRequestStatus.PENDING
        assert request.source_agent_id == "test-agent"
    
    @pytest.mark.asyncio
    async def test_get_request(self, hitl_manager):
        """Test getting a HITL request"""
        # Create request
        created_request = await hitl_manager.create_request(
            request_type=HITLRequestType.DECISION,
            title="Test Decision",
            description="Test decision request",
            source_agent_id="test-agent"
        )
        
        # Get request
        retrieved_request = await hitl_manager.get_request(created_request.id)
        
        assert retrieved_request is not None
        assert retrieved_request.id == created_request.id
        assert retrieved_request.title == "Test Decision"
    
    @pytest.mark.asyncio
    async def test_submit_response(self, hitl_manager):
        """Test submitting a HITL response"""
        # Create request
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Test Approval",
            description="Test approval request",
            source_agent_id="test-agent"
        )
        
        # Manually assign to operator (simulate assignment)
        request.assigned_to = "operator_1"
        request.status = HITLRequestStatus.IN_PROGRESS
        hitl_manager.operators["operator_1"].in_progress_requests = 1
        
        # Submit response
        response = await hitl_manager.submit_response(
            request_id=request.id,
            response_type=HITLResponseType.APPROVED,
            decision="Approved",
            responder_id="human-1"
        )
        
        assert response.id is not None
        assert response.request_id == request.id
        assert response.type == HITLResponseType.APPROVED
        assert response.decision == "Approved"
        
        # Check request status updated
        updated_request = await hitl_manager.get_request(request.id)
        assert updated_request.status == HITLRequestStatus.COMPLETED
    
    @pytest.mark.asyncio
    async def test_get_system_metrics(self, hitl_manager):
        """Test getting system metrics"""
        # Create some requests
        await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Test 1",
            description="Test 1",
            source_agent_id="test-agent"
        )
        
        await hitl_manager.create_request(
            request_type=HITLRequestType.DECISION,
            title="Test 2",
            description="Test 2",
            source_agent_id="test-agent"
        )
        
        metrics = await hitl_manager.get_system_metrics()
        
        assert metrics.total_requests >= 2
        assert metrics.pending_requests >= 2
        assert metrics.total_operators == 3  # Default operators
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self, hitl_manager):
        """Test timeout handling"""
        # Create request with short timeout
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Timeout Test",
            description="Test timeout",
            source_agent_id="test-agent",
            timeout=timedelta(seconds=1),
            default_action="Auto-approve"
        )
        
        # Wait for timeout
        await asyncio.sleep(2)
        
        # Check timeout handling
        updated_request = await hitl_manager.get_request(request.id)
        assert updated_request.status == HITLRequestStatus.TIMEOUT
        
        # Check default action executed
        response = await hitl_manager.get_response(request.id)
        assert response is not None
        assert response.decision == "Auto-approve"


class TestHITLLoadBalancerAgent:
    """Test HITL Load Balancer Agent"""
    
    @pytest.fixture
    async def load_balancer(self):
        """Create load balancer for testing"""
        balancer = HITLLoadBalancerAgent()
        await balancer.start()
        yield balancer
        await balancer.stop()
    
    @pytest.fixture
    def sample_request(self):
        """Create sample HITL request"""
        return HITLRequest(
            id="test-request-1",
            type=HITLRequestType.APPROVAL,
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test-agent"
        )
    
    @pytest.mark.asyncio
    async def test_register_operator(self, load_balancer):
        """Test operator registration"""
        metrics = HITLWorkloadMetrics(
            operator_id="test-operator",
            operator_name="Test Operator",
            specializations=["approval"],
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("test-operator", metrics)
        
        assert "test-operator" in load_balancer.operators
        assert load_balancer.operator_states["test-operator"] == OperatorState.AVAILABLE
    
    @pytest.mark.asyncio
    async def test_select_operator_least_loaded(self, load_balancer, sample_request):
        """Test least loaded operator selection"""
        # Register operators with different loads
        op1_metrics = HITLWorkloadMetrics(
            operator_id="op1",
            operator_name="Operator 1",
            in_progress_requests=2,
            max_concurrent_requests=5
        )
        
        op2_metrics = HITLWorkloadMetrics(
            operator_id="op2",
            operator_name="Operator 2",
            in_progress_requests=1,
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("op1", op1_metrics)
        await load_balancer.register_operator("op2", op2_metrics)
        
        # Set strategy to least loaded
        await load_balancer.set_strategy(LoadBalancingStrategy.LEAST_LOADED)
        
        # Select operator
        selected = await load_balancer.select_operator(sample_request)
        
        # Should select op2 (less loaded)
        assert selected == "op2"
    
    @pytest.mark.asyncio
    async def test_select_operator_specialization_based(self, load_balancer, sample_request):
        """Test specialization-based operator selection"""
        # Register operators with different specializations
        op1_metrics = HITLWorkloadMetrics(
            operator_id="op1",
            operator_name="Operator 1",
            specializations=["decision"],
            max_concurrent_requests=5
        )
        
        op2_metrics = HITLWorkloadMetrics(
            operator_id="op2",
            operator_name="Operator 2",
            specializations=["approval"],
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("op1", op1_metrics)
        await load_balancer.register_operator("op2", op2_metrics)
        
        # Set strategy to specialization-based
        await load_balancer.set_strategy(LoadBalancingStrategy.SPECIALIZATION_BASED)
        
        # Select operator
        selected = await load_balancer.select_operator(sample_request)
        
        # Should select op2 (has approval specialization)
        assert selected == "op2"
    
    @pytest.mark.asyncio
    async def test_operator_overload_detection(self, load_balancer):
        """Test operator overload detection"""
        # Register operator
        metrics = HITLWorkloadMetrics(
            operator_id="test-operator",
            operator_name="Test Operator",
            in_progress_requests=4,
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("test-operator", metrics)
        
        # Check state (80% load should not be overloaded)
        state = await load_balancer.get_operator_state("test-operator")
        assert state == OperatorState.BUSY
        
        # Increase load to overload
        metrics.in_progress_requests = 5
        await load_balancer._update_operator_state("test-operator")
        
        state = await load_balancer.get_operator_state("test-operator")
        assert state == OperatorState.OVERLOADED
    
    @pytest.mark.asyncio
    async def test_get_load_balancer_metrics(self, load_balancer):
        """Test getting load balancer metrics"""
        # Register an operator
        metrics = HITLWorkloadMetrics(
            operator_id="test-operator",
            operator_name="Test Operator",
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("test-operator", metrics)
        
        # Get metrics
        balancer_metrics = await load_balancer.get_load_balancer_metrics()
        
        assert balancer_metrics.total_requests_processed >= 0
        assert "test-operator" in balancer_metrics.operator_utilization
    
    @pytest.mark.asyncio
    async def test_get_recommendations(self, load_balancer):
        """Test getting load balancing recommendations"""
        # Register operators with high utilization
        op1_metrics = HITLWorkloadMetrics(
            operator_id="op1",
            operator_name="Operator 1",
            in_progress_requests=4,
            max_concurrent_requests=5
        )
        
        op2_metrics = HITLWorkloadMetrics(
            operator_id="op2",
            operator_name="Operator 2",
            in_progress_requests=4,
            max_concurrent_requests=5
        )
        
        await load_balancer.register_operator("op1", op1_metrics)
        await load_balancer.register_operator("op2", op2_metrics)
        
        # Get recommendations
        recommendations = await load_balancer.get_load_balancing_recommendations()
        
        assert isinstance(recommendations, list)
        # Should have recommendation about high utilization
        assert any("high system utilization" in rec.lower() for rec in recommendations)


class TestHITLWorkflow:
    """Test HITL Workflows"""
    
    @pytest.fixture
    def mock_temporal_client(self):
        """Create mock Temporal client"""
        client = Mock()
        client.start_workflow = AsyncMock()
        client.get_workflow_handle = Mock()
        return client
    
    @pytest.fixture
    def workflow_manager(self, mock_temporal_client):
        """Create workflow manager with mock client"""
        return HITLWorkflowManager(mock_temporal_client)
    
    def test_hitl_workflow_input(self):
        """Test HITL workflow input"""
        input_data = HITLWorkflowInput(
            request_type=HITLRequestType.APPROVAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test-agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL,
            timeout=timedelta(minutes=15)
        )
        
        assert input_data.request_type == HITLRequestType.APPROVAL
        assert input_data.title == "Test Request"
        assert input_data.source_agent_id == "test-agent"
        assert input_data.timeout == timedelta(minutes=15)
    
    def test_hitl_workflow_output(self):
        """Test HITL workflow output"""
        output = HITLWorkflowOutput(
            request_id="test-request-1",
            status=HITLRequestStatus.COMPLETED,
            error=None
        )
        
        assert output.request_id == "test-request-1"
        assert output.status == HITLRequestStatus.COMPLETED
        assert output.error is None
    
    @pytest.mark.asyncio
    async def test_create_hitl_request_workflow(self, workflow_manager):
        """Test creating HITL request workflow"""
        # Mock workflow handle
        mock_handle = Mock()
        mock_handle.result = AsyncMock(return_value="test-workflow-id")
        workflow_manager.client.start_workflow.return_value = mock_handle
        
        # Create workflow
        workflow_id = await workflow_manager.create_hitl_request(
            request_type=HITLRequestType.APPROVAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test-agent"
        )
        
        assert workflow_id.startswith("hitl-request-")
        workflow_manager.client.start_workflow.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_workflow_result(self, workflow_manager):
        """Test getting workflow result"""
        # Mock workflow handle
        mock_handle = Mock()
        mock_handle.result = AsyncMock(return_value=HITLWorkflowOutput(
            request_id="test-request-1",
            status=HITLRequestStatus.COMPLETED
        ))
        workflow_manager.client.get_workflow_handle.return_value = mock_handle
        
        # Get result
        result = await workflow_manager.get_workflow_result("test-workflow-id")
        
        assert result is not None
        assert result.request_id == "test-request-1"
        assert result.status == HITLRequestStatus.COMPLETED


class TestHITLTools:
    """Test HITL MCP Tools"""
    
    @pytest.fixture
    async def hitl_tools(self):
        """Create HITL tools for testing"""
        tools = HITLTools()
        await tools.initialize()
        yield tools
        await tools.cleanup()
    
    @pytest.mark.asyncio
    async def test_create_hitl_request_tool(self, hitl_tools):
        """Test create HITL request tool"""
        arguments = {
            "request_type": "approval",
            "title": "Test Approval",
            "description": "Test approval request",
            "source_agent_id": "test-agent",
            "severity": "medium",
            "urgency": "normal"
        }
        
        result = await hitl_tools._create_hitl_request(arguments)
        
        assert "HITL request created successfully" in result
        assert "Request ID:" in result
    
    @pytest.mark.asyncio
    async def test_get_hitl_request_tool(self, hitl_tools):
        """Test get HITL request tool"""
        # First create a request
        create_args = {
            "request_type": "approval",
            "title": "Test Request",
            "description": "Test description",
            "source_agent_id": "test-agent"
        }
        
        create_result = await hitl_tools._create_hitl_request(create_args)
        request_id = create_result.split("Request ID: ")[1]
        
        # Get the request
        get_args = {"request_id": request_id}
        result = await hitl_tools._get_hitl_request(get_args)
        
        assert "HITL request details:" in result
        assert request_id in result
    
    @pytest.mark.asyncio
    async def test_submit_hitl_response_tool(self, hitl_tools):
        """Test submit HITL response tool"""
        # First create a request
        create_args = {
            "request_type": "approval",
            "title": "Test Request",
            "description": "Test description",
            "source_agent_id": "test-agent"
        }
        
        create_result = await hitl_tools._create_hitl_request(create_args)
        request_id = create_result.split("Request ID: ")[1]
        
        # Manually assign request to operator (simulate assignment)
        request = await hitl_tools.hitl_manager.get_request(request_id)
        request.assigned_to = "operator_1"
        request.status = HITLRequestStatus.IN_PROGRESS
        hitl_tools.hitl_manager.operators["operator_1"].in_progress_requests = 1
        
        # Submit response
        submit_args = {
            "request_id": request_id,
            "response_type": "approved",
            "decision": "Approved",
            "responder_id": "human-1",
            "reasoning": "Looks good"
        }
        
        result = await hitl_tools._submit_hitl_response(submit_args)
        
        assert "HITL response submitted successfully" in result
        assert "Response ID:" in result
    
    @pytest.mark.asyncio
    async def test_get_system_metrics_tool(self, hitl_tools):
        """Test get system metrics tool"""
        result = await hitl_tools._get_hitl_system_metrics({})
        
        assert "HITL system metrics:" in result
    
    @pytest.mark.asyncio
    async def test_get_operator_metrics_tool(self, hitl_tools):
        """Test get operator metrics tool"""
        result = await hitl_tools._get_hitl_operator_metrics({"operator_id": "operator_1"})
        
        assert "Operator metrics:" in result
    
    @pytest.mark.asyncio
    async def test_set_operator_availability_tool(self, hitl_tools):
        """Test set operator availability tool"""
        result = await hitl_tools._set_operator_availability({
            "operator_id": "operator_1",
            "is_available": False
        })
        
        assert "availability set to False" in result
    
    @pytest.mark.asyncio
    async def test_get_load_balancer_metrics_tool(self, hitl_tools):
        """Test get load balancer metrics tool"""
        result = await hitl_tools._get_load_balancer_metrics({})
        
        assert "Load balancer metrics:" in result
    
    @pytest.mark.asyncio
    async def test_set_load_balancing_strategy_tool(self, hitl_tools):
        """Test set load balancing strategy tool"""
        result = await hitl_tools._set_load_balancing_strategy({
            "strategy": "least_loaded"
        })
        
        assert "strategy set to least_loaded" in result
    
    @pytest.mark.asyncio
    async def test_wait_for_hitl_response_tool(self, hitl_tools):
        """Test wait for HITL response tool"""
        # First create a request
        create_args = {
            "request_type": "approval",
            "title": "Test Request",
            "description": "Test description",
            "source_agent_id": "test-agent"
        }
        
        create_result = await hitl_tools._create_hitl_request(create_args)
        request_id = create_result.split("Request ID: ")[1]
        
        # Wait for response (should timeout quickly)
        result = await hitl_tools._wait_for_hitl_response({
            "request_id": request_id,
            "timeout_minutes": 1
        })
        
        assert "Timeout waiting for response" in result
    
    @pytest.mark.asyncio
    async def test_cancel_hitl_request_tool(self, hitl_tools):
        """Test cancel HITL request tool"""
        # First create a request
        create_args = {
            "request_type": "approval",
            "title": "Test Request",
            "description": "Test description",
            "source_agent_id": "test-agent"
        }
        
        create_result = await hitl_tools._create_hitl_request(create_args)
        request_id = create_result.split("Request ID: ")[1]
        
        # Cancel the request
        result = await hitl_tools._cancel_hitl_request({"request_id": request_id})
        
        assert "cancelled successfully" in result


class TestHITLIntegration:
    """Integration tests for HITL system"""
    
    @pytest.fixture
    async def hitl_system(self):
        """Create complete HITL system for integration testing"""
        # Create manager
        manager = HITLManagerAgent()
        await manager.start()
        
        # Create load balancer
        balancer = HITLLoadBalancerAgent()
        await balancer.start()
        
        # Register operators with load balancer
        operator_metrics = await manager.get_all_operator_metrics()
        for operator_id, metrics in operator_metrics.items():
            await balancer.register_operator(operator_id, metrics)
        
        yield {
            "manager": manager,
            "balancer": balancer
        }
        
        # Cleanup
        await manager.stop()
        await balancer.stop()
    
    @pytest.mark.asyncio
    async def test_end_to_end_request_flow(self, hitl_system):
        """Test complete end-to-end HITL request flow"""
        manager = hitl_system["manager"]
        balancer = hitl_system["balancer"]
        
        # 1. Create request
        request = await manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Integration Test",
            description="End-to-end integration test",
            source_agent_id="integration-test-agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL
        )
        
        assert request.id is not None
        assert request.status == HITLRequestStatus.PENDING
        
        # 2. Select operator via load balancer
        selected_operator = await balancer.select_operator(request)
        assert selected_operator is not None
        
        # 3. Assign request to operator
        request.assigned_to = selected_operator
        request.status = HITLRequestStatus.IN_PROGRESS
        manager.operators[selected_operator].in_progress_requests += 1
        
        # 4. Submit response
        response = await manager.submit_response(
            request_id=request.id,
            response_type=HITLResponseType.APPROVED,
            decision="Approved for integration testing",
            responder_id="integration-tester",
            reasoning="All tests passed"
        )
        
        assert response.id is not None
        assert response.request_id == request.id
        assert response.type == HITLResponseType.APPROVED
        
        # 5. Verify final state
        final_request = await manager.get_request(request.id)
        assert final_request.status == HITLRequestStatus.COMPLETED
        
        # 6. Check metrics
        system_metrics = await manager.get_system_metrics()
        assert system_metrics.completed_requests >= 1
        
        balancer_metrics = await balancer.get_load_balancer_metrics()
        assert balancer_metrics.requests_distributed >= 1
    
    @pytest.mark.asyncio
    async def test_load_balancing_with_multiple_requests(self, hitl_system):
        """Test load balancing with multiple concurrent requests"""
        manager = hitl_system["manager"]
        balancer = hitl_system["balancer"]
        
        # Create multiple requests
        requests = []
        for i in range(5):
            request = await manager.create_request(
                request_type=HITLRequestType.APPROVAL,
                title=f"Load Test {i}",
                description=f"Load balancing test request {i}",
                source_agent_id="load-test-agent"
            )
            requests.append(request)
        
        # Select operators for all requests
        selected_operators = []
        for request in requests:
            operator = await balancer.select_operator(request)
            selected_operators.append(operator)
        
        # Verify distribution (should use multiple operators)
        unique_operators = set(selected_operators)
        assert len(unique_operators) > 1, "Load balancer should distribute across multiple operators"
        
        # Check load balancer metrics
        metrics = await balancer.get_load_balancer_metrics()
        assert metrics.requests_distributed == 5
    
    @pytest.mark.asyncio
    async def test_timeout_and_escalation(self, hitl_system):
        """Test timeout handling and escalation"""
        manager = hitl_system["manager"]
        
        # Create request with very short timeout
        request = await manager.create_request(
            request_type=HITLRequestType.EMERGENCY,
            title="Emergency Test",
            description="Emergency timeout test",
            source_agent_id="emergency-test-agent",
            severity=HITLRequestSeverity.CRITICAL,
            urgency=HITLRequestUrgency.URGENT,
            timeout=timedelta(seconds=2),
            default_action="Emergency approval"
        )
        
        # Wait for timeout
        await asyncio.sleep(3)
        
        # Check timeout handling
        updated_request = await manager.get_request(request.id)
        assert updated_request.status == HITLRequestStatus.TIMEOUT
        
        # Check default action executed
        response = await manager.get_response(request.id)
        assert response is not None
        assert "Emergency approval" in response.decision


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 