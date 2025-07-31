"""
Test suite for Phase 7.3: HITL System Integration.

This test suite covers:
1. HITL notification tools functionality
2. Error analysis agent HITL integration
3. HITL integration workflow
4. Emergency HITL workflow
5. Stalemate detection and resolution
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, List, Any

from src.tools.hitl_notification_tools import HITLNotificationTools
from src.agents.error_analysis import ErrorAnalysisAgent, ErrorAnalysisResult, AnalysisType
from src.workflows.hitl_integration_workflow import (
    HITLIntegrationWorkflow, HITLEmergencyWorkflow,
    monitor_errors_for_hitl, detect_stalemates_and_escalate,
    process_hitl_responses, escalate_urgent_hitl_requests
)
from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType
)
from src.utils.error_handling import Error, ErrorSeverity, ErrorCode


class TestHITLNotificationTools:
    """Test HITL notification tools functionality"""
    
    @pytest.fixture
    async def notification_tools(self):
        """Create HITL notification tools instance"""
        tools = HITLNotificationTools()
        await tools.initialize()
        yield tools
        await tools.cleanup()
    
    @pytest.mark.asyncio
    async def test_send_escalation_notification(self, notification_tools):
        """Test escalation notification functionality"""
        # Mock HITL manager and load balancer
        with patch.object(notification_tools.hitl_manager, 'get_request') as mock_get_request:
            mock_request = Mock()
            mock_request.model_dump.return_value = {"request_id": "test-123"}
            mock_get_request.return_value = mock_request
            
            with patch.object(notification_tools.load_balancer, 'get_emergency_operators') as mock_get_operators:
                mock_get_operators.return_value = [
                    {"operator_id": "emergency-1"},
                    {"operator_id": "emergency-2"}
                ]
                
                result = await notification_tools._send_escalation_notification({
                    "request_id": "test-123",
                    "escalation_reason": "Test escalation",
                    "urgency_level": "high"
                })
                
                assert "Escalation notification sent" in result
                assert "test-123" in result
                assert len(notification_tools.escalation_queue) == 1
    
    @pytest.mark.asyncio
    async def test_notify_operator_delivery(self, notification_tools):
        """Test operator notification delivery"""
        # Mock HITL manager
        with patch.object(notification_tools.hitl_manager, 'get_request') as mock_get_request:
            mock_request = Mock()
            mock_request.title = "Test Request"
            mock_request.description = "Test Description"
            mock_request.severity = HITLRequestSeverity.HIGH
            mock_request.urgency = HITLRequestUrgency.NORMAL
            mock_get_request.return_value = mock_request
            
            result = await notification_tools._notify_operator_delivery({
                "request_id": "test-123",
                "operator_id": "operator-1",
                "notification_type": "new_request"
            })
            
            assert "Operator notification sent" in result
            assert len(notification_tools.notification_history) > 0
    
    @pytest.mark.asyncio
    async def test_create_error_analysis_hitl(self, notification_tools):
        """Test error analysis HITL creation"""
        # Mock HITL manager
        with patch.object(notification_tools.hitl_manager, 'create_request') as mock_create_request:
            mock_request = Mock()
            mock_request.request_id = "hitl-123"
            mock_create_request.return_value = mock_request
            
            result = await notification_tools._create_error_analysis_hitl({
                "error_id": "error-123",
                "analysis_result": {"confidence_score": 0.5},
                "confidence_score": 0.5,
                "proposed_action": "Test action"
            })
            
            assert "Error analysis HITL request created" in result
            assert "hitl-123" in result
    
    @pytest.mark.asyncio
    async def test_create_stalemate_resolution_hitl(self, notification_tools):
        """Test stalemate resolution HITL creation"""
        # Mock HITL manager
        with patch.object(notification_tools.hitl_manager, 'create_request') as mock_create_request:
            mock_request = Mock()
            mock_request.request_id = "hitl-456"
            mock_create_request.return_value = mock_request
            
            result = await notification_tools._create_stalemate_resolution_hitl({
                "stalemate_type": "infinite_loop",
                "affected_agents": ["agent-1", "agent-2"],
                "stalemate_context": {"test": "context"}
            })
            
            assert "Stalemate resolution HITL request created" in result
            assert "hitl-456" in result
    
    @pytest.mark.asyncio
    async def test_create_critical_error_review_hitl(self, notification_tools):
        """Test critical error review HITL creation"""
        # Mock HITL manager
        with patch.object(notification_tools.hitl_manager, 'create_request') as mock_create_request:
            mock_request = Mock()
            mock_request.request_id = "hitl-789"
            mock_create_request.return_value = mock_request
            
            result = await notification_tools._create_critical_error_review_hitl({
                "error_id": "error-456",
                "error_severity": "critical",
                "error_context": {"test": "context"},
                "impact_assessment": "High impact"
            })
            
            assert "Critical error review HITL request created" in result
            assert "hitl-789" in result
    
    @pytest.mark.asyncio
    async def test_get_notification_status(self, notification_tools):
        """Test notification status retrieval"""
        # Add test notification
        notification_tools.notification_history["test-notification"] = {
            "status": "sent",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        result = await notification_tools._get_notification_status({
            "notification_id": "test-notification"
        })
        
        assert "test-notification" in result
        assert "sent" in result
    
    @pytest.mark.asyncio
    async def test_cancel_notification(self, notification_tools):
        """Test notification cancellation"""
        # Add test notification
        notification_tools.notification_history["test-notification"] = {
            "status": "pending",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        result = await notification_tools._cancel_notification({
            "notification_id": "test-notification",
            "reason": "Test cancellation"
        })
        
        assert "cancelled" in result
        assert notification_tools.notification_history["test-notification"]["status"] == "cancelled"


class TestErrorAnalysisAgentHITLIntegration:
    """Test error analysis agent HITL integration"""
    
    @pytest.fixture
    async def error_agent(self):
        """Create error analysis agent instance"""
        agent = ErrorAnalysisAgent()
        await agent.initialize()
        yield agent
        await agent.cleanup()
    
    @pytest.mark.asyncio
    async def test_create_hitl_request_for_error(self, error_agent):
        """Test HITL request creation for error review"""
        # Create test error
        error = Error(
            error_id="test-error-123",
            error_code=ErrorCode.API_ERROR,
            severity=ErrorSeverity.HIGH,
            message="Test error message",
            source_agent_id="test-agent",
            details={"test": "details"}
        )
        
        # Create test analysis result
        analysis = ErrorAnalysisResult(
            analysis_type=AnalysisType.TRIAGE,
            error_id="test-error-123",
            severity=ErrorSeverity.HIGH,
            confidence_score=0.5,
            requires_human_review=True
        )
        
        # Mock tool call
        with patch.object(error_agent, 'call_tool') as mock_call_tool:
            mock_call_tool.return_value = "HITL request created successfully"
            
            await error_agent._create_hitl_request_for_error(error, analysis)
            
            # Verify tool was called
            mock_call_tool.assert_called_once()
            call_args = mock_call_tool.call_args[0]
            assert call_args[0] == "create_error_analysis_hitl"
    
    @pytest.mark.asyncio
    async def test_create_critical_error_hitl(self, error_agent):
        """Test critical error HITL creation"""
        # Create test error
        error = Error(
            error_id="critical-error-123",
            error_code=ErrorCode.SECURITY_ERROR,
            severity=ErrorSeverity.CRITICAL,
            message="Critical security error",
            source_agent_id="security-agent",
            details={"security": "details"}
        )
        
        # Create test analysis result
        analysis = ErrorAnalysisResult(
            analysis_type=AnalysisType.ROOT_CAUSE,
            error_id="critical-error-123",
            severity=ErrorSeverity.CRITICAL,
            confidence_score=0.3,
            requires_human_review=True
        )
        
        # Mock tool calls
        with patch.object(error_agent, 'call_tool') as mock_call_tool:
            mock_call_tool.return_value = "Critical error HITL created"
            
            with patch.object(error_agent, '_assess_error_impact') as mock_assess:
                mock_assess.return_value = "High impact assessment"
                
                await error_agent._create_critical_error_hitl(error, analysis)
                
                # Verify tool was called
                mock_call_tool.assert_called_once()
                call_args = mock_call_tool.call_args[0]
                assert call_args[0] == "create_critical_error_review_hitl"
    
    @pytest.mark.asyncio
    async def test_create_stalemate_hitl(self, error_agent):
        """Test stalemate HITL creation"""
        # Mock tool call
        with patch.object(error_agent, 'call_tool') as mock_call_tool:
            mock_call_tool.return_value = "Stalemate HITL created"
            
            await error_agent._create_stalemate_hitl("infinite_loop", ["agent-1", "agent-2"])
            
            # Verify tool was called
            mock_call_tool.assert_called_once()
            call_args = mock_call_tool.call_args[0]
            assert call_args[0] == "create_stalemate_resolution_hitl"
    
    @pytest.mark.asyncio
    async def test_detect_infinite_loops(self, error_agent):
        """Test infinite loop detection"""
        # Create test errors
        errors = [
            Error(
                error_id=f"error-{i}",
                error_code=ErrorCode.API_ERROR,
                severity=ErrorSeverity.MEDIUM,
                message="Test error",
                source_agent_id="stuck-agent",
                details={}
            ) for i in range(6)  # More than 5 errors
        ]
        
        infinite_loop_agents = error_agent._detect_infinite_loops(errors)
        
        assert "stuck-agent" in infinite_loop_agents
    
    @pytest.mark.asyncio
    async def test_detect_resource_exhaustion(self, error_agent):
        """Test resource exhaustion detection"""
        # Create test errors
        errors = [
            Error(
                error_id="resource-error-1",
                error_code=ErrorCode.RESOURCE_ERROR,
                severity=ErrorSeverity.HIGH,
                message="Resource exhausted",
                source_agent_id="resource-agent",
                details={}
            ),
            Error(
                error_id="timeout-error-1",
                error_code=ErrorCode.TIMEOUT_ERROR,
                severity=ErrorSeverity.MEDIUM,
                message="Operation timed out",
                source_agent_id="timeout-agent",
                details={}
            )
        ]
        
        resource_exhaustion = error_agent._detect_resource_exhaustion(errors)
        
        assert "resource-agent" in resource_exhaustion
        assert "timeout-agent" in resource_exhaustion
    
    @pytest.mark.asyncio
    async def test_extract_confidence_score(self, error_agent):
        """Test confidence score extraction"""
        # Test with explicit confidence score
        text_with_score = "Analysis complete. Confidence: 0.85. Root cause identified."
        confidence = error_agent._extract_confidence_score(text_with_score)
        assert confidence == 0.85
        
        # Test with high confidence text
        high_confidence_text = "High confidence analysis shows the issue is resolved."
        confidence = error_agent._extract_confidence_score(high_confidence_text)
        assert confidence == 0.8
        
        # Test with low confidence text
        low_confidence_text = "Low confidence in this analysis."
        confidence = error_agent._extract_confidence_score(low_confidence_text)
        assert confidence == 0.3


class TestHITLIntegrationWorkflow:
    """Test HITL integration workflow"""
    
    @pytest.mark.asyncio
    async def test_monitor_errors_for_hitl(self):
        """Test error monitoring for HITL"""
        # Mock error agent
        with patch('src.workflows.hitl_integration_workflow.ErrorAnalysisAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent._get_recent_errors.return_value = []
            mock_agent.analysis_history = {}
            mock_agent._perform_triage = AsyncMock()
            mock_agent._create_hitl_request_for_error = AsyncMock()
            mock_agent._create_critical_error_hitl = AsyncMock()
            mock_agent.cleanup = AsyncMock()
            mock_agent_class.return_value = mock_agent
            
            result = await monitor_errors_for_hitl()
            
            assert "errors_analyzed" in result
            assert "hitl_requests_created" in result
            assert result["errors_analyzed"] == 0
    
    @pytest.mark.asyncio
    async def test_detect_stalemates_and_escalate(self):
        """Test stalemate detection and escalation"""
        # Mock error agent
        with patch('src.workflows.hitl_integration_workflow.ErrorAnalysisAgent') as mock_agent_class:
            mock_agent = Mock()
            mock_agent._get_recent_errors.return_value = []
            mock_agent._detect_infinite_loops.return_value = ["agent-1"]
            mock_agent._detect_resource_exhaustion.return_value = []
            mock_agent._detect_conflicting_decisions.return_value = []
            mock_agent._create_stalemate_hitl = AsyncMock()
            mock_agent.cleanup = AsyncMock()
            mock_agent_class.return_value = mock_agent
            
            result = await detect_stalemates_and_escalate()
            
            assert "stalemates_detected" in result
            assert result["stalemates_detected"] == 1
    
    @pytest.mark.asyncio
    async def test_process_hitl_responses(self):
        """Test HITL response processing"""
        # Mock HITL manager
        with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_manager_class:
            mock_manager = Mock()
            mock_request = Mock()
            mock_request.request_type = HITLRequestType.REVIEW
            mock_request.context = {"proposed_action": "Test action"}
            mock_manager.get_requests_by_status.return_value = [mock_request]
            
            mock_response = Mock()
            mock_response.response_type = HITLResponseType.APPROVED
            mock_manager.get_response.return_value = mock_response
            mock_manager.cleanup = AsyncMock()
            mock_manager_class.return_value = mock_manager
            
            result = await process_hitl_responses()
            
            assert "responses_processed" in result
            assert result["responses_processed"] == 1
    
    @pytest.mark.asyncio
    async def test_escalate_urgent_hitl_requests(self):
        """Test urgent HITL request escalation"""
        # Mock HITL manager and load balancer
        with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_manager_class:
            with patch('src.workflows.hitl_integration_workflow.HITLLoadBalancerAgent') as mock_balancer_class:
                mock_manager = Mock()
                mock_request = Mock()
                mock_request.request_id = "test-request"
                mock_request.timeout = timedelta(minutes=30)
                mock_request.created_at = datetime.utcnow() - timedelta(minutes=25)
                mock_manager.get_requests_by_status.return_value = [mock_request]
                mock_manager.cleanup = AsyncMock()
                mock_manager_class.return_value = mock_manager
                
                mock_balancer = Mock()
                mock_balancer.escalate_request = AsyncMock()
                mock_balancer.cleanup = AsyncMock()
                mock_balancer_class.return_value = mock_balancer
                
                result = await escalate_urgent_hitl_requests()
                
                assert "requests_escalated" in result
                assert result["requests_escalated"] == 1


class TestHITLEmergencyWorkflow:
    """Test emergency HITL workflow"""
    
    @pytest.mark.asyncio
    async def test_emergency_workflow_creation(self):
        """Test emergency workflow HITL request creation"""
        # Mock HITL manager
        with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_manager_class:
            mock_manager = Mock()
            mock_request = Mock()
            mock_request.request_id = "emergency-123"
            mock_manager.create_request = AsyncMock(return_value=mock_request)
            mock_manager.cleanup = AsyncMock()
            mock_manager_class.return_value = mock_manager
            
            # Mock workflow execution
            with patch('src.workflows.hitl_integration_workflow.workflow.execute_activity') as mock_execute:
                mock_execute.return_value = {"response": "approved"}
                
                # This would normally be called by Temporal, but we're testing the logic
                emergency_context = {"system": "test", "severity": "critical"}
                
                # Test the activity directly
                from src.workflows.hitl_integration_workflow import _wait_for_emergency_response
                
                with patch('src.workflows.hitl_integration_workflow.HITLManagerAgent') as mock_wait_manager:
                    mock_wait_manager_instance = Mock()
                    mock_wait_manager_instance.get_request.return_value = Mock(status=HITLRequestStatus.COMPLETED)
                    mock_wait_manager_instance.get_response.return_value = Mock(model_dump=lambda: {"response": "approved"})
                    mock_wait_manager_instance.cleanup = AsyncMock()
                    mock_wait_manager.return_value = mock_wait_manager_instance
                    
                    result = await _wait_for_emergency_response("emergency-123")
                    
                    assert result is not None
                    assert "response" in result


class TestHITLIntegrationEndToEnd:
    """End-to-end tests for HITL integration"""
    
    @pytest.mark.asyncio
    async def test_full_error_to_hitl_flow(self):
        """Test complete flow from error detection to HITL request"""
        # Create notification tools
        notification_tools = HITLNotificationTools()
        await notification_tools.initialize()
        
        try:
            # Create error analysis agent
            error_agent = ErrorAnalysisAgent()
            await error_agent.initialize()
            
            # Create test error
            error = Error(
                error_id="e2e-test-error",
                error_code=ErrorCode.API_ERROR,
                severity=ErrorSeverity.CRITICAL,
                message="Critical API error in production",
                source_agent_id="api-agent",
                details={"endpoint": "/api/critical", "status_code": 500}
            )
            
            # Perform triage
            triage_result = await error_agent._perform_triage(error)
            
            # Should require human review due to critical severity
            assert triage_result.requires_human_review
            
            # Create HITL request
            with patch.object(error_agent, 'call_tool') as mock_call_tool:
                mock_call_tool.return_value = "HITL request created: hitl-e2e-123"
                
                await error_agent._create_critical_error_hitl(error, triage_result)
                
                # Verify HITL request was created
                mock_call_tool.assert_called()
                
        finally:
            await error_agent.cleanup()
            await notification_tools.cleanup()
    
    @pytest.mark.asyncio
    async def test_stalemate_detection_and_resolution(self):
        """Test stalemate detection and resolution flow"""
        # Create notification tools
        notification_tools = HITLNotificationTools()
        await notification_tools.initialize()
        
        try:
            # Create error analysis agent
            error_agent = ErrorAnalysisAgent()
            await error_agent.initialize()
            
            # Create multiple errors from the same agent (simulating infinite loop)
            errors = [
                Error(
                    error_id=f"loop-error-{i}",
                    error_code=ErrorCode.API_ERROR,
                    severity=ErrorSeverity.MEDIUM,
                    message="Repeated API error",
                    source_agent_id="stuck-agent",
                    details={"attempt": i}
                ) for i in range(6)  # More than 5 errors
            ]
            
            # Detect infinite loops
            infinite_loop_agents = error_agent._detect_infinite_loops(errors)
            
            # Should detect the stuck agent
            assert "stuck-agent" in infinite_loop_agents
            
            # Create stalemate HITL request
            with patch.object(error_agent, 'call_tool') as mock_call_tool:
                mock_call_tool.return_value = "Stalemate HITL created: hitl-stalemate-456"
                
                await error_agent._create_stalemate_hitl("infinite_loop", infinite_loop_agents)
                
                # Verify stalemate HITL request was created
                mock_call_tool.assert_called_once()
                
        finally:
            await error_agent.cleanup()
            await notification_tools.cleanup()


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 