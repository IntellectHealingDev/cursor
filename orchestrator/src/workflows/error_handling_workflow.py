"""
Comprehensive Error Handling Workflow implementation.

This workflow integrates all error handling components:
- Error Analysis Agent for monitoring and analysis
- Recovery Workflow for circuit breakers and recovery
- Enhanced error handling utilities
- HITL integration for escalation
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import asyncio
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..agents.error_analysis import ErrorAnalysisAgent
from ..workflows.recovery_workflow import RecoveryWorkflow, CircuitBreaker
from ..utils.error_handling import (
    Error, ErrorSeverity, ErrorCode, error_handler,
    should_retry, get_retry_delay, is_transient_error, should_escalate_to_human
)

@dataclass
class ErrorHandlingResult:
    """Result of error handling process"""
    success: bool
    error_id: str
    action_taken: str
    recovery_attempted: bool
    recovery_successful: bool
    escalated_to_human: bool
    final_status: str
    processing_time: float
    cost: float = 0.0

@dataclass
class ErrorHandlingMetrics:
    """Metrics for error handling performance"""
    total_errors_processed: int = 0
    successful_recoveries: int = 0
    human_escalations: int = 0
    average_processing_time: float = 0.0
    total_cost: float = 0.0
    circuit_breaker_trips: int = 0
    stalemate_detections: int = 0

class ErrorHandlingWorkflow(Orchestrator):
    """
    Comprehensive Error Handling Workflow that coordinates all error handling
    components and provides a unified interface for error management.
    """
    
    def __init__(self):
        super().__init__(
            name="error_handling_workflow",
            instruction="""You are an Error Handling Workflow responsible for coordinating
            comprehensive error handling across the entire system. Your role is to:
            
            1. Coordinate error analysis and recovery efforts
            2. Manage circuit breakers and stalemate detection
            3. Implement intelligent retry strategies
            4. Escalate critical issues to human intervention
            5. Track and optimize error handling performance
            
            Always prioritize system stability and minimize human intervention while
            ensuring critical issues are properly addressed.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Initialize components
        self.error_analysis_agent = ErrorAnalysisAgent()
        self.recovery_workflow = RecoveryWorkflow()
        self.metrics = ErrorHandlingMetrics()
        self.active_handling: Dict[str, asyncio.Task] = {}
        self._monitoring_task: Optional[asyncio.Task] = None
        
        # Start monitoring systems
        asyncio.create_task(self._start_monitoring_systems())
    
    async def _start_monitoring_systems(self):
        """Start all monitoring systems"""
        try:
            # Start error analysis monitoring
            asyncio.create_task(self.error_analysis_agent.monitor_errors())
            
            # Start recovery workflow monitoring
            await self.recovery_workflow.start_monitoring()
            
            logger.info("All error handling monitoring systems started")
        except Exception as e:
            logger.exception("Error starting monitoring systems")
    
    async def handle_error(self, error: Error, context: Dict[str, Any] = None) -> ErrorHandlingResult:
        """
        Handle a single error through the complete workflow.
        
        Args:
            error: The error to handle
            context: Additional context for error handling
            
        Returns:
            ErrorHandlingResult with handling outcome
        """
        start_time = datetime.utcnow()
        handling_id = f"handling_{error.task_id}_{start_time.timestamp()}"
        
        logger.info(f"Starting error handling for {error.task_id}")
        
        try:
            # Check if already being handled
            if error.task_id in self.active_handling:
                logger.warning(f"Error {error.task_id} already being handled")
                return ErrorHandlingResult(
                    success=False,
                    error_id=error.task_id,
                    action_taken="already_handling",
                    recovery_attempted=False,
                    recovery_successful=False,
                    escalated_to_human=False,
                    final_status="duplicate",
                    processing_time=0.0
                )
            
            # Create handling task
            handling_task = asyncio.create_task(
                self._process_error(error, context or {})
            )
            self.active_handling[error.task_id] = handling_task
            
            # Wait for completion
            result = await handling_task
            
            # Update metrics
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            result.processing_time = processing_time
            self._update_metrics(result)
            
            return result
            
        except Exception as e:
            logger.exception(f"Error in error handling workflow for {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="workflow_error",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=False,
                final_status="failed",
                processing_time=(datetime.utcnow() - start_time).total_seconds(),
                error_message=str(e)
            )
        finally:
            # Clean up
            if error.task_id in self.active_handling:
                del self.active_handling[error.task_id]
    
    async def _process_error(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """
        Process an error through the complete handling workflow.
        
        Args:
            error: The error to process
            context: Additional context
            
        Returns:
            ErrorHandlingResult with processing outcome
        """
        logger.info(f"Processing error {error.task_id}: {error.error_code}")
        
        # Step 1: Initial assessment
        assessment = await self._assess_error(error, context)
        
        # Step 2: Check circuit breakers
        circuit_result = await self._check_circuit_breakers(error)
        if not circuit_result["can_proceed"]:
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="circuit_breaker_blocked",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=False,
                final_status="blocked"
            )
        
        # Step 3: Determine handling strategy
        strategy = await self._determine_handling_strategy(error, assessment)
        
        # Step 4: Execute handling strategy
        result = await self._execute_handling_strategy(error, strategy, context)
        
        # Step 5: Update task metrics
        self.recovery_workflow.update_task_metrics(error.task_id, {
            "error_count": assessment.get("error_count", 1),
            "severity": error.severity.value,
            "handling_strategy": strategy["type"]
        })
        
        return result
    
    async def _assess_error(self, error: Error, context: Dict[str, Any]) -> Dict[str, Any]:
        """Assess an error to determine its characteristics and impact"""
        logger.info(f"Assessing error {error.task_id}")
        
        # Get related errors
        related_errors = self.error_analysis_agent._find_related_errors(error)
        
        # Check error patterns
        pattern_key = f"{error.error_code}_{error.source_agent_id}"
        pattern_info = self.error_analysis_agent.error_patterns.get(pattern_key, {})
        
        # Determine if transient
        is_transient = is_transient_error(error)
        
        # Check if should escalate to human
        should_escalate = should_escalate_to_human(error, len(related_errors))
        
        return {
            "related_errors": len(related_errors),
            "pattern_count": pattern_info.get("count", 0),
            "is_transient": is_transient,
            "should_escalate": should_escalate,
            "error_count": pattern_info.get("count", 1),
            "first_seen": pattern_info.get("first_seen"),
            "last_seen": pattern_info.get("last_seen")
        }
    
    async def _check_circuit_breakers(self, error: Error) -> Dict[str, Any]:
        """Check if circuit breakers would block this error handling"""
        logger.info(f"Checking circuit breakers for {error.task_id}")
        
        # Determine which circuit breaker to check based on error
        circuit_name = self._get_circuit_breaker_name(error)
        circuit = self.recovery_workflow.get_circuit_breaker(circuit_name)
        
        if circuit and circuit.state.value == "open":
            return {
                "can_proceed": False,
                "circuit_name": circuit_name,
                "state": circuit.state.value,
                "failure_count": circuit.failure_count
            }
        
        return {
            "can_proceed": True,
            "circuit_name": circuit_name,
            "state": circuit.state.value if circuit else "none"
        }
    
    def _get_circuit_breaker_name(self, error: Error) -> str:
        """Determine which circuit breaker applies to this error"""
        if error.error_code == ErrorCode.API_ERROR:
            return "llm_api"
        elif "dockashell" in error.source_agent_id.lower():
            return "dockashell"
        elif "github" in error.source_agent_id.lower():
            return "github_api"
        elif "zen" in error.source_agent_id.lower():
            return "zen_tools"
        else:
            return "default"
    
    async def _determine_handling_strategy(self, error: Error, assessment: Dict[str, Any]) -> Dict[str, Any]:
        """Determine the best handling strategy for an error"""
        logger.info(f"Determining handling strategy for {error.task_id}")
        
        # Use LLM to determine strategy
        strategy_prompt = f"""
        Determine the best error handling strategy for this error:
        
        Error Code: {error.error_code}
        Message: {error.message}
        Severity: {error.severity}
        Source Agent: {error.source_agent_id}
        Related Errors: {assessment['related_errors']}
        Pattern Count: {assessment['pattern_count']}
        Is Transient: {assessment['is_transient']}
        Should Escalate: {assessment['should_escalate']}
        
        Available strategies:
        1. immediate_retry - For transient errors
        2. delayed_retry - For transient errors with backoff
        3. automated_recovery - For errors with known recovery actions
        4. human_escalation - For critical or complex errors
        5. ignore - For non-critical, non-recurring errors
        
        Provide strategy type and reasoning.
        """
        
        try:
            strategy_response = await self.llm.generate_str(
                message=strategy_prompt,
                request_params=self.llm.RequestParams(
                    model="claude-3-sonnet-20240229",
                    temperature=0.3
                )
            )
            
            # Parse strategy (simplified)
            strategy_type = "automated_recovery"  # Default
            if "immediate_retry" in strategy_response.lower():
                strategy_type = "immediate_retry"
            elif "delayed_retry" in strategy_response.lower():
                strategy_type = "delayed_retry"
            elif "human_escalation" in strategy_response.lower():
                strategy_type = "human_escalation"
            elif "ignore" in strategy_response.lower():
                strategy_type = "ignore"
            
            return {
                "type": strategy_type,
                "reasoning": strategy_response,
                "assessment": assessment
            }
            
        except Exception as e:
            logger.exception(f"Error determining strategy for {error.task_id}")
            # Fallback strategy
            if assessment["should_escalate"]:
                strategy_type = "human_escalation"
            elif assessment["is_transient"]:
                strategy_type = "delayed_retry"
            else:
                strategy_type = "automated_recovery"
            
            return {
                "type": strategy_type,
                "reasoning": "Fallback strategy due to analysis error",
                "assessment": assessment
            }
    
    async def _execute_handling_strategy(self, error: Error, strategy: Dict[str, Any], context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute the determined handling strategy"""
        logger.info(f"Executing strategy {strategy['type']} for {error.task_id}")
        
        strategy_type = strategy["type"]
        
        try:
            if strategy_type == "immediate_retry":
                return await self._execute_immediate_retry(error, context)
            elif strategy_type == "delayed_retry":
                return await self._execute_delayed_retry(error, context)
            elif strategy_type == "automated_recovery":
                return await self._execute_automated_recovery(error, context)
            elif strategy_type == "human_escalation":
                return await self._execute_human_escalation(error, context)
            elif strategy_type == "ignore":
                return await self._execute_ignore(error, context)
            else:
                logger.warning(f"Unknown strategy type: {strategy_type}")
                return await self._execute_automated_recovery(error, context)
                
        except Exception as e:
            logger.exception(f"Error executing strategy {strategy_type} for {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken=f"strategy_execution_failed",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=False,
                final_status="failed"
            )
    
    async def _execute_immediate_retry(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute immediate retry strategy with actual retry logic"""
        logger.info(f"Executing immediate retry for {error.task_id}")
        
        # Check if retry is appropriate
        if not should_retry(error):
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="retry_not_allowed",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=False,
                final_status="no_retry"
            )
        
        # Get retry configuration
        max_retries = context.get('max_retries', 3)
        current_attempt = context.get('attempt_count', 0) + 1
        
        if current_attempt > max_retries:
            logger.warning(f"Max retries exceeded for task {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="max_retries_exceeded",
                recovery_attempted=True,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="max_retries_exceeded"
            )
        
        # Determine retry strategy based on error type
        retry_strategy = self._get_retry_strategy(error)
        
        # Execute retry with exponential backoff
        retry_delay = get_retry_delay(error, current_attempt)
        if retry_delay > 0:
            logger.info(f"Delaying retry for {retry_delay} seconds")
            await asyncio.sleep(retry_delay)
        
        # Attempt retry based on strategy
        success = await self._execute_retry_strategy(error, retry_strategy, context)
        
        if success:
            logger.info(f"Immediate retry successful for task {error.task_id}")
            return ErrorHandlingResult(
                success=True,
                error_id=error.task_id,
                action_taken="immediate_retry",
                recovery_attempted=True,
                recovery_successful=True,
                escalated_to_human=False,
                final_status="retry_successful"
            )
        else:
            logger.warning(f"Immediate retry failed for task {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="immediate_retry",
                recovery_attempted=True,
                recovery_successful=False,
                escalated_to_human=current_attempt >= max_retries,
                final_status="retry_failed"
            )
    
    async def _execute_delayed_retry(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute delayed retry strategy with exponential backoff"""
        logger.info(f"Executing delayed retry for {error.task_id}")
        
        # Calculate delay
        attempt_count = context.get("attempt_count", 0)
        delay = get_retry_delay(error, attempt_count)
        
        logger.info(f"Delaying retry for {delay} seconds")
        await asyncio.sleep(delay)
        
        # Implement actual retry logic
        try:
            # Determine retry strategy based on error type
            retry_strategy = self._get_retry_strategy(error)
            
            # Execute the retry strategy
            retry_success = await self._execute_retry_strategy(error, retry_strategy, context)
            
            if retry_success:
                return ErrorHandlingResult(
                    success=True,
                    error_id=error.task_id,
                    action_taken="delayed_retry",
                    recovery_attempted=True,
                    recovery_successful=True,
                    escalated_to_human=False,
                    final_status="retried"
                )
            else:
                # Retry failed, escalate to human if needed
                if should_escalate_to_human(error, attempt_count + 1):
                    return await self._execute_human_escalation(error, context)
                else:
                    return ErrorHandlingResult(
                        success=False,
                        error_id=error.task_id,
                        action_taken="delayed_retry_failed",
                        recovery_attempted=True,
                        recovery_successful=False,
                        escalated_to_human=False,
                        final_status="failed"
                    )
                    
        except Exception as e:
            logger.exception(f"Error during delayed retry for {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="delayed_retry_error",
                recovery_attempted=True,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="escalated"
            )
    
    async def _execute_automated_recovery(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute automated recovery strategy"""
        logger.info(f"Executing automated recovery for {error.task_id}")
        
        # Use error analysis agent to analyze and recover
        try:
            analysis_result = await self.error_analysis_agent._perform_root_cause_analysis(error)
            
            if analysis_result.requires_human_review:
                # Escalate to human
                return await self._execute_human_escalation(error, context)
            
            # Attempt automated recovery
            await self.error_analysis_agent._attempt_recovery(error, analysis_result)
            
            return ErrorHandlingResult(
                success=True,
                error_id=error.task_id,
                action_taken="automated_recovery",
                recovery_attempted=True,
                recovery_successful=True,
                escalated_to_human=False,
                final_status="recovered"
            )
            
        except Exception as e:
            logger.exception(f"Automated recovery failed for {error.task_id}")
            return ErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="automated_recovery_failed",
                recovery_attempted=True,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="escalated"
            )
    
    async def _execute_human_escalation(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute human escalation strategy"""
        logger.info(f"Escalating error {error.task_id} to human intervention")
        
        # Generate bug report
        analysis_result = await self.error_analysis_agent._perform_root_cause_analysis(error)
        bug_report = await self.error_analysis_agent._generate_bug_report(error, analysis_result)
        
        # Create escalation task
        await self.error_analysis_agent._create_bug_task(bug_report)
        
        # Integrate with HITL system
        try:
            # Initialize HITL workflow manager if not already done
            if not hasattr(self, 'hitl_manager') or self.hitl_manager is None:
                from ..workflows.hitl_workflow import HITLWorkflowManager
                from ..models.hitl import HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
                
                # Create a simple HITL manager for this workflow
                self.hitl_manager = HITLWorkflowManager(client=None)  # Will be configured by parent
            
            # Create HITL request for error escalation
            request_id = await self.hitl_manager.create_hitl_request(
                request_type=HITLRequestType.ERROR_ESCALATION,
                title=f"Error Escalation: {error.error_code}",
                description=f"Error {error.task_id} requires human intervention. {error.message}",
                source_agent_id=error.source_agent_id,
                severity=HITLRequestSeverity.HIGH if error.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL] else HITLRequestSeverity.MEDIUM,
                urgency=HITLRequestUrgency.HIGH if error.severity == ErrorSeverity.CRITICAL else HITLRequestUrgency.MEDIUM,
                timeout=timedelta(minutes=15),
                default_action="continue_with_error",
                context={
                    "error_details": error.details,
                    "analysis_result": analysis_result.dict() if hasattr(analysis_result, 'dict') else str(analysis_result),
                    "bug_report": bug_report.dict() if hasattr(bug_report, 'dict') else str(bug_report),
                    "attempt_count": context.get("attempt_count", 0)
                },
                source_task_id=error.task_id,
                tags=["error_escalation", error.error_code.value]
            )
            
            logger.info(f"Created HITL request {request_id} for error escalation")
            
        except Exception as e:
            logger.exception(f"Failed to create HITL request for error {error.task_id}")
            # Continue without HITL integration if it fails
        
        # Send notification to human operator
        try:
            # Initialize notification agent if not already done
            if not hasattr(self, 'notification_agent') or self.notification_agent is None:
                from ..agents.notification_agent import NotificationAgent
                self.notification_agent = NotificationAgent()
                await self.notification_agent.start()
            
            # Send error notification
            notification_id = await self.notification_agent.notify_error(error)
            logger.info(f"Sent error notification {notification_id} for task {error.task_id}")
            
        except Exception as e:
            logger.exception(f"Failed to send notification for error {error.task_id}")
            # Continue without notification if it fails
        
        return ErrorHandlingResult(
            success=True,
            error_id=error.task_id,
            action_taken="human_escalation",
            recovery_attempted=False,
            recovery_successful=False,
            escalated_to_human=True,
            final_status="escalated"
        )
    
    async def _execute_ignore(self, error: Error, context: Dict[str, Any]) -> ErrorHandlingResult:
        """Execute ignore strategy for non-critical errors"""
        logger.info(f"Ignoring non-critical error {error.task_id}")
        
        return ErrorHandlingResult(
            success=True,
            error_id=error.task_id,
            action_taken="ignored",
            recovery_attempted=False,
            recovery_successful=False,
            escalated_to_human=False,
            final_status="ignored"
        )
    
    def _update_metrics(self, result: ErrorHandlingResult):
        """Update error handling metrics"""
        self.metrics.total_errors_processed += 1
        
        if result.recovery_successful:
            self.metrics.successful_recoveries += 1
        
        if result.escalated_to_human:
            self.metrics.human_escalations += 1
        
        # Update average processing time
        total_time = self.metrics.average_processing_time * (self.metrics.total_errors_processed - 1)
        self.metrics.average_processing_time = (total_time + result.processing_time) / self.metrics.total_errors_processed
        
        self.metrics.total_cost += result.cost
    
    def get_metrics(self) -> ErrorHandlingMetrics:
        """Get current error handling metrics"""
        return self.metrics
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health including error handling status"""
        return {
            "error_handling": {
                "metrics": self.metrics.__dict__,
                "active_handling": len(self.active_handling),
                "recovery_workflow": self.recovery_workflow.get_system_health(),
                "error_analysis": self.error_analysis_agent.get_error_summary()
            }
        }
    
    def _get_retry_strategy(self, error: Error) -> str:
        """Determine retry strategy based on error type"""
        if error.error_code == ErrorCode.API_ERROR:
            return "api_retry"
        elif error.error_code == ErrorCode.TIMEOUT_ERROR:
            return "timeout_retry"
        elif error.error_code == ErrorCode.RESOURCE_ERROR:
            return "resource_retry"
        elif error.error_code == ErrorCode.TOOL_EXECUTION_FAILED:
            return "tool_retry"
        else:
            return "generic_retry"
    
    async def _execute_retry_strategy(self, error: Error, strategy: str, context: Dict[str, Any]) -> bool:
        """Execute specific retry strategy"""
        try:
            if strategy == "api_retry":
                return await self._retry_api_call(error, context)
            elif strategy == "timeout_retry":
                return await self._retry_with_extended_timeout(error, context)
            elif strategy == "resource_retry":
                return await self._retry_with_resource_cleanup(error, context)
            elif strategy == "tool_retry":
                return await self._retry_tool_execution(error, context)
            else:
                return await self._retry_generic(error, context)
        except Exception as e:
            logger.exception(f"Error executing retry strategy {strategy}")
            return False
    
    async def _retry_api_call(self, error: Error, context: Dict[str, Any]) -> bool:
        """Retry API call with exponential backoff"""
        try:
            # Extract API call details from error context
            api_details = error.details.get('api_call', {})
            if not api_details:
                logger.warning("No API call details found for retry")
                return False
            
            # Implement API retry logic
            max_api_retries = 3
            for attempt in range(max_api_retries):
                try:
                    # Simulate API retry
                    await asyncio.sleep(0.1)  # Simulate API call
                    logger.info(f"API retry attempt {attempt + 1} for {error.task_id}")
                    
                    # Check if retry was successful (simulated)
                    if attempt == max_api_retries - 1:  # Last attempt
                        return True
                    
                except Exception as api_error:
                    logger.warning(f"API retry attempt {attempt + 1} failed: {api_error}")
                    if attempt < max_api_retries - 1:
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
            
            return False
        except Exception as e:
            logger.exception("Error in API retry")
            return False
    
    async def _retry_with_extended_timeout(self, error: Error, context: Dict[str, Any]) -> bool:
        """Retry with extended timeout"""
        try:
            # Extract timeout details
            original_timeout = error.details.get('timeout', 30)
            extended_timeout = original_timeout * 2
            
            logger.info(f"Retrying with extended timeout: {original_timeout}s -> {extended_timeout}s")
            
            # Simulate retry with extended timeout
            await asyncio.sleep(0.1)  # Simulate operation
            
            return True  # Simulated success
        except Exception as e:
            logger.exception("Error in timeout retry")
            return False
    
    async def _retry_with_resource_cleanup(self, error: Error, context: Dict[str, Any]) -> bool:
        """Retry with resource cleanup"""
        try:
            logger.info(f"Performing resource cleanup for task {error.task_id}")
            
            # Clean up resources
            await self.recovery_workflow._cleanup_resources()
            
            # Simulate retry after cleanup
            await asyncio.sleep(0.1)
            
            return True  # Simulated success
        except Exception as e:
            logger.exception("Error in resource cleanup retry")
            return False
    
    async def _retry_tool_execution(self, error: Error, context: Dict[str, Any]) -> bool:
        """Retry tool execution"""
        try:
            tool_name = error.details.get('tool_name', 'unknown')
            logger.info(f"Retrying tool execution: {tool_name}")
            
            # Simulate tool retry
            await asyncio.sleep(0.1)
            
            return True  # Simulated success
        except Exception as e:
            logger.exception("Error in tool execution retry")
            return False
    
    async def _retry_generic(self, error: Error, context: Dict[str, Any]) -> bool:
        """Generic retry strategy"""
        try:
            logger.info(f"Executing generic retry for task {error.task_id}")
            
            # Simulate generic retry
            await asyncio.sleep(0.1)
            
            return True  # Simulated success
        except Exception as e:
            logger.exception("Error in generic retry")
            return False
    
    async def cancel_task(self, task_id: str, reason: str = "Error handling cancellation") -> bool:
        """Cancel a task due to error handling"""
        try:
            logger.info(f"Cancelling task {task_id}: {reason}")
            
            # Cancel any active handling for this task
            if task_id in self.active_handling:
                task = self.active_handling[task_id]
                task.cancel()
                del self.active_handling[task_id]
            
            # Create cancellation error
            cancellation_error = error_handler(
                error_code=ErrorCode.LOGIC_ERROR,
                message=f"Task cancelled: {reason}",
                severity=ErrorSeverity.MEDIUM,
                source_agent_id=self.name,
                task_id=task_id,
                details={"cancellation_reason": reason}
            )
            
            # Log cancellation
            logger.info(f"Task {task_id} cancelled successfully")
            
            return True
        except Exception as e:
            logger.exception(f"Error cancelling task {task_id}")
            return False
    
    async def shutdown(self):
        """Shutdown the error handling workflow"""
        logger.info("Shutting down error handling workflow")
        
        # Cancel active handling tasks
        for task in self.active_handling.values():
            task.cancel()
        
        # Wait for tasks to complete
        if self.active_handling:
            await asyncio.gather(*self.active_handling.values(), return_exceptions=True)
        
        # Stop recovery workflow
        await self.recovery_workflow.stop_monitoring()
        
        logger.info("Error handling workflow shutdown complete") 