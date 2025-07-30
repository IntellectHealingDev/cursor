"""
Test suite for Phase 3.3: Error Handling and Recovery

This test suite validates the comprehensive error handling implementation including:
- Error Analysis Agent
- Recovery Workflow with Circuit Breakers
- Error Handling Workflow
- Enhanced error handling utilities
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from src.agents.error_analysis import ErrorAnalysisAgent, ErrorAnalysisResult, BugReport
from src.workflows.recovery_workflow import (
    RecoveryWorkflow, CircuitBreaker, CircuitBreakerConfig,
    CircuitState, StalemateConfig, RecoveryAction, RecoveryResult
)
from src.workflows.error_handling_workflow import (
    ErrorHandlingWorkflow, ErrorHandlingResult, ErrorHandlingMetrics
)
from src.utils.error_handling import (
    Error, ErrorSeverity, ErrorCode, error_handler,
    should_retry, get_retry_delay, is_transient_error, should_escalate_to_human,
    create_error
)

class TestErrorAnalysisAgent:
    """Test the Error Analysis Agent functionality"""
    
    @pytest.fixture
    def error_analysis_agent(self):
        """Create an Error Analysis Agent instance"""
        return ErrorAnalysisAgent()
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error for testing"""
        return Error(
            error_code=ErrorCode.API_ERROR,
            message="API request failed with timeout",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="test_task_123",
            details={"endpoint": "/api/test", "timeout": 30}
        )
    
    def test_error_analysis_agent_initialization(self, error_analysis_agent):
        """Test Error Analysis Agent initialization"""
        assert error_analysis_agent.name == "error_analysis_agent"
        assert "error_triage" in error_analysis_agent.capabilities
        assert "root_cause_analysis" in error_analysis_agent.capabilities
        assert "bug_report_generation" in error_analysis_agent.capabilities
        assert "recovery_planning" in error_analysis_agent.capabilities
        assert "pattern_recognition" in error_analysis_agent.capabilities
    
    def test_recovery_strategies_initialization(self, error_analysis_agent):
        """Test that recovery strategies are properly initialized"""
        assert ErrorCode.API_ERROR in error_analysis_agent.recovery_strategies
        assert ErrorCode.TIMEOUT_ERROR in error_analysis_agent.recovery_strategies
        assert ErrorCode.RESOURCE_ERROR in error_analysis_agent.recovery_strategies
        assert ErrorCode.VALIDATION_ERROR in error_analysis_agent.recovery_strategies
        assert ErrorCode.TOOL_EXECUTION_FAILED in error_analysis_agent.recovery_strategies
        
        # Check that strategies contain expected actions
        api_strategies = error_analysis_agent.recovery_strategies[ErrorCode.API_ERROR]
        assert "retry_with_backoff" in api_strategies
        assert "check_credentials" in api_strategies
        assert "verify_endpoint" in api_strategies
    
    @pytest.mark.asyncio
    async def test_perform_triage(self, error_analysis_agent, sample_error):
        """Test error triage functionality"""
        result = await error_analysis_agent._perform_triage(sample_error)
        
        assert isinstance(result, ErrorAnalysisResult)
        assert result.analysis_type.value == "triage"
        assert result.error_id == sample_error.task_id
        assert result.severity == sample_error.severity
        assert isinstance(result.requires_human_review, bool)
        assert isinstance(result.confidence_score, float)
        assert 0.0 <= result.confidence_score <= 1.0
    
    @pytest.mark.asyncio
    async def test_perform_root_cause_analysis(self, error_analysis_agent, sample_error):
        """Test root cause analysis functionality"""
        with patch.object(error_analysis_agent.llm, 'generate_str', new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = """
            hypothesis: Network connectivity issue
            confidence: 0.8
            fix: Retry with exponential backoff
            review: no
            """
            
            result = await error_analysis_agent._perform_root_cause_analysis(sample_error)
            
            assert isinstance(result, ErrorAnalysisResult)
            assert result.analysis_type.value == "root_cause"
            assert result.error_id == sample_error.task_id
            assert result.root_cause is not None
            assert result.confidence_score > 0.0
    
    @pytest.mark.asyncio
    async def test_generate_bug_report(self, error_analysis_agent, sample_error):
        """Test bug report generation"""
        analysis_result = ErrorAnalysisResult(
            analysis_type="root_cause",
            error_id=sample_error.task_id,
            severity=sample_error.severity,
            root_cause="Network timeout",
            proposed_fix="Implement retry logic",
            confidence_score=0.8,
            requires_human_review=False
        )
        
        bug_report = await error_analysis_agent._generate_bug_report(sample_error, analysis_result)
        
        assert isinstance(bug_report, BugReport)
        assert bug_report.title is not None
        assert bug_report.description is not None
        assert bug_report.severity == sample_error.severity
        assert len(bug_report.steps_to_reproduce) > 0
        assert bug_report.proposed_solution is not None
        assert len(bug_report.affected_components) > 0
        assert bug_report.confidence_score == 0.8
    
    def test_find_related_errors(self, error_analysis_agent, sample_error):
        """Test finding related errors"""
        # Add some test errors to the error handler
        related_error = Error(
            error_code=ErrorCode.API_ERROR,
            message="Another API timeout",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task_456"
        )
        
        error_handler.record_error(sample_error)
        error_handler.record_error(related_error)
        
        related_errors = error_analysis_agent._find_related_errors(sample_error)
        
        assert len(related_errors) >= 1
        assert any(e.error_code == sample_error.error_code for e in related_errors)
        assert any(e.source_agent_id == sample_error.source_agent_id for e in related_errors)
    
    def test_update_error_patterns(self, error_analysis_agent, sample_error):
        """Test error pattern recognition"""
        # Clear existing patterns
        error_analysis_agent.error_patterns.clear()
        
        # Add error to handler
        error_handler.record_error(sample_error)
        
        # Update patterns
        error_analysis_agent._update_error_patterns()
        
        pattern_key = f"{sample_error.error_code}_{sample_error.source_agent_id}"
        assert pattern_key in error_analysis_agent.error_patterns
        
        pattern = error_analysis_agent.error_patterns[pattern_key]
        assert pattern["count"] >= 1
        assert sample_error.severity in pattern["severities"]

class TestRecoveryWorkflow:
    """Test the Recovery Workflow functionality"""
    
    @pytest.fixture
    def recovery_workflow(self):
        """Create a Recovery Workflow instance"""
        return RecoveryWorkflow()
    
    @pytest.fixture
    def circuit_breaker_config(self):
        """Create a circuit breaker configuration"""
        return CircuitBreakerConfig(
            name="test_circuit",
            failure_threshold=3,
            recovery_timeout=60
        )
    
    def test_recovery_workflow_initialization(self, recovery_workflow):
        """Test Recovery Workflow initialization"""
        assert recovery_workflow.name == "recovery_workflow"
        assert len(recovery_workflow.circuit_breakers) > 0
        assert len(recovery_workflow.recovery_actions) > 0
        
        # Check default circuit breakers
        expected_circuits = ["llm_api", "dockashell", "github_api", "zen_tools"]
        for circuit_name in expected_circuits:
            assert circuit_name in recovery_workflow.circuit_breakers
    
    def test_circuit_breaker_initialization(self, circuit_breaker_config):
        """Test Circuit Breaker initialization"""
        circuit = CircuitBreaker(circuit_breaker_config)
        
        assert circuit.config == circuit_breaker_config
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0
        assert circuit.last_failure_time is None
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_success(self, circuit_breaker_config):
        """Test Circuit Breaker success handling"""
        circuit = CircuitBreaker(circuit_breaker_config)
        
        async def successful_function():
            return "success"
        
        result = await circuit.call(successful_function)
        
        assert result == "success"
        assert circuit.state == CircuitState.CLOSED
        assert circuit.failure_count == 0
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_failure(self, circuit_breaker_config):
        """Test Circuit Breaker failure handling"""
        circuit = CircuitBreaker(circuit_breaker_config)
        
        async def failing_function():
            raise Exception("Test failure")
        
        # Fail multiple times to open circuit
        for _ in range(circuit_breaker_config.failure_threshold):
            with pytest.raises(Exception):
                await circuit.call(failing_function)
        
        assert circuit.state == CircuitState.OPEN
        assert circuit.failure_count >= circuit_breaker_config.failure_threshold
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_half_open(self, circuit_breaker_config):
        """Test Circuit Breaker half-open state"""
        circuit = CircuitBreaker(circuit_breaker_config)
        
        # Open the circuit
        circuit.state = CircuitState.OPEN
        circuit.failure_count = circuit_breaker_config.failure_threshold
        circuit.last_failure_time = datetime.utcnow() - timedelta(seconds=circuit_breaker_config.recovery_timeout + 10)
        
        async def successful_function():
            return "success"
        
        # Should transition to half-open and then closed
        result = await circuit.call(successful_function)
        
        assert result == "success"
        assert circuit.state == CircuitState.CLOSED
    
    def test_stalemate_config_initialization(self):
        """Test StalemateConfig initialization"""
        config = StalemateConfig()
        
        assert config.max_retries == 3
        assert config.max_duration == 300
        assert config.max_cost == 100.0
        assert config.detection_interval == 30
    
    def test_recovery_action_initialization(self):
        """Test RecoveryAction initialization"""
        def test_action():
            return True
        
        action = RecoveryAction(
            name="test_action",
            description="Test recovery action",
            action=test_action,
            priority=1,
            timeout=30
        )
        
        assert action.name == "test_action"
        assert action.description == "Test recovery action"
        assert action.action == test_action
        assert action.priority == 1
        assert action.timeout == 30
        assert action.retry_count == 0
        assert action.max_retries == 3
    
    @pytest.mark.asyncio
    async def test_execute_recovery_action(self, recovery_workflow):
        """Test recovery action execution"""
        async def test_action():
            return True
        
        action = RecoveryAction(
            name="test_action",
            description="Test action",
            action=test_action,
            timeout=5
        )
        
        result = await recovery_workflow._execute_recovery_action(action)
        
        assert isinstance(result, RecoveryResult)
        assert result.success is True
        assert result.action_name == "test_action"
        assert result.recovery_time > 0
    
    @pytest.mark.asyncio
    async def test_execute_recovery_action_timeout(self, recovery_workflow):
        """Test recovery action timeout handling"""
        async def slow_action():
            await asyncio.sleep(10)  # Longer than timeout
            return True
        
        action = RecoveryAction(
            name="slow_action",
            description="Slow action",
            action=slow_action,
            timeout=1
        )
        
        result = await recovery_workflow._execute_recovery_action(action)
        
        assert isinstance(result, RecoveryResult)
        assert result.success is False
        assert "timeout" in result.error_message.lower()
    
    def test_update_task_metrics(self, recovery_workflow):
        """Test task metrics update"""
        task_id = "test_task_123"
        metrics = {
            "retry_count": 2,
            "total_cost": 50.0
        }
        
        recovery_workflow.update_task_metrics(task_id, metrics)
        
        assert task_id in recovery_workflow.task_metrics
        assert recovery_workflow.task_metrics[task_id]["retry_count"] == 2
        assert recovery_workflow.task_metrics[task_id]["total_cost"] == 50.0
    
    def test_get_system_health(self, recovery_workflow):
        """Test system health reporting"""
        health = recovery_workflow.get_system_health()
        
        assert "circuit_breakers" in health
        assert "active_tasks" in health
        assert "error_summary" in health
        assert "recovery_actions" in health
        
        # Check circuit breaker health
        circuit_health = health["circuit_breakers"]
        assert "llm_api" in circuit_health
        assert "state" in circuit_health["llm_api"]
        assert "failure_count" in circuit_health["llm_api"]

class TestErrorHandlingWorkflow:
    """Test the Error Handling Workflow functionality"""
    
    @pytest.fixture
    def error_handling_workflow(self):
        """Create an Error Handling Workflow instance"""
        return ErrorHandlingWorkflow()
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error for testing"""
        return Error(
            error_code=ErrorCode.API_ERROR,
            message="API request failed",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task_123"
        )
    
    def test_error_handling_workflow_initialization(self, error_handling_workflow):
        """Test Error Handling Workflow initialization"""
        assert error_handling_workflow.name == "error_handling_workflow"
        assert error_handling_workflow.error_analysis_agent is not None
        assert error_handling_workflow.recovery_workflow is not None
        assert isinstance(error_handling_workflow.metrics, ErrorHandlingMetrics)
    
    @pytest.mark.asyncio
    async def test_handle_error(self, error_handling_workflow, sample_error):
        """Test error handling workflow"""
        with patch.object(error_handling_workflow, '_process_error', new_callable=AsyncMock) as mock_process:
            mock_process.return_value = ErrorHandlingResult(
                success=True,
                error_id=sample_error.task_id,
                action_taken="automated_recovery",
                recovery_attempted=True,
                recovery_successful=True,
                escalated_to_human=False,
                final_status="recovered",
                processing_time=1.0
            )
            
            result = await error_handling_workflow.handle_error(sample_error)
            
            assert isinstance(result, ErrorHandlingResult)
            assert result.success is True
            assert result.error_id == sample_error.task_id
            assert result.action_taken == "automated_recovery"
            assert result.recovery_attempted is True
            assert result.recovery_successful is True
            assert result.escalated_to_human is False
            assert result.final_status == "recovered"
            assert result.processing_time > 0
    
    def test_get_circuit_breaker_name(self, error_handling_workflow):
        """Test circuit breaker name determination"""
        # Test API error
        api_error = Error(
            error_code=ErrorCode.API_ERROR,
            message="API error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert error_handling_workflow._get_circuit_breaker_name(api_error) == "llm_api"
        
        # Test DockaShell error
        dockashell_error = Error(
            error_code=ErrorCode.TOOL_EXECUTION_FAILED,
            message="DockaShell error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="dockashell_agent",
            task_id="test_task"
        )
        assert error_handling_workflow._get_circuit_breaker_name(dockashell_error) == "dockashell"
    
    @pytest.mark.asyncio
    async def test_assess_error(self, error_handling_workflow, sample_error):
        """Test error assessment"""
        assessment = await error_handling_workflow._assess_error(sample_error, {})
        
        assert isinstance(assessment, dict)
        assert "related_errors" in assessment
        assert "pattern_count" in assessment
        assert "is_transient" in assessment
        assert "should_escalate" in assessment
        assert "error_count" in assessment
    
    @pytest.mark.asyncio
    async def test_check_circuit_breakers(self, error_handling_workflow, sample_error):
        """Test circuit breaker checking"""
        result = await error_handling_workflow._check_circuit_breakers(sample_error)
        
        assert isinstance(result, dict)
        assert "can_proceed" in result
        assert "circuit_name" in result
        assert "state" in result
        
        # Should be able to proceed with default circuit
        assert result["can_proceed"] is True
    
    def test_update_metrics(self, error_handling_workflow):
        """Test metrics update"""
        initial_metrics = error_handling_workflow.metrics
        
        result = ErrorHandlingResult(
            success=True,
            error_id="test_task",
            action_taken="test_action",
            recovery_attempted=True,
            recovery_successful=True,
            escalated_to_human=False,
            final_status="recovered",
            processing_time=2.0,
            cost=10.0
        )
        
        error_handling_workflow._update_metrics(result)
        
        assert error_handling_workflow.metrics.total_errors_processed == initial_metrics.total_errors_processed + 1
        assert error_handling_workflow.metrics.successful_recoveries == initial_metrics.successful_recoveries + 1
        assert error_handling_workflow.metrics.total_cost == initial_metrics.total_cost + 10.0
    
    def test_get_metrics(self, error_handling_workflow):
        """Test metrics retrieval"""
        metrics = error_handling_workflow.get_metrics()
        
        assert isinstance(metrics, ErrorHandlingMetrics)
        assert hasattr(metrics, 'total_errors_processed')
        assert hasattr(metrics, 'successful_recoveries')
        assert hasattr(metrics, 'human_escalations')
        assert hasattr(metrics, 'average_processing_time')
        assert hasattr(metrics, 'total_cost')
    
    def test_get_system_health(self, error_handling_workflow):
        """Test system health reporting"""
        health = error_handling_workflow.get_system_health()
        
        assert "error_handling" in health
        error_handling_health = health["error_handling"]
        
        assert "metrics" in error_handling_health
        assert "active_handling" in error_handling_health
        assert "recovery_workflow" in error_handling_health
        assert "error_analysis" in error_handling_health

class TestErrorHandlingUtilities:
    """Test the enhanced error handling utilities"""
    
    @pytest.fixture
    def sample_error(self):
        """Create a sample error for testing"""
        return Error(
            error_code=ErrorCode.API_ERROR,
            message="API request failed with timeout",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="test_task_123"
        )
    
    def test_should_retry_transient_error(self, sample_error):
        """Test retry decision for transient errors"""
        assert should_retry(sample_error) is True
    
    def test_should_retry_security_error(self):
        """Test retry decision for security errors"""
        security_error = Error(
            error_code=ErrorCode.SECURITY_ERROR,
            message="Security violation",
            severity=ErrorSeverity.CRITICAL,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert should_retry(security_error) is False
    
    def test_should_retry_critical_error(self):
        """Test retry decision for critical errors"""
        critical_error = Error(
            error_code=ErrorCode.LOGIC_ERROR,
            message="Critical logic error",
            severity=ErrorSeverity.CRITICAL,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert should_retry(critical_error) is False
    
    def test_get_retry_delay(self, sample_error):
        """Test retry delay calculation"""
        # Test first attempt
        delay1 = get_retry_delay(sample_error, 0)
        assert 0.1 <= delay1 <= 2.0
        
        # Test exponential backoff
        delay2 = get_retry_delay(sample_error, 1)
        delay3 = get_retry_delay(sample_error, 2)
        
        assert delay3 > delay2 > delay1
        
        # Test maximum delay cap
        delay_max = get_retry_delay(sample_error, 10)
        assert delay_max <= 60.0
    
    def test_is_transient_error(self, sample_error):
        """Test transient error detection"""
        assert is_transient_error(sample_error) is True
        
        # Test non-transient error
        logic_error = Error(
            error_code=ErrorCode.LOGIC_ERROR,
            message="Invalid logic",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert is_transient_error(logic_error) is False
        
        # Test transient message
        timeout_error = Error(
            error_code=ErrorCode.LOGIC_ERROR,
            message="Connection timeout occurred",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert is_transient_error(timeout_error) is True
    
    def test_should_escalate_to_human_critical(self):
        """Test human escalation for critical errors"""
        critical_error = Error(
            error_code=ErrorCode.LOGIC_ERROR,
            message="Critical error",
            severity=ErrorSeverity.CRITICAL,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert should_escalate_to_human(critical_error) is True
    
    def test_should_escalate_to_human_security(self):
        """Test human escalation for security errors"""
        security_error = Error(
            error_code=ErrorCode.SECURITY_ERROR,
            message="Security violation",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        assert should_escalate_to_human(security_error) is True
    
    def test_should_escalate_to_human_attempts(self):
        """Test human escalation after multiple attempts"""
        normal_error = Error(
            error_code=ErrorCode.API_ERROR,
            message="API error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task"
        )
        
        # Should not escalate on first attempt
        assert should_escalate_to_human(normal_error, 0) is False
        
        # Should escalate after too many attempts
        assert should_escalate_to_human(normal_error, 5) is True
    
    def test_create_error(self):
        """Test error creation utility"""
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="Test error",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="test_agent",
            task_id="test_task",
            details={"test": "data"}
        )
        
        assert isinstance(error, Error)
        assert error.error_code == ErrorCode.API_ERROR
        assert error.message == "Test error"
        assert error.severity == ErrorSeverity.MEDIUM
        assert error.source_agent_id == "test_agent"
        assert error.task_id == "test_task"
        assert error.details["test"] == "data"
        
        # Check that error was recorded
        task_errors = error_handler.get_task_errors("test_task")
        assert len(task_errors) > 0
        assert task_errors[-1] == error

class TestIntegration:
    """Integration tests for the complete error handling system"""
    
    @pytest.mark.asyncio
    async def test_complete_error_handling_flow(self):
        """Test the complete error handling flow"""
        # Create error handling workflow
        workflow = ErrorHandlingWorkflow()
        
        # Create a test error
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="Test API timeout",
            severity=ErrorSeverity.HIGH,
            source_agent_id="test_agent",
            task_id="integration_test_task"
        )
        
        # Handle the error
        result = await workflow.handle_error(error)
        
        # Verify result
        assert isinstance(result, ErrorHandlingResult)
        assert result.error_id == error.task_id
        
        # Check system health
        health = workflow.get_system_health()
        assert "error_handling" in health
        
        # Clean up
        await workflow.shutdown()
    
    @pytest.mark.asyncio
    async def test_circuit_breaker_integration(self):
        """Test circuit breaker integration with error handling"""
        workflow = ErrorHandlingWorkflow()
        
        # Get circuit breaker
        circuit = workflow.recovery_workflow.get_circuit_breaker("llm_api")
        assert circuit is not None
        
        # Create multiple API errors to trigger circuit breaker
        for i in range(5):
            error = create_error(
                error_code=ErrorCode.API_ERROR,
                message=f"API error {i}",
                severity=ErrorSeverity.MEDIUM,
                source_agent_id="test_agent",
                task_id=f"circuit_test_{i}"
            )
            
            # Handle error
            result = await workflow.handle_error(error)
            assert isinstance(result, ErrorHandlingResult)
        
        # Check circuit breaker state
        health = workflow.recovery_workflow.get_system_health()
        circuit_health = health["circuit_breakers"]["llm_api"]
        
        # Circuit should be open after multiple failures
        assert circuit_health["failure_count"] >= 3
        
        # Clean up
        await workflow.shutdown()
    
    @pytest.mark.asyncio
    async def test_error_analysis_integration(self):
        """Test error analysis integration"""
        workflow = ErrorHandlingWorkflow()
        
        # Create multiple related errors
        for i in range(3):
            error = create_error(
                error_code=ErrorCode.TIMEOUT_ERROR,
                message=f"Timeout error {i}",
                severity=ErrorSeverity.MEDIUM,
                source_agent_id="test_agent",
                task_id=f"analysis_test_{i}"
            )
            
            # Handle error
            result = await workflow.handle_error(error)
            assert isinstance(result, ErrorHandlingResult)
        
        # Check error patterns
        error_summary = workflow.error_analysis_agent.get_error_summary()
        assert error_summary["total_errors"] >= 3
        
        # Check for pattern recognition
        pattern_key = f"{ErrorCode.TIMEOUT_ERROR}_test_agent"
        if pattern_key in workflow.error_analysis_agent.error_patterns:
            pattern = workflow.error_analysis_agent.error_patterns[pattern_key]
            assert pattern["count"] >= 3
        
        # Clean up
        await workflow.shutdown()

if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"]) 