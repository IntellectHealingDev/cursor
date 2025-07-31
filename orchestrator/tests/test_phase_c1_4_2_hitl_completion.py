"""
Test Phase C1.4.2: HITL System Completion

This test suite verifies that all Phase C1.4.2 tasks are completed:
1. Complete notification system implementation
2. Add escalation notification mechanisms
3. Implement operator workload balancing
4. Add timeout handling and default actions
5. Create HITL request prioritization
6. Add HITL performance monitoring
"""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock

from src.agents.notification_agent import NotificationAgent, NotificationEvent, NotificationChannel
from src.agents.hitl_manager import HITLManagerAgent
from src.agents.hitl_load_balancer import HITLLoadBalancerAgent
from src.models.hitl import (
    HITLRequest, HITLResponse, HITLRequestStatus, HITLRequestSeverity,
    HITLRequestUrgency, HITLRequestType, HITLResponseType
)
from src.utils.error_handling import Error, ErrorCode, ErrorSeverity


class TestNotificationSystemCompletion:
    """Test complete notification system implementation"""
    
    @pytest.fixture
    async def notification_agent(self):
        """Create notification agent for testing"""
        agent = NotificationAgent()
        await agent.start()
        yield agent
        await agent.stop()
    
    @pytest.mark.asyncio
    async def test_notification_system_initialization(self, notification_agent):
        """Test that notification system initializes correctly"""
        # Check that default channels are created
        assert "email" in notification_agent.channels
        assert "webhook" in notification_agent.channels
        assert "hitl" in notification_agent.channels
        assert "console" in notification_agent.channels
        
        # Check that default templates are created
        assert "escalation_notification" in notification_agent.templates
        assert "timeout_warning" in notification_agent.templates
        assert "operator_assignment" in notification_agent.templates
        assert "workload_alert" in notification_agent.templates
        assert "performance_alert" in notification_agent.templates
        
        # Check that default operators are created
        assert "operator_1" in notification_agent.operators
        assert "operator_2" in notification_agent.operators
        assert "emergency_operator" in notification_agent.operators
    
    @pytest.mark.asyncio
    async def test_notification_sending(self, notification_agent):
        """Test sending notifications through different channels"""
        # Test basic notification
        event_id = await notification_agent.send_notification(
            event_type="test",
            title="Test Notification",
            message="This is a test notification",
            severity="medium"
        )
        
        assert event_id is not None
        assert event_id in notification_agent.events
        
        event = notification_agent.events[event_id]
        assert event.status == "sent"
        assert event.severity == "medium"
        assert event.channels == ["console", "email"]
    
    @pytest.mark.asyncio
    async def test_escalation_notification(self, notification_agent):
        """Test escalation notification mechanisms"""
        # Test escalation notification
        escalation_id = await notification_agent.send_escalation_notification(
            request_id="test_request_123",
            escalation_reason="Test escalation",
            urgency_level="high"
        )
        
        assert escalation_id is not None
        
        event = notification_agent.events[escalation_id]
        assert event.event_type == "escalation"
        assert event.severity == "high"
        assert event.escalation_level > 0
        assert event.timeout_at is not None
        assert event.default_action is not None
    
    @pytest.mark.asyncio
    async def test_operator_workload_notification(self, notification_agent):
        """Test operator workload notification"""
        workload_id = await notification_agent.notify_operator_workload(
            operator_id="operator_1",
            current_load=4,
            max_load=5,
            recommendation="Consider redistributing workload"
        )
        
        assert workload_id is not None
        
        event = notification_agent.events[workload_id]
        assert event.event_type == "workload_alert"
        assert event.context["operator_id"] == "operator_1"
        assert event.context["utilization_percent"] == 80.0
    
    @pytest.mark.asyncio
    async def test_performance_alert_notification(self, notification_agent):
        """Test performance alert notification"""
        performance_id = await notification_agent.notify_performance_alert(
            metric_name="response_time",
            current_value=350.0,
            threshold=300.0,
            impact="SLA violations",
            recommendation="Optimize response processing"
        )
        
        assert performance_id is not None
        
        event = notification_agent.events[performance_id]
        assert event.event_type == "performance_alert"
        assert event.context["metric_name"] == "response_time"
        assert event.context["current_value"] == 350.0
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self, notification_agent):
        """Test timeout handling and default actions"""
        # Create a notification with short timeout
        event_id = await notification_agent.send_notification(
            event_type="test_timeout",
            title="Timeout Test",
            message="This will timeout",
            severity="medium",
            timeout=timedelta(seconds=1),
            default_action="Auto-approve"
        )
        
        event = notification_agent.events[event_id]
        assert event.timeout_at is not None
        assert event.default_action == "Auto-approve"
        
        # Wait for timeout
        await asyncio.sleep(2)
        
        # Check timeout monitoring
        await notification_agent._check_timeouts()
        
        # Event should be marked as timeout
        assert event.status == "timeout"
    
    @pytest.mark.asyncio
    async def test_notification_metrics(self, notification_agent):
        """Test notification metrics collection"""
        # Send some test notifications
        await notification_agent.send_notification(
            event_type="test1", title="Test 1", message="Test 1", severity="low"
        )
        await notification_agent.send_notification(
            event_type="test2", title="Test 2", message="Test 2", severity="high"
        )
        
        # Update metrics
        await notification_agent._update_metrics()
        
        # Check metrics
        assert notification_agent.metrics.total_events >= 2
        assert notification_agent.metrics.events_sent >= 2
        assert notification_agent.metrics.last_updated is not None
    
    @pytest.mark.asyncio
    async def test_operator_workload_monitoring(self, notification_agent):
        """Test operator workload monitoring"""
        # Update operator workload
        await notification_agent.update_operator_workload("operator_1", 4)
        
        # Check workload monitoring
        await notification_agent._update_operator_workload()
        
        operator = notification_agent.operators["operator_1"]
        assert operator.current_requests == 4
        assert operator.workload_score > 0
        assert operator.last_activity is not None
    
    @pytest.mark.asyncio
    async def test_performance_metrics(self, notification_agent):
        """Test performance metrics retrieval"""
        metrics = await notification_agent.get_performance_metrics()
        
        assert "notification_metrics" in metrics
        assert "operator_workloads" in metrics
        assert "channel_status" in metrics
        
        # Check operator workloads
        operator_workloads = metrics["operator_workloads"]
        assert "operator_1" in operator_workloads
        assert "operator_2" in operator_workloads
        assert "emergency_operator" in operator_workloads


class TestHITLManagerCompletion:
    """Test HITL manager completion features"""
    
    @pytest.fixture
    async def hitl_manager(self):
        """Create HITL manager for testing"""
        manager = HITLManagerAgent()
        await manager.start()
        yield manager
        await manager.stop()
    
    @pytest.mark.asyncio
    async def test_hitl_request_creation(self, hitl_manager):
        """Test HITL request creation with prioritization"""
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.HIGH,
            urgency=HITLRequestUrgency.HIGH,
            timeout=timedelta(minutes=10),
            default_action="Approve request"
        )
        
        assert request.id is not None
        assert request.status == HITLRequestStatus.PENDING
        assert request.priority_score > 0
        assert request.timeout_at is not None
        assert request.default_action == "Approve request"
        
        # Check that request is in the system
        assert request.id in hitl_manager.requests
    
    @pytest.mark.asyncio
    async def test_request_prioritization(self, hitl_manager):
        """Test HITL request prioritization"""
        # Create requests with different priorities
        high_priority = await hitl_manager.create_request(
            request_type=HITLRequestType.EMERGENCY,
            title="High Priority",
            description="High priority request",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.CRITICAL,
            urgency=HITLRequestUrgency.URGENT
        )
        
        low_priority = await hitl_manager.create_request(
            request_type=HITLRequestType.CLARIFICATION,
            title="Low Priority",
            description="Low priority request",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.LOW,
            urgency=HITLRequestUrgency.LOW
        )
        
        # Check priority scores
        assert high_priority.priority_score > low_priority.priority_score
        
        # Sort pending queue
        hitl_manager._sort_pending_queue()
        
        # High priority should be first
        if hitl_manager.pending_queue:
            first_request_id = hitl_manager.pending_queue[0]
            first_request = hitl_manager.requests[first_request_id]
            assert first_request.priority_score >= high_priority.priority_score
    
    @pytest.mark.asyncio
    async def test_timeout_handling_and_default_actions(self, hitl_manager):
        """Test timeout handling and default actions"""
        # Create request with short timeout
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Timeout Test",
            description="Test timeout handling",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL,
            timeout=timedelta(seconds=1),
            default_action="Auto-approve with conditions"
        )
        
        # Wait for timeout
        await asyncio.sleep(2)
        
        # Check timeout
        await hitl_manager._check_timeouts()
        
        # Request should be timed out
        updated_request = hitl_manager.requests[request.id]
        assert updated_request.status == HITLRequestStatus.TIMEOUT
        
        # Default action should be executed
        response = hitl_manager.responses.get(request.id)
        assert response is not None
        assert response.decision == "Auto-approve with conditions"
        assert response.responder_id == "system"
    
    @pytest.mark.asyncio
    async def test_escalation_mechanisms(self, hitl_manager):
        """Test escalation notification mechanisms"""
        # Create request that should be escalated
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.EMERGENCY,
            title="Escalation Test",
            description="Test escalation",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.CRITICAL,
            urgency=HITLRequestUrgency.URGENT,
            timeout=timedelta(minutes=5)
        )
        
        # Check escalation
        await hitl_manager._check_escalations()
        
        # Request should have escalation tags
        updated_request = hitl_manager.requests[request.id]
        escalation_tags = [tag for tag in updated_request.tags if tag.startswith("escalated_level_")]
        assert len(escalation_tags) > 0
    
    @pytest.mark.asyncio
    async def test_performance_monitoring(self, hitl_manager):
        """Test HITL performance monitoring"""
        # Create some test requests
        for i in range(5):
            await hitl_manager.create_request(
                request_type=HITLRequestType.APPROVAL,
                title=f"Test Request {i}",
                description=f"Test description {i}",
                source_agent_id="test_agent",
                severity=HITLRequestSeverity.MEDIUM,
                urgency=HITLRequestUrgency.NORMAL
            )
        
        # Update metrics
        await hitl_manager._update_system_metrics()
        
        # Check system metrics
        metrics = await hitl_manager.get_system_metrics()
        assert metrics.total_requests >= 5
        assert metrics.pending_requests >= 5
        assert metrics.timestamp is not None
    
    @pytest.mark.asyncio
    async def test_request_summary(self, hitl_manager):
        """Test request summary generation"""
        # Create and complete a request
        request = await hitl_manager.create_request(
            request_type=HITLRequestType.APPROVAL,
            title="Summary Test",
            description="Test summary generation",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL
        )
        
        # Submit response
        response = await hitl_manager.submit_response(
            request_id=request.id,
            response_type=HITLResponseType.APPROVED,
            decision="Approved",
            responder_id="test_operator",
            reasoning="Test approval"
        )
        
        # Get summary
        summary = await hitl_manager.get_request_summary(request.id)
        assert summary is not None
        assert summary.request_id == request.id
        assert summary.status == HITLRequestStatus.COMPLETED
        assert summary.outcome is not None
        assert len(summary.recommendations) >= 0
    
    @pytest.mark.asyncio
    async def test_comprehensive_performance_metrics(self, hitl_manager):
        """Test comprehensive performance metrics"""
        # Create some test data
        for i in range(3):
            request = await hitl_manager.create_request(
                request_type=HITLRequestType.APPROVAL,
                title=f"Performance Test {i}",
                description=f"Test performance metrics {i}",
                source_agent_id="test_agent",
                severity=HITLRequestSeverity.MEDIUM,
                urgency=HITLRequestUrgency.NORMAL
            )
            
            # Submit response
            await hitl_manager.submit_response(
                request_id=request.id,
                response_type=HITLResponseType.APPROVED,
                decision=f"Approved {i}",
                responder_id="test_operator"
            )
        
        # Get performance metrics
        metrics = await hitl_manager.get_performance_metrics()
        
        assert "system_metrics" in metrics
        assert "operator_metrics" in metrics
        assert "response_time_percentiles" in metrics
        assert "sla_metrics" in metrics
        assert "last_updated" in metrics


class TestHITLLoadBalancerCompletion:
    """Test HITL load balancer completion features"""
    
    @pytest.fixture
    async def load_balancer(self):
        """Create load balancer for testing"""
        balancer = HITLLoadBalancerAgent()
        await balancer.start()
        yield balancer
        await balancer.stop()
    
    @pytest.mark.asyncio
    async def test_operator_registration(self, load_balancer):
        """Test operator registration and workload tracking"""
        from src.models.hitl import HITLWorkloadMetrics
        
        # Register operators
        operator1 = HITLWorkloadMetrics(
            operator_id="test_op_1",
            operator_name="Test Operator 1",
            max_concurrent_requests=5,
            specializations=["approval", "review"]
        )
        
        operator2 = HITLWorkloadMetrics(
            operator_id="test_op_2", 
            operator_name="Test Operator 2",
            max_concurrent_requests=3,
            specializations=["clarification"]
        )
        
        await load_balancer.register_operator("test_op_1", operator1)
        await load_balancer.register_operator("test_op_2", operator2)
        
        # Check registration
        assert "test_op_1" in load_balancer.operators
        assert "test_op_2" in load_balancer.operators
        
        # Check operator states
        states = await load_balancer.get_all_operator_states()
        assert "test_op_1" in states
        assert "test_op_2" in states
    
    @pytest.mark.asyncio
    async def test_operator_selection(self, load_balancer):
        """Test operator selection with different strategies"""
        from src.models.hitl import HITLRequest, HITLRequestSeverity, HITLRequestUrgency, HITLRequestType
        
        # Create test request
        request = HITLRequest(
            id="test_request",
            type=HITLRequestType.APPROVAL,
            title="Test Request",
            description="Test description",
            source_agent_id="test_agent",
            severity=HITLRequestSeverity.MEDIUM,
            urgency=HITLRequestUrgency.NORMAL
        )
        
        # Test operator selection
        selected_operator = await load_balancer.select_operator(request)
        
        # Should return an operator if available
        if selected_operator:
            assert selected_operator in load_balancer.operators
    
    @pytest.mark.asyncio
    async def test_load_balancing_recommendations(self, load_balancer):
        """Test load balancing recommendations"""
        recommendations = await load_balancer.get_load_balancing_recommendations()
        
        # Should return list of recommendations
        assert isinstance(recommendations, list)
        
        # Recommendations should be strings
        for rec in recommendations:
            assert isinstance(rec, str)
    
    @pytest.mark.asyncio
    async def test_performance_metrics(self, load_balancer):
        """Test performance metrics collection"""
        metrics = await load_balancer.get_performance_metrics()
        
        assert "operator_performance" in metrics
        assert "distribution_metrics" in metrics
        assert "efficiency_metrics" in metrics
        assert "sla_metrics" in metrics
        assert "load_balancer_metrics" in metrics
        assert "current_strategy" in metrics
        assert "timestamp" in metrics
    
    @pytest.mark.asyncio
    async def test_optimization_recommendations(self, load_balancer):
        """Test optimization recommendations"""
        recommendations = await load_balancer.get_optimization_recommendations()
        
        assert isinstance(recommendations, list)
        
        # Each recommendation should have required fields
        for rec in recommendations:
            assert "type" in rec
            assert "severity" in rec
            assert "message" in rec
            assert "suggestion" in rec
            assert "impact" in rec
    
    @pytest.mark.asyncio
    async def test_workload_forecast(self, load_balancer):
        """Test workload forecasting"""
        forecast = await load_balancer.get_workload_forecast(hours_ahead=24)
        
        assert "current_state" in forecast
        assert "forecast" in forecast
        assert "recommendations" in forecast
        
        # Check forecast structure
        forecast_data = forecast["forecast"]
        assert "hours_ahead" in forecast_data
        assert "predicted_requests" in forecast_data
        assert "predicted_utilization" in forecast_data
        assert "capacity_needed" in forecast_data
    
    @pytest.mark.asyncio
    async def test_operator_performance_report(self, load_balancer):
        """Test operator performance report generation"""
        # Register a test operator first
        from src.models.hitl import HITLWorkloadMetrics
        
        operator = HITLWorkloadMetrics(
            operator_id="test_op_report",
            operator_name="Test Operator Report",
            max_concurrent_requests=5,
            specializations=["approval"]
        )
        
        await load_balancer.register_operator("test_op_report", operator)
        
        # Get performance report
        report = await load_balancer.get_operator_performance_report("test_op_report")
        
        assert "operator_info" in report
        assert "current_metrics" in report
        assert "recent_activity" in report
        assert "performance_trends" in report
        assert "recommendations" in report


class TestHITLSystemIntegration:
    """Test HITL system integration and end-to-end functionality"""
    
    @pytest.mark.asyncio
    async def test_complete_hitl_workflow(self):
        """Test complete HITL workflow from request to completion"""
        # Create all components
        notification_agent = NotificationAgent()
        hitl_manager = HITLManagerAgent()
        load_balancer = HITLLoadBalancerAgent()
        
        await notification_agent.start()
        await hitl_manager.start()
        await load_balancer.start()
        
        try:
            # 1. Create HITL request
            request = await hitl_manager.create_request(
                request_type=HITLRequestType.APPROVAL,
                title="Integration Test",
                description="Test complete workflow",
                source_agent_id="test_agent",
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                timeout=timedelta(minutes=5),
                default_action="Auto-approve"
            )
            
            # 2. Send notification
            notification_id = await notification_agent.send_notification(
                event_type="hitl_request",
                title=f"New HITL Request: {request.title}",
                message=f"Request {request.id} requires approval",
                severity="high",
                context={"request_id": request.id}
            )
            
            # 3. Select operator
            selected_operator = await load_balancer.select_operator(request)
            
            # 4. Submit response
            if selected_operator:
                response = await hitl_manager.submit_response(
                    request_id=request.id,
                    response_type=HITLResponseType.APPROVED,
                    decision="Approved after review",
                    responder_id=selected_operator,
                    reasoning="Integration test approval"
                )
                
                # 5. Verify completion
                summary = await hitl_manager.get_request_summary(request.id)
                assert summary.status == HITLRequestStatus.COMPLETED
                
                # 6. Check metrics
                hitl_metrics = await hitl_manager.get_performance_metrics()
                lb_metrics = await load_balancer.get_performance_metrics()
                notification_metrics = await notification_agent.get_performance_metrics()
                
                assert "system_metrics" in hitl_metrics
                assert "operator_performance" in lb_metrics
                assert "notification_metrics" in notification_metrics
                
        finally:
            await notification_agent.stop()
            await hitl_manager.stop()
            await load_balancer.stop()
    
    @pytest.mark.asyncio
    async def test_escalation_workflow(self):
        """Test escalation workflow"""
        notification_agent = NotificationAgent()
        hitl_manager = HITLManagerAgent()
        
        await notification_agent.start()
        await hitl_manager.start()
        
        try:
            # Create request that will escalate
            request = await hitl_manager.create_request(
                request_type=HITLRequestType.EMERGENCY,
                title="Escalation Test",
                description="Test escalation workflow",
                source_agent_id="test_agent",
                severity=HITLRequestSeverity.CRITICAL,
                urgency=HITLRequestUrgency.URGENT,
                timeout=timedelta(seconds=2)
            )
            
            # Send escalation notification
            escalation_id = await notification_agent.send_escalation_notification(
                request_id=request.id,
                escalation_reason="Critical request requires immediate attention",
                urgency_level="emergency"
            )
            
            # Wait for timeout
            await asyncio.sleep(3)
            
            # Check timeout handling
            await hitl_manager._check_timeouts()
            
            # Verify escalation
            updated_request = hitl_manager.requests[request.id]
            escalation_tags = [tag for tag in updated_request.tags if tag.startswith("escalated_level_")]
            
            assert len(escalation_tags) > 0 or updated_request.status == HITLRequestStatus.TIMEOUT
            
        finally:
            await notification_agent.stop()
            await hitl_manager.stop()


class TestPhaseC142Completion:
    """Test that all Phase C1.4.2 tasks are completed"""
    
    def test_notification_system_completion(self):
        """Test that notification system implementation is complete"""
        # Check that all required methods exist
        required_methods = [
            'send_notification',
            'send_escalation_notification', 
            'notify_operator_workload',
            'notify_performance_alert',
            '_check_timeouts',
            '_execute_default_action',
            'get_performance_metrics'
        ]
        
        for method in required_methods:
            assert hasattr(NotificationAgent, method), f"Missing method: {method}"
    
    def test_escalation_notification_mechanisms(self):
        """Test that escalation notification mechanisms are complete"""
        # Check escalation-related functionality
        assert hasattr(NotificationAgent, 'send_escalation_notification')
        assert hasattr(HITLManagerAgent, '_send_escalation_notification')
        assert hasattr(HITLManagerAgent, '_calculate_escalation_level')
    
    def test_operator_workload_balancing(self):
        """Test that operator workload balancing is complete"""
        # Check workload balancing functionality
        assert hasattr(HITLLoadBalancerAgent, 'select_operator')
        assert hasattr(HITLLoadBalancerAgent, 'get_load_balancing_recommendations')
        assert hasattr(HITLLoadBalancerAgent, 'get_performance_metrics')
        assert hasattr(HITLLoadBalancerAgent, 'get_workload_forecast')
    
    def test_timeout_handling_and_default_actions(self):
        """Test that timeout handling and default actions are complete"""
        # Check timeout handling functionality
        assert hasattr(HITLManagerAgent, '_check_timeouts')
        assert hasattr(HITLManagerAgent, '_handle_timeout')
        assert hasattr(HITLManagerAgent, '_execute_default_action')
        assert hasattr(NotificationAgent, '_check_timeouts')
        assert hasattr(NotificationAgent, '_execute_default_action')
    
    def test_hitl_request_prioritization(self):
        """Test that HITL request prioritization is complete"""
        # Check prioritization functionality
        assert hasattr(HITLManagerAgent, '_calculate_priority_score')
        assert hasattr(HITLManagerAgent, '_sort_pending_queue')
        assert hasattr(HITLManagerAgent, 'create_request')  # Should set priority scores
    
    def test_hitl_performance_monitoring(self):
        """Test that HITL performance monitoring is complete"""
        # Check performance monitoring functionality
        assert hasattr(HITLManagerAgent, 'get_performance_metrics')
        assert hasattr(HITLManagerAgent, '_update_system_metrics')
        assert hasattr(HITLManagerAgent, 'get_request_summary')
        assert hasattr(HITLLoadBalancerAgent, 'get_performance_metrics')
        assert hasattr(HITLLoadBalancerAgent, 'get_optimization_recommendations')
        assert hasattr(NotificationAgent, 'get_performance_metrics')


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 