"""
Test suite for Phase 9.5: Error Handling and Recovery Completion

This test suite verifies the implementation of:
1. Actual retry logic with exponential backoff
2. Task cancellation functionality
3. Cost optimization logic
4. HITL system integration
5. Human operator notifications
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
from typing import Dict, Any

from src.workflows.error_handling_workflow import ErrorHandlingWorkflow, ErrorHandlingResult
from src.workflows.recovery_workflow import RecoveryWorkflow, CircuitBreaker, CircuitBreakerConfig
from src.workflows.enhanced_error_handling_workflow import EnhancedErrorHandlingWorkflow
from src.agents.cost_monitoring import CostMonitoringAgent
from src.agents.notification_agent import NotificationAgent
from src.utils.error_handling import Error, ErrorCode, ErrorSeverity, create_error
from src.models.task import Task, TaskStatus, CostMetrics


class TestErrorHandlingWorkflow:
    """Test the enhanced error handling workflow with actual retry logic"""
    
    @pytest.fixture
    async def error_workflow(self):
        """Create an error handling workflow for testing"""
        workflow = ErrorHandlingWorkflow()
        await workflow.start()
        yield workflow
        await workflow.shutdown()
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error for testing"""
        return create_error(
            error_code=ErrorCode.API_ERROR,
            message="Test API error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task_123"
        )
    
    @pytest.mark.asyncio
    async def test_delayed_retry_with_actual_logic(self, error_workflow, sample_error):
        """Test that delayed retry actually executes retry logic"""
        context = {"attempt_count": 1}
        
        # Mock the retry strategy execution
        with patch.object(error_workflow, '_execute_retry_strategy', return_value=True):
            result = await error_workflow._execute_delayed_retry(sample_error, context)
        
        assert result.success is True
        assert result.action_taken == "delayed_retry"
        assert result.recovery_attempted is True
        assert result.recovery_successful is True
        assert result.escalated_to_human is False
    
    @pytest.mark.asyncio
    async def test_delayed_retry_failure_escalation(self, error_workflow, sample_error):
        """Test that failed retries escalate to human when appropriate"""
        context = {"attempt_count": 5}  # High attempt count
        
        # Mock the retry strategy execution to fail
        with patch.object(error_workflow, '_execute_retry_strategy', return_value=False):
            with patch.object(error_workflow, '_execute_human_escalation') as mock_escalation:
                mock_escalation.return_value = ErrorHandlingResult(
                    success=True,
                    error_id=sample_error.task_id,
                    action_taken="human_escalation",
                    recovery_attempted=False,
                    recovery_successful=False,
                    escalated_to_human=True,
                    final_status="escalated",
                    processing_time=0.1
                )
                
                result = await error_workflow._execute_delayed_retry(sample_error, context)
        
        assert result.escalated_to_human is True
        assert result.final_status == "escalated"
        mock_escalation.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_human_escalation_with_hitl_integration(self, error_workflow, sample_error):
        """Test that human escalation integrates with HITL system"""
        context = {"attempt_count": 3}
        
        # Mock the HITL manager and notification agent
        with patch('src.workflows.error_handling_workflow.HITLWorkflowManager') as mock_hitl_class:
            with patch('src.workflows.error_handling_workflow.NotificationAgent') as mock_notif_class:
                mock_hitl_manager = AsyncMock()
                mock_hitl_class.return_value = mock_hitl_manager
                mock_hitl_manager.create_hitl_request.return_value = "hitl_request_123"
                
                mock_notif_agent = AsyncMock()
                mock_notif_class.return_value = mock_notif_agent
                mock_notif_agent.notify_error.return_value = "notification_456"
                
                result = await error_workflow._execute_human_escalation(sample_error, context)
        
        assert result.success is True
        assert result.escalated_to_human is True
        assert result.final_status == "escalated"
        
        # Verify HITL request was created
        mock_hitl_manager.create_hitl_request.assert_called_once()
        
        # Verify notification was sent
        mock_notif_agent.notify_error.assert_called_once_with(sample_error)


class TestRecoveryWorkflow:
    """Test the recovery workflow with task cancellation and cost optimization"""
    
    @pytest.fixture
    async def recovery_workflow(self):
        """Create a recovery workflow for testing"""
        workflow = RecoveryWorkflow()
        await workflow.start_monitoring()
        yield workflow
        await workflow.stop_monitoring()
    
    @pytest.fixture
    def sample_task_metrics(self):
        """Create sample task metrics for testing"""
        return {
            "start_time": datetime.utcnow(),
            "retry_count": 2,
            "total_cost": 15.50,
            "status": "in_progress"
        }
    
    @pytest.mark.asyncio
    async def test_task_cancellation_with_cleanup(self, recovery_workflow):
        """Test that task cancellation performs proper cleanup"""
        task_id = "test_task_456"
        
        # Add task metrics
        recovery_workflow.task_metrics[task_id] = {
            "start_time": datetime.utcnow(),
            "retry_count": 3,
            "total_cost": 25.0,
            "status": "in_progress"
        }
        
        # Mock notification agent
        with patch('src.workflows.recovery_workflow.NotificationAgent') as mock_notif_class:
            mock_notif_agent = AsyncMock()
            mock_notif_class.return_value = mock_notif_agent
            mock_notif_agent.send_notification.return_value = "notification_789"
            
            result = await recovery_workflow._cancel_task(task_id)
        
        assert result is True
        
        # Verify task was marked as cancelled
        assert recovery_workflow.task_metrics[task_id]["status"] == "cancelled"
        assert "cancelled_at" in recovery_workflow.task_metrics[task_id]
        
        # Verify notification was sent
        mock_notif_agent.send_notification.assert_called_once()
        call_args = mock_notif_agent.send_notification.call_args
        assert call_args[1]["event_type"] == "task_cancelled"
        assert call_args[1]["task_id"] == task_id
    
    @pytest.mark.asyncio
    async def test_cost_optimization_with_recommendations(self, recovery_workflow):
        """Test that cost optimization applies recommendations"""
        task_id = "test_task_789"
        
        # Add task metrics with high cost
        recovery_workflow.task_metrics[task_id] = {
            "start_time": datetime.utcnow(),
            "retry_count": 1,
            "total_cost": 50.0,
            "status": "in_progress"
        }
        
        # Mock cost monitoring agent with recommendations
        with patch('src.workflows.recovery_workflow.CostMonitoringAgent') as mock_cost_class:
            mock_cost_agent = AsyncMock()
            mock_cost_class.return_value = mock_cost_agent
            mock_cost_agent._get_cost_recommendations.return_value = [
                {
                    "type": "model_switch",
                    "new_model": "gpt-3.5-turbo",
                    "estimated_savings": 0.025,
                    "description": "Switch to cheaper model"
                }
            ]
            
            # Mock notification agent
            with patch('src.workflows.recovery_workflow.NotificationAgent') as mock_notif_class:
                mock_notif_agent = AsyncMock()
                mock_notif_class.return_value = mock_notif_agent
                
                result = await recovery_workflow._switch_to_cheaper_approach(task_id)
        
        assert result is True
        
        # Verify cost optimization was applied
        task_metrics = recovery_workflow.task_metrics[task_id]
        assert task_metrics["model_used"] == "gpt-3.5-turbo"
        
        # Verify notification was sent
        mock_notif_agent.send_notification.assert_called_once()
        call_args = mock_notif_agent.send_notification.call_args
        assert call_args[1]["event_type"] == "cost_optimization"
        assert call_args[1]["task_id"] == task_id
    
    @pytest.mark.asyncio
    async def test_stalemate_escalation_with_hitl(self, recovery_workflow):
        """Test that stalemate escalation integrates with HITL"""
        task_id = "test_task_999"
        stalemate_type = "max_retries"
        value = 5
        error_message = "Task exceeded maximum retry attempts"
        
        # Mock HITL manager
        with patch('src.workflows.recovery_workflow.HITLWorkflowManager') as mock_hitl_class:
            with patch('src.workflows.recovery_workflow.NotificationAgent') as mock_notif_class:
                mock_hitl_manager = AsyncMock()
                mock_hitl_class.return_value = mock_hitl_manager
                mock_hitl_manager.create_hitl_request.return_value = "hitl_request_999"
                
                mock_notif_agent = AsyncMock()
                mock_notif_class.return_value = mock_notif_agent
                
                await recovery_workflow._escalate_to_human(task_id, stalemate_type, value, error_message)
        
        # Verify HITL request was created
        mock_hitl_manager.create_hitl_request.assert_called_once()
        call_args = mock_hitl_manager.create_hitl_request.call_args
        assert call_args[1]["request_type"].value == "STALEMATE_RESOLUTION"
        assert call_args[1]["source_task_id"] == task_id
        
        # Verify notification was sent
        mock_notif_agent.send_notification.assert_called_once()
        call_args = mock_notif_agent.send_notification.call_args
        assert call_args[1]["event_type"] == "stalemate_escalation"
        assert call_args[1]["task_id"] == task_id


class TestEnhancedErrorHandlingWorkflow:
    """Test the enhanced error handling workflow with all integrations"""
    
    @pytest.fixture
    async def enhanced_workflow(self):
        """Create an enhanced error handling workflow for testing"""
        workflow = EnhancedErrorHandlingWorkflow()
        await workflow.start()
        yield workflow
        await workflow.shutdown()
    
    @pytest.mark.asyncio
    async def test_cost_aware_error_handling(self, enhanced_workflow):
        """Test that error handling considers cost implications"""
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="High-cost API error",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="test_task_cost"
        )
        
        context = {
            "llm_tokens": 5000,
            "estimated_cost": 0.15,
            "execution_time": 30.0,
            "model_used": "gpt-4"
        }
        
        # Mock cost monitoring
        with patch.object(enhanced_workflow.cost_monitoring_agent, 'record_cost'):
            with patch.object(enhanced_workflow.cost_monitoring_agent, '_is_threshold_exceeded', return_value=True):
                result = await enhanced_workflow.handle_error(error, context)
        
        assert result.cost > 0
        assert result.cost_alerts_triggered is not None
        assert len(result.cost_alerts_triggered) > 0
    
    @pytest.mark.asyncio
    async def test_resource_scaling_integration(self, enhanced_workflow):
        """Test that error handling can trigger resource scaling"""
        error = create_error(
            error_code=ErrorCode.RESOURCE_ERROR,
            message="Resource exhaustion",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="test_task_resource"
        )
        
        context = {"resource_usage": {"cpu": 95, "memory": 90}}
        
        # Mock resource scaling
        with patch.object(enhanced_workflow, '_perform_resource_scaling', return_value=True):
            result = await enhanced_workflow.handle_error(error, context)
        
        assert result.resource_scaling_performed is True


class TestIntegration:
    """Integration tests for the complete error handling and recovery system"""
    
    @pytest.mark.asyncio
    async def test_end_to_end_error_handling_flow(self):
        """Test complete error handling flow from error creation to resolution"""
        # Create error
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="Integration test error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="integration_test_agent",
            task_id="integration_test_task"
        )
        
        # Initialize workflows
        error_workflow = ErrorHandlingWorkflow()
        recovery_workflow = RecoveryWorkflow()
        
        await error_workflow.start()
        await recovery_workflow.start_monitoring()
        
        try:
            # Handle error
            context = {"attempt_count": 0}
            result = await error_workflow.handle_error(error, context)
            
            # Verify error was processed
            assert result.success is True
            assert result.error_id == error.task_id
            
            # Check metrics
            metrics = error_workflow.get_metrics()
            assert metrics.total_errors_processed > 0
            
            # Check system health
            health = recovery_workflow.get_system_health()
            assert "circuit_breakers" in health
            assert "active_tasks" in health
            
        finally:
            await error_workflow.shutdown()
            await recovery_workflow.stop_monitoring()
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_integration(self):
        """Test that circuit breakers work with error handling"""
        # Create circuit breaker
        config = CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout=30,
            name="test_circuit"
        )
        circuit = CircuitBreaker(config)
        
        # Simulate failures
        async def failing_function():
            raise Exception("Simulated failure")
        
        # First failure
        with pytest.raises(Exception):
            await circuit.call(failing_function)
        
        # Second failure should open circuit
        with pytest.raises(Exception):
            await circuit.call(failing_function)
        
        # Circuit should be open
        assert circuit.state.value == "open"
        
        # Should not allow calls when open
        with pytest.raises(Exception, match="Circuit test_circuit is OPEN"):
            await circuit.call(failing_function)


class TestCostOptimization:
    """Test cost optimization features"""
    
    @pytest.mark.asyncio
    async def test_cost_threshold_monitoring(self):
        """Test that cost thresholds are properly monitored"""
        cost_agent = CostMonitoringAgent()
        await cost_agent.start()
        
        try:
            # Add a cost threshold
            from src.agents.cost_monitoring import CostThreshold
            threshold = CostThreshold(
                name="test_threshold",
                threshold_usd=10.0,
                time_window_minutes=60,
                severity="high",
                action="alert"
            )
            cost_agent.add_cost_threshold(threshold)
            
            # Record cost that exceeds threshold
            cost_metrics = CostMetrics(
                llm_tokens_used=2000,
                estimated_cost_usd=15.0,
                execution_time_seconds=20.0,
                model_used="gpt-4"
            )
            
            await cost_agent.record_cost("test_task", cost_metrics)
            
            # Check that alert was triggered
            alerts = cost_agent.get_active_alerts()
            assert len(alerts) > 0
            assert any(alert.threshold_name == "test_threshold" for alert in alerts)
            
        finally:
            await cost_agent.stop()


class TestNotificationSystem:
    """Test notification system integration"""
    
    @pytest.mark.asyncio
    async def test_error_notification_delivery(self):
        """Test that error notifications are properly delivered"""
        notification_agent = NotificationAgent()
        await notification_agent.start()
        
        try:
            # Create test error
            error = create_error(
                error_code=ErrorCode.SECURITY_ERROR,
                message="Test security error",
                severity=ErrorSeverity.HIGH,
                source_agent_id="test_agent",
                task_id="test_task"
            )
            
            # Send notification
            notification_id = await notification_agent.notify_error(error)
            
            assert notification_id is not None
            
            # Check notification summary
            summary = notification_agent.get_notification_summary()
            assert summary["total_events"] > 0
            
        finally:
            await notification_agent.stop()


if __name__ == "__main__":
    pytest.main([__file__, "-v"]) 