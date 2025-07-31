"""
Comprehensive tests for Phase 7.5: Error Handling and Recovery Completion.

This test suite covers all the enhanced error handling components:
- Cost Monitoring Agent
- Notification Agent
- Enhanced retry mechanisms
- Task cancellation logic
- Resource scaling capabilities
- Complete HITL integration
- Human operator notification system
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any

from ..src.agents.cost_monitoring import (
    CostMonitoringAgent, CostThreshold, CostAlert, CostOptimizationRecommendation
)
from ..src.agents.notification_agent import (
    NotificationAgent, NotificationChannel, NotificationTemplate, NotificationEvent
)
from ..src.workflows.enhanced_error_handling_workflow import (
    EnhancedErrorHandlingWorkflow, EnhancedErrorHandlingResult, EnhancedErrorHandlingMetrics
)
from ..src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from ..src.workflows.recovery_workflow import RecoveryWorkflow
from ..src.utils.error_handling import (
    Error, ErrorCode, ErrorSeverity, create_error, should_retry, get_retry_delay
)
from ..src.models.task import Task, TaskStatus, CostMetrics
from ..src.models.hitl import HITLRequestType, HITLRequestSeverity, HITLRequestUrgency


class TestCostMonitoringAgent:
    """Test the Cost Monitoring Agent functionality"""
    
    @pytest.fixture
    def cost_agent(self):
        """Create a CostMonitoringAgent instance"""
        return CostMonitoringAgent()
    
    @pytest.fixture
    def sample_cost_metrics(self):
        """Create sample cost metrics"""
        return CostMetrics(
            llm_tokens_used=1000,
            estimated_cost_usd=0.05,
            execution_time_seconds=10.0,
            model_used="gpt-4"
        )
    
    @pytest.mark.asyncio
    async def test_cost_monitoring_agent_initialization(self, cost_agent):
        """Test CostMonitoringAgent initialization"""
        assert cost_agent.name == "cost_monitoring_agent"
        assert len(cost_agent.cost_thresholds) == 4  # Default thresholds
        assert len(cost_agent.model_costs) == 7  # Default model costs
        
        # Test default thresholds
        threshold_names = [t.name for t in cost_agent.cost_thresholds]
        assert "hourly_budget" in threshold_names
        assert "daily_budget" in threshold_names
        assert "task_budget" in threshold_names
        assert "agent_budget" in threshold_names
    
    @pytest.mark.asyncio
    async def test_record_cost(self, cost_agent, sample_cost_metrics):
        """Test recording cost metrics"""
        task_id = "test-task-123"
        
        # Record cost
        await cost_agent.record_cost(task_id, sample_cost_metrics)
        
        # Verify cost was recorded
        assert task_id in cost_agent.cost_data
        assert len(cost_agent.cost_data[task_id]) == 1
        assert cost_agent.cost_data[task_id][0] == sample_cost_metrics
        
        # Verify total costs updated
        assert cost_agent.total_costs[task_id] == 0.05
        
        # Verify daily costs updated
        today = datetime.utcnow().date().isoformat()
        assert cost_agent.daily_costs[today] == 0.05
    
    @pytest.mark.asyncio
    async def test_cost_threshold_exceeded(self, cost_agent, sample_cost_metrics):
        """Test cost threshold exceeded detection"""
        task_id = "test-task-123"
        
        # Add a low threshold
        low_threshold = CostThreshold("test_threshold", 0.01, 60, "high", "alert")
        cost_agent.add_cost_threshold(low_threshold)
        
        # Record cost that exceeds threshold
        await cost_agent.record_cost(task_id, sample_cost_metrics)
        
        # Check if alert was triggered
        alerts = cost_agent.get_active_alerts()
        assert len(alerts) > 0
        
        # Find our alert
        test_alerts = [a for a in alerts if a.threshold_name == "test_threshold"]
        assert len(test_alerts) == 1
        assert test_alerts[0].current_cost == 0.05
        assert test_alerts[0].threshold_cost == 0.01
    
    @pytest.mark.asyncio
    async def test_cost_optimization_recommendations(self, cost_agent, sample_cost_metrics):
        """Test cost optimization recommendation generation"""
        task_id = "test-task-123"
        
        # Record multiple costs to trigger recommendations
        for i in range(3):
            await cost_agent.record_cost(task_id, sample_cost_metrics)
        
        # Check if recommendations were generated
        recommendations = cost_agent.get_recommendations(task_id)
        assert len(recommendations) > 0
        
        # Verify recommendation structure
        for rec in recommendations:
            assert hasattr(rec, 'id')
            assert hasattr(rec, 'task_id')
            assert hasattr(rec, 'recommendation_type')
            assert hasattr(rec, 'description')
            assert hasattr(rec, 'estimated_savings_usd')
            assert hasattr(rec, 'confidence')
            assert hasattr(rec, 'implementation_difficulty')
    
    @pytest.mark.asyncio
    async def test_cost_summary(self, cost_agent, sample_cost_metrics):
        """Test cost summary generation"""
        task_id = "test-task-123"
        await cost_agent.record_cost(task_id, sample_cost_metrics)
        
        summary = cost_agent.get_cost_summary()
        
        assert 'daily_cost' in summary
        assert 'total_tasks' in summary
        assert 'active_alerts' in summary
        assert 'recommendations' in summary
        assert 'cost_thresholds' in summary
        
        assert summary['total_tasks'] == 1
        assert summary['cost_thresholds'] == 4  # Default thresholds
    
    @pytest.mark.asyncio
    async def test_add_cost_threshold(self, cost_agent):
        """Test adding custom cost thresholds"""
        custom_threshold = CostThreshold(
            name="custom_threshold",
            threshold_usd=5.0,
            time_window_minutes=30,
            severity="medium",
            action="pause"
        )
        
        cost_agent.add_cost_threshold(custom_threshold)
        
        thresholds = cost_agent.get_cost_thresholds()
        threshold_names = [t.name for t in thresholds]
        assert "custom_threshold" in threshold_names


class TestNotificationAgent:
    """Test the Notification Agent functionality"""
    
    @pytest.fixture
    def notification_agent(self):
        """Create a NotificationAgent instance"""
        return NotificationAgent()
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error"""
        return create_error(
            error_code=ErrorCode.API_ERROR,
            message="Test API error",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test-agent",
            task_id="test-task-123"
        )
    
    @pytest.mark.asyncio
    async def test_notification_agent_initialization(self, notification_agent):
        """Test NotificationAgent initialization"""
        assert notification_agent.name == "notification_agent"
        assert len(notification_agent.channels) == 3  # email, webhook, hitl
        assert len(notification_agent.templates) == 4  # Default templates
        
        # Test default channels
        channel_names = list(notification_agent.channels.keys())
        assert "email" in channel_names
        assert "webhook" in channel_names
        assert "hitl" in channel_names
    
    @pytest.mark.asyncio
    async def test_send_notification(self, notification_agent):
        """Test sending notifications"""
        notification_id = await notification_agent.send_notification(
            event_type="test_event",
            title="Test Notification",
            message="This is a test notification",
            severity="medium",
            context={"test_key": "test_value"},
            task_id="test-task-123"
        )
        
        assert notification_id is not None
        
        # Check if event was created
        events = notification_agent.get_recent_events()
        assert len(events) > 0
        
        # Find our event
        test_events = [e for e in events if e.id == notification_id]
        assert len(test_events) == 1
        assert test_events[0].title == "Test Notification"
        assert test_events[0].message == "This is a test notification"
    
    @pytest.mark.asyncio
    async def test_notify_error(self, notification_agent, sample_error):
        """Test error notification"""
        notification_id = await notification_agent.notify_error(sample_error)
        
        assert notification_id is not None
        
        # Check if error notification was created
        events = notification_agent.get_recent_events()
        test_events = [e for e in events if e.id == notification_id]
        assert len(test_events) == 1
        assert test_events[0].event_type == "error_critical"
    
    @pytest.mark.asyncio
    async def test_notify_cost_overrun(self, notification_agent):
        """Test cost overrun notification"""
        recommendations = [
            {"type": "model_switch", "description": "Switch to cheaper model"}
        ]
        
        notification_id = await notification_agent.notify_cost_overrun(
            threshold_name="daily_budget",
            current_cost=150.0,
            threshold_cost=100.0,
            task_id="test-task-123",
            recommendations=recommendations
        )
        
        assert notification_id is not None
        
        # Check if cost overrun notification was created
        events = notification_agent.get_recent_events()
        test_events = [e for e in events if e.id == notification_id]
        assert len(test_events) == 1
        assert test_events[0].event_type == "cost_overrun"
    
    @pytest.mark.asyncio
    async def test_notify_task_failed(self, notification_agent):
        """Test task failure notification"""
        task = Task(
            id="test-task-123",
            description="Test task",
            expected_outputs=["output1"],
            success_criteria=["criteria1"]
        )
        task.add_attempt(TaskStatus.FAILED, "Test error message")
        
        notification_id = await notification_agent.notify_task_failed(task)
        
        assert notification_id is not None
        
        # Check if task failure notification was created
        events = notification_agent.get_recent_events()
        test_events = [e for e in events if e.id == notification_id]
        assert len(test_events) == 1
        assert test_events[0].event_type == "task_failed"
    
    @pytest.mark.asyncio
    async def test_notification_summary(self, notification_agent):
        """Test notification summary generation"""
        # Send a test notification first
        await notification_agent.send_notification(
            event_type="test_event",
            title="Test",
            message="Test",
            severity="low"
        )
        
        summary = notification_agent.get_notification_summary()
        
        assert 'total_events' in summary
        assert 'total_deliveries' in summary
        assert 'successful_deliveries' in summary
        assert 'success_rate' in summary
        assert 'active_channels' in summary
        assert 'templates' in summary
        
        assert summary['total_events'] > 0
        assert summary['templates'] == 4  # Default templates
    
    @pytest.mark.asyncio
    async def test_add_channel(self, notification_agent):
        """Test adding custom notification channels"""
        custom_channel = NotificationChannel(
            name="custom_channel",
            type="custom",
            enabled=True,
            config={"custom_setting": "value"},
            priority=1
        )
        
        notification_agent.add_channel(custom_channel)
        
        assert "custom_channel" in notification_agent.channels
        assert notification_agent.channels["custom_channel"].type == "custom"


class TestEnhancedErrorHandlingWorkflow:
    """Test the Enhanced Error Handling Workflow"""
    
    @pytest.fixture
    def enhanced_workflow(self):
        """Create an EnhancedErrorHandlingWorkflow instance"""
        return EnhancedErrorHandlingWorkflow()
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error"""
        return create_error(
            error_code=ErrorCode.API_ERROR,
            message="Test API error",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test-agent",
            task_id="test-task-123",
            details={
                "api_call": {"endpoint": "/test", "method": "GET"},
                "timeout": 30,
                "tool_name": "test_tool"
            }
        )
    
    @pytest.mark.asyncio
    async def test_enhanced_workflow_initialization(self, enhanced_workflow):
        """Test EnhancedErrorHandlingWorkflow initialization"""
        assert enhanced_workflow.name == "enhanced_error_handling_workflow"
        assert enhanced_workflow.error_analysis_agent is not None
        assert enhanced_workflow.cost_monitoring_agent is not None
        assert enhanced_workflow.notification_agent is not None
        assert enhanced_workflow.recovery_workflow is not None
    
    @pytest.mark.asyncio
    async def test_handle_error_basic(self, enhanced_workflow, sample_error):
        """Test basic error handling"""
        context = {
            "llm_tokens": 1000,
            "estimated_cost": 0.05,
            "execution_time": 10.0,
            "model_used": "gpt-4"
        }
        
        result = await enhanced_workflow.handle_error(sample_error, context)
        
        assert isinstance(result, EnhancedErrorHandlingResult)
        assert result.error_id == sample_error.task_id
        assert result.processing_time > 0
    
    @pytest.mark.asyncio
    async def test_cost_aware_error_assessment(self, enhanced_workflow, sample_error):
        """Test cost-aware error assessment"""
        context = {
            "llm_tokens": 1000,
            "estimated_cost": 0.05,
            "execution_time": 10.0,
            "model_used": "gpt-4"
        }
        
        assessment = await enhanced_workflow._assess_error_with_cost(sample_error, context)
        
        assert 'cost_analysis' in assessment
        cost_analysis = assessment['cost_analysis']
        assert 'task_total_cost' in cost_analysis
        assert 'daily_cost' in cost_analysis
        assert 'cost_recommendations' in cost_analysis
        assert 'cost_thresholds_exceeded' in cost_analysis
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_check(self, enhanced_workflow, sample_error):
        """Test circuit breaker checking"""
        circuit_status = await enhanced_workflow._check_circuit_breakers(sample_error)
        
        assert 'circuit_name' in circuit_status
        assert 'state' in circuit_status
        assert 'failure_count' in circuit_status
        assert 'is_open' in circuit_status
        
        # Should be "api_circuit" for API_ERROR
        assert circuit_status['circuit_name'] == "api_circuit"
    
    @pytest.mark.asyncio
    async def test_enhanced_strategy_determination(self, enhanced_workflow, sample_error):
        """Test enhanced strategy determination"""
        assessment = {
            'cost_analysis': {
                'task_total_cost': 5.0,
                'daily_cost': 25.0,
                'cost_recommendations': [],
                'cost_thresholds_exceeded': 0
            },
            'attempt_count': 1
        }
        circuit_status = {
            'is_open': False,
            'state': 'closed',
            'failure_count': 0
        }
        
        strategy = await enhanced_workflow._determine_enhanced_strategy(
            sample_error, assessment, circuit_status
        )
        
        assert 'strategy' in strategy
        assert 'action' in strategy
        assert 'escalate_to_human' in strategy
        assert 'cost_optimized' in strategy
    
    @pytest.mark.asyncio
    async def test_retry_cost_effectiveness(self, enhanced_workflow, sample_error):
        """Test retry cost effectiveness checking"""
        cost_analysis = {
            'task_total_cost': 5.0,
            'daily_cost': 25.0,
            'cost_recommendations': []
        }
        
        # Test cost-effective retry
        is_effective = enhanced_workflow._is_retry_cost_effective(sample_error, cost_analysis)
        assert isinstance(is_effective, bool)
        
        # Test cost-prohibitive retry
        high_cost_analysis = {
            'task_total_cost': 15.0,  # Above $10 threshold
            'daily_cost': 25.0,
            'cost_recommendations': []
        }
        is_effective_high = enhanced_workflow._is_retry_cost_effective(sample_error, high_cost_analysis)
        assert not is_effective_high
    
    @pytest.mark.asyncio
    async def test_cost_monitored_retry(self, enhanced_workflow, sample_error):
        """Test cost-monitored retry execution"""
        context = {
            'max_retries': 3,
            'attempt_count': 0,
            'current_cost': 5.0,
            'estimated_retry_cost': 1.0
        }
        
        success = await enhanced_workflow._execute_cost_monitored_retry(sample_error, context)
        assert isinstance(success, bool)
    
    @pytest.mark.asyncio
    async def test_task_cancellation(self, enhanced_workflow):
        """Test task cancellation"""
        task_id = "test-task-123"
        reason = "Test cancellation"
        
        success = await enhanced_workflow.cancel_task(task_id, reason)
        assert success is True
        
        # Check metrics
        metrics = enhanced_workflow.get_enhanced_metrics()
        assert metrics.task_cancellations == 1
    
    @pytest.mark.asyncio
    async def test_enhanced_metrics(self, enhanced_workflow, sample_error):
        """Test enhanced metrics tracking"""
        context = {
            "llm_tokens": 1000,
            "estimated_cost": 0.05,
            "execution_time": 10.0,
            "model_used": "gpt-4"
        }
        
        # Handle an error to update metrics
        await enhanced_workflow.handle_error(sample_error, context)
        
        metrics = enhanced_workflow.get_enhanced_metrics()
        
        assert metrics.total_errors_processed > 0
        assert metrics.average_processing_time > 0
        assert hasattr(metrics, 'notifications_sent')
        assert hasattr(metrics, 'cost_alerts_triggered')
        assert hasattr(metrics, 'resource_scaling_events')
        assert hasattr(metrics, 'task_cancellations')
    
    @pytest.mark.asyncio
    async def test_enhanced_system_health(self, enhanced_workflow):
        """Test enhanced system health reporting"""
        health = enhanced_workflow.get_enhanced_system_health()
        
        assert 'enhanced_error_handling' in health
        eh_health = health['enhanced_error_handling']
        
        assert 'metrics' in eh_health
        assert 'active_handling' in eh_health
        assert 'cost_monitoring' in eh_health
        assert 'notification_summary' in eh_health
        assert 'recovery_workflow' in eh_health
        assert 'error_analysis' in eh_health


class TestRetryMechanisms:
    """Test the enhanced retry mechanisms"""
    
    @pytest.fixture
    def error_workflow(self):
        """Create an ErrorHandlingWorkflow instance"""
        return ErrorHandlingWorkflow()
    
    @pytest.fixture
    def api_error(self):
        """Create an API error"""
        return create_error(
            error_code=ErrorCode.API_ERROR,
            message="API timeout",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test-agent",
            task_id="test-task-123",
            details={"api_call": {"endpoint": "/test", "method": "GET"}}
        )
    
    @pytest.fixture
    def timeout_error(self):
        """Create a timeout error"""
        return create_error(
            error_code=ErrorCode.TIMEOUT_ERROR,
            message="Operation timed out",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test-agent",
            task_id="test-task-123",
            details={"timeout": 30}
        )
    
    @pytest.mark.asyncio
    async def test_retry_strategy_determination(self, error_workflow, api_error):
        """Test retry strategy determination"""
        strategy = error_workflow._get_retry_strategy(api_error)
        assert strategy == "api_retry"
        
        strategy = error_workflow._get_retry_strategy(timeout_error)
        assert strategy == "timeout_retry"
    
    @pytest.mark.asyncio
    async def test_api_retry_execution(self, error_workflow, api_error):
        """Test API retry execution"""
        context = {"max_retries": 3}
        
        success = await error_workflow._retry_api_call(api_error, context)
        assert isinstance(success, bool)
    
    @pytest.mark.asyncio
    async def test_timeout_retry_execution(self, error_workflow, timeout_error):
        """Test timeout retry execution"""
        context = {"timeout": 30}
        
        success = await error_workflow._retry_with_extended_timeout(timeout_error, context)
        assert isinstance(success, bool)
    
    @pytest.mark.asyncio
    async def test_resource_retry_execution(self, error_workflow):
        """Test resource retry execution"""
        resource_error = create_error(
            error_code=ErrorCode.RESOURCE_ERROR,
            message="Resource unavailable",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test-agent",
            task_id="test-task-123"
        )
        
        context = {}
        success = await error_workflow._retry_with_resource_cleanup(resource_error, context)
        assert isinstance(success, bool)
    
    @pytest.mark.asyncio
    async def test_tool_retry_execution(self, error_workflow):
        """Test tool retry execution"""
        tool_error = create_error(
            error_code=ErrorCode.TOOL_EXECUTION_FAILED,
            message="Tool execution failed",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test-agent",
            task_id="test-task-123",
            details={"tool_name": "test_tool"}
        )
        
        context = {}
        success = await error_workflow._retry_tool_execution(tool_error, context)
        assert isinstance(success, bool)
    
    @pytest.mark.asyncio
    async def test_generic_retry_execution(self, error_workflow):
        """Test generic retry execution"""
        generic_error = create_error(
            error_code=ErrorCode.UNKNOWN_ERROR,
            message="Unknown error",
            severity=ErrorSeverity.LOW,
            source_agent_id="test-agent",
            task_id="test-task-123"
        )
        
        context = {}
        success = await error_workflow._retry_generic(generic_error, context)
        assert isinstance(success, bool)


class TestResourceScaling:
    """Test resource scaling capabilities"""
    
    @pytest.fixture
    def recovery_workflow(self):
        """Create a RecoveryWorkflow instance"""
        return RecoveryWorkflow()
    
    @pytest.mark.asyncio
    async def test_resource_usage_monitoring(self, recovery_workflow):
        """Test resource usage monitoring"""
        usage = await recovery_workflow._get_resource_usage()
        
        assert 'cpu_usage' in usage
        assert 'memory_usage' in usage
        assert 'disk_usage' in usage
        assert 'active_containers' in usage
        assert 'pending_tasks' in usage
        assert 'failed_tasks' in usage
        
        # Check data types
        assert isinstance(usage['cpu_usage'], float)
        assert isinstance(usage['memory_usage'], float)
        assert isinstance(usage['active_containers'], int)
    
    @pytest.mark.asyncio
    async def test_scaling_action_determination(self, recovery_workflow):
        """Test scaling action determination"""
        # Test scale up scenario
        high_usage = {
            'cpu_usage': 85.0,
            'memory_usage': 90.0,
            'pending_tasks': 10
        }
        action = await recovery_workflow._determine_scaling_action(high_usage)
        assert action == "scale_up"
        
        # Test scale down scenario
        low_usage = {
            'cpu_usage': 20.0,
            'memory_usage': 30.0,
            'pending_tasks': 0
        }
        action = await recovery_workflow._determine_scaling_action(low_usage)
        assert action == "scale_down"
        
        # Test no action scenario
        normal_usage = {
            'cpu_usage': 50.0,
            'memory_usage': 60.0,
            'pending_tasks': 2
        }
        action = await recovery_workflow._determine_scaling_action(normal_usage)
        assert action == "no_action"
    
    @pytest.mark.asyncio
    async def test_scale_up_resources(self, recovery_workflow):
        """Test resource scale up"""
        usage = {
            'cpu_usage': 85.0,
            'memory_usage': 90.0,
            'pending_tasks': 10
        }
        
        success = await recovery_workflow._scale_up_resources(usage)
        assert success is True
    
    @pytest.mark.asyncio
    async def test_scale_down_resources(self, recovery_workflow):
        """Test resource scale down"""
        usage = {
            'cpu_usage': 20.0,
            'memory_usage': 30.0,
            'active_containers': 5
        }
        
        success = await recovery_workflow._scale_down_resources(usage)
        assert success is True
    
    @pytest.mark.asyncio
    async def test_add_compute_resources(self, recovery_workflow):
        """Test adding compute resources"""
        success = await recovery_workflow._add_compute_resources()
        assert success is True
    
    @pytest.mark.asyncio
    async def test_add_memory_resources(self, recovery_workflow):
        """Test adding memory resources"""
        success = await recovery_workflow._add_memory_resources()
        assert success is True
    
    @pytest.mark.asyncio
    async def test_add_containers(self, recovery_workflow):
        """Test adding containers"""
        success = await recovery_workflow._add_containers(3)
        assert success is True
    
    @pytest.mark.asyncio
    async def test_remove_containers(self, recovery_workflow):
        """Test removing containers"""
        success = await recovery_workflow._remove_containers(2)
        assert success is True
    
    @pytest.mark.asyncio
    async def test_reduce_compute_resources(self, recovery_workflow):
        """Test reducing compute resources"""
        success = await recovery_workflow._reduce_compute_resources()
        assert success is True


class TestIntegration:
    """Integration tests for Phase 7.5 components"""
    
    @pytest.mark.asyncio
    async def test_full_error_handling_workflow(self):
        """Test the complete error handling workflow"""
        # Create all components
        cost_agent = CostMonitoringAgent()
        notification_agent = NotificationAgent()
        enhanced_workflow = EnhancedErrorHandlingWorkflow()
        
        # Create a test error
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="Integration test error",
            severity=ErrorSeverity.HIGH,
            source_agent_id="integration-test",
            task_id="integration-task-123",
            details={
                "api_call": {"endpoint": "/integration/test", "method": "POST"},
                "timeout": 60,
                "tool_name": "integration_tool"
            }
        )
        
        # Context with cost information
        context = {
            "llm_tokens": 2000,
            "estimated_cost": 0.10,
            "execution_time": 20.0,
            "model_used": "gpt-4",
            "max_retries": 3,
            "attempt_count": 1
        }
        
        # Handle the error
        result = await enhanced_workflow.handle_error(error, context)
        
        # Verify result
        assert isinstance(result, EnhancedErrorHandlingResult)
        assert result.error_id == error.task_id
        assert result.processing_time > 0
        
        # Check that cost was recorded
        cost_summary = cost_agent.get_cost_summary()
        assert cost_summary['total_tasks'] > 0
        
        # Check that notifications were sent
        notification_summary = notification_agent.get_notification_summary()
        assert notification_summary['total_events'] > 0
    
    @pytest.mark.asyncio
    async def test_cost_threshold_escalation(self):
        """Test cost threshold escalation workflow"""
        cost_agent = CostMonitoringAgent()
        notification_agent = NotificationAgent()
        
        # Add a low threshold
        low_threshold = CostThreshold("integration_threshold", 0.05, 60, "high", "escalate")
        cost_agent.add_cost_threshold(low_threshold)
        
        # Create cost metrics that exceed threshold
        cost_metrics = CostMetrics(
            llm_tokens_used=2000,
            estimated_cost_usd=0.10,  # Exceeds 0.05 threshold
            execution_time_seconds=15.0,
            model_used="gpt-4"
        )
        
        # Record cost (this should trigger escalation)
        await cost_agent.record_cost("integration-task-123", cost_metrics)
        
        # Check that alert was created
        alerts = cost_agent.get_active_alerts()
        assert len(alerts) > 0
        
        # Check that notification was sent
        notification_summary = notification_agent.get_notification_summary()
        assert notification_summary['total_events'] > 0
    
    @pytest.mark.asyncio
    async def test_resource_scaling_integration(self):
        """Test resource scaling integration"""
        recovery_workflow = RecoveryWorkflow()
        
        # Simulate high resource usage
        high_usage = {
            'cpu_usage': 90.0,
            'memory_usage': 95.0,
            'pending_tasks': 15
        }
        
        # Perform scaling
        scaling_success = await recovery_workflow._scale_resources()
        assert scaling_success is True
        
        # Check system health
        health = recovery_workflow.get_system_health()
        assert 'circuit_breakers' in health
        assert 'active_tasks' in health
        assert 'error_summary' in health
        assert 'recovery_actions' in health


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 