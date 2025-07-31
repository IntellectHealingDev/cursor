"""
Enhanced Error Handling Workflow for Phase 7.5.

This workflow integrates all error handling components with cost optimization,
notification system, and complete HITL integration for comprehensive error management.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..agents.error_analysis import ErrorAnalysisAgent
from ..agents.cost_monitoring import CostMonitoringAgent, CostThreshold, CostAlert
from ..agents.notification_agent import NotificationAgent, NotificationEvent
from ..workflows.recovery_workflow import RecoveryWorkflow, CircuitBreaker
from ..workflows.hitl_workflow import HITLWorkflowManager
from ..utils.error_handling import (
    Error, ErrorSeverity, ErrorCode, error_handler,
    should_retry, get_retry_delay, is_transient_error, should_escalate_to_human
)
from ..models.task import Task, TaskStatus, CostMetrics


@dataclass
class EnhancedErrorHandlingResult:
    """Enhanced result of error handling process"""
    success: bool
    error_id: str
    action_taken: str
    recovery_attempted: bool
    recovery_successful: bool
    escalated_to_human: bool
    final_status: str
    processing_time: float
    cost: float = 0.0
    notifications_sent: List[str] = None
    cost_alerts_triggered: List[str] = None
    resource_scaling_performed: bool = False


@dataclass
class EnhancedErrorHandlingMetrics:
    """Enhanced metrics for error handling performance"""
    total_errors_processed: int = 0
    successful_recoveries: int = 0
    human_escalations: int = 0
    average_processing_time: float = 0.0
    total_cost: float = 0.0
    circuit_breaker_trips: int = 0
    stalemate_detections: int = 0
    notifications_sent: int = 0
    cost_alerts_triggered: int = 0
    resource_scaling_events: int = 0
    task_cancellations: int = 0


class EnhancedErrorHandlingWorkflow(Orchestrator):
    """
    Enhanced Error Handling Workflow that coordinates all error handling
    components with cost optimization, notifications, and complete HITL integration.
    """
    
    def __init__(self):
        super().__init__(
            name="enhanced_error_handling_workflow",
            instruction="""You are an Enhanced Error Handling Workflow responsible for coordinating
            comprehensive error handling across the entire system with cost optimization and
            human notification. Your role is to:
            
            1. Coordinate error analysis and recovery efforts
            2. Monitor and optimize costs during error handling
            3. Send notifications to human operators for critical issues
            4. Manage circuit breakers and stalemate detection
            5. Implement intelligent retry strategies with cost awareness
            6. Scale resources dynamically based on error patterns
            7. Integrate with HITL for human intervention
            
            Always prioritize system stability, cost efficiency, and timely human notification.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        # Initialize components
        self.error_analysis_agent = ErrorAnalysisAgent()
        self.cost_monitoring_agent = CostMonitoringAgent()
        self.notification_agent = NotificationAgent()
        self.recovery_workflow = RecoveryWorkflow()
        self.hitl_manager: Optional[HITLWorkflowManager] = None
        
        # Enhanced metrics
        self.metrics = EnhancedErrorHandlingMetrics()
        self.active_handling: Dict[str, asyncio.Task] = {}
        self._monitoring_task: Optional[asyncio.Task] = None
        
        # Start monitoring systems
        asyncio.create_task(self._start_monitoring_systems())
    
    async def _start_monitoring_systems(self):
        """Start all monitoring systems"""
        try:
            # Start all agents
            await self.error_analysis_agent.start()
            await self.cost_monitoring_agent.start()
            await self.notification_agent.start()
            
            # Start recovery workflow monitoring
            await self.recovery_workflow.start_monitoring()
            
            logger.info("All enhanced error handling monitoring systems started")
        except Exception as e:
            logger.exception("Error starting enhanced monitoring systems")
    
    async def handle_error(self, error: Error, context: Dict[str, Any] = None) -> EnhancedErrorHandlingResult:
        """
        Handle a single error through the complete enhanced workflow.
        
        Args:
            error: The error to handle
            context: Additional context for error handling
            
        Returns:
            EnhancedErrorHandlingResult with complete handling information
        """
        try:
            start_time = datetime.utcnow()
            context = context or {}
            
            # Record error for cost monitoring
            await self._record_error_cost(error, context)
            
            # Process error through enhanced workflow
            result = await self._process_enhanced_error(error, context)
            
            # Calculate processing time
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            result.processing_time = processing_time
            
            # Update metrics
            self._update_enhanced_metrics(result)
            
            # Send notifications if needed
            await self._send_error_notifications(error, result)
            
            logger.info(f"Enhanced error handling completed for {error.task_id}: {result.final_status}")
            return result
            
        except Exception as e:
            logger.exception(f"Error in enhanced error handling for {error.task_id}")
            return EnhancedErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="error_handling_failed",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="handling_error",
                processing_time=0.0
            )
    
    async def _record_error_cost(self, error: Error, context: Dict[str, Any]) -> None:
        """Record error cost for monitoring"""
        try:
            # Create cost metrics for the error
            cost_metrics = CostMetrics(
                llm_tokens_used=context.get('llm_tokens', 0),
                estimated_cost_usd=context.get('estimated_cost', 0.0),
                execution_time_seconds=context.get('execution_time', 0.0),
                model_used=context.get('model_used', 'unknown')
            )
            
            # Record with cost monitoring agent
            await self.cost_monitoring_agent.record_cost(error.task_id, cost_metrics)
            
        except Exception as e:
            logger.exception("Error recording error cost")
    
    async def _process_enhanced_error(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Process error through enhanced workflow"""
        try:
            # Assess error with cost awareness
            assessment = await self._assess_error_with_cost(error, context)
            
            # Check circuit breakers
            circuit_status = await self._check_circuit_breakers(error)
            
            # Determine enhanced handling strategy
            strategy = await self._determine_enhanced_strategy(error, assessment, circuit_status)
            
            # Execute strategy with cost optimization
            result = await self._execute_enhanced_strategy(error, strategy, context)
            
            # Perform resource scaling if needed
            if result.recovery_attempted and not result.recovery_successful:
                scaling_performed = await self._perform_resource_scaling(error, context)
                result.resource_scaling_performed = scaling_performed
            
            return result
            
        except Exception as e:
            logger.exception(f"Error in enhanced error processing for {error.task_id}")
            raise
    
    async def _assess_error_with_cost(self, error: Error, context: Dict[str, Any]) -> Dict[str, Any]:
        """Assess error with cost considerations"""
        try:
            # Get cost information
            cost_summary = self.cost_monitoring_agent.get_cost_summary()
            task_costs = self.cost_monitoring_agent.total_costs.get(error.task_id, 0.0)
            
            # Get cost recommendations
            cost_recommendations = self.cost_monitoring_agent.get_recommendations(error.task_id)
            
            # Perform standard error assessment
            assessment = await self.error_analysis_agent._perform_root_cause_analysis(error)
            
            # Enhance with cost information
            assessment['cost_analysis'] = {
                'task_total_cost': task_costs,
                'daily_cost': cost_summary.get('daily_cost', 0.0),
                'cost_recommendations': cost_recommendations,
                'cost_thresholds_exceeded': len(self.cost_monitoring_agent.get_active_alerts())
            }
            
            return assessment
            
        except Exception as e:
            logger.exception("Error in cost-aware error assessment")
            return {'error': str(e)}
    
    async def _check_circuit_breakers(self, error: Error) -> Dict[str, Any]:
        """Check circuit breakers with enhanced monitoring"""
        try:
            circuit_name = self._get_circuit_breaker_name(error)
            circuit = self.recovery_workflow.get_circuit_breaker(circuit_name)
            
            if circuit:
                return {
                    'circuit_name': circuit_name,
                    'state': circuit.state.value,
                    'failure_count': circuit.failure_count,
                    'is_open': circuit.state.value == 'open'
                }
            else:
                return {
                    'circuit_name': circuit_name,
                    'state': 'unknown',
                    'failure_count': 0,
                    'is_open': False
                }
                
        except Exception as e:
            logger.exception("Error checking circuit breakers")
            return {'error': str(e)}
    
    def _get_circuit_breaker_name(self, error: Error) -> str:
        """Get circuit breaker name for error type"""
        if error.error_code == ErrorCode.API_ERROR:
            return "api_circuit"
        elif error.error_code == ErrorCode.TIMEOUT_ERROR:
            return "timeout_circuit"
        elif error.error_code == ErrorCode.RESOURCE_ERROR:
            return "resource_circuit"
        elif error.error_code == ErrorCode.TOOL_EXECUTION_FAILED:
            return "tool_circuit"
        else:
            return "general_circuit"
    
    async def _determine_enhanced_strategy(self, error: Error, assessment: Dict[str, Any], 
                                         circuit_status: Dict[str, Any]) -> Dict[str, Any]:
        """Determine enhanced handling strategy with cost optimization"""
        try:
            # Check if circuit breaker is open
            if circuit_status.get('is_open', False):
                return {
                    'strategy': 'circuit_breaker_open',
                    'action': 'wait_for_circuit_reset',
                    'escalate_to_human': True,
                    'cost_optimized': True
                }
            
            # Check cost thresholds
            cost_analysis = assessment.get('cost_analysis', {})
            if cost_analysis.get('cost_thresholds_exceeded', 0) > 0:
                return {
                    'strategy': 'cost_threshold_exceeded',
                    'action': 'escalate_to_human',
                    'escalate_to_human': True,
                    'cost_optimized': True
                }
            
            # Determine retry strategy with cost awareness
            if should_retry(error):
                # Check if retry would be cost-effective
                if self._is_retry_cost_effective(error, cost_analysis):
                    return {
                        'strategy': 'cost_aware_retry',
                        'action': 'retry_with_cost_monitoring',
                        'escalate_to_human': False,
                        'cost_optimized': True
                    }
                else:
                    return {
                        'strategy': 'cost_prohibitive_retry',
                        'action': 'escalate_to_human',
                        'escalate_to_human': True,
                        'cost_optimized': True
                    }
            
            # Check if human escalation is needed
            if should_escalate_to_human(error, assessment.get('attempt_count', 0)):
                return {
                    'strategy': 'human_escalation',
                    'action': 'escalate_to_human',
                    'escalate_to_human': True,
                    'cost_optimized': False
                }
            
            # Default to automated recovery
            return {
                'strategy': 'automated_recovery',
                'action': 'automated_recovery',
                'escalate_to_human': False,
                'cost_optimized': True
            }
            
        except Exception as e:
            logger.exception("Error determining enhanced strategy")
            return {
                'strategy': 'error',
                'action': 'escalate_to_human',
                'escalate_to_human': True,
                'cost_optimized': False
            }
    
    def _is_retry_cost_effective(self, error: Error, cost_analysis: Dict[str, Any]) -> bool:
        """Determine if retry would be cost-effective"""
        try:
            task_total_cost = cost_analysis.get('task_total_cost', 0.0)
            daily_cost = cost_analysis.get('daily_cost', 0.0)
            
            # Don't retry if task has already cost too much
            if task_total_cost > 10.0:  # $10 threshold
                return False
            
            # Don't retry if daily cost is high
            if daily_cost > 50.0:  # $50 daily threshold
                return False
            
            # Check if there are cost optimization recommendations
            recommendations = cost_analysis.get('cost_recommendations', [])
            if recommendations:
                # If there are recommendations, retry might be worth it
                return True
            
            # Default to allowing retry for transient errors
            return is_transient_error(error)
            
        except Exception as e:
            logger.exception("Error checking retry cost effectiveness")
            return False
    
    async def _execute_enhanced_strategy(self, error: Error, strategy: Dict[str, Any], 
                                       context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Execute enhanced strategy with cost optimization"""
        try:
            strategy_type = strategy.get('strategy', 'unknown')
            
            if strategy_type == 'circuit_breaker_open':
                return await self._handle_circuit_breaker_open(error, context)
            elif strategy_type == 'cost_threshold_exceeded':
                return await self._handle_cost_threshold_exceeded(error, context)
            elif strategy_type == 'cost_aware_retry':
                return await self._handle_cost_aware_retry(error, context)
            elif strategy_type == 'cost_prohibitive_retry':
                return await self._handle_cost_prohibitive_retry(error, context)
            elif strategy_type == 'human_escalation':
                return await self._handle_human_escalation(error, context)
            elif strategy_type == 'automated_recovery':
                return await self._handle_automated_recovery(error, context)
            else:
                return await self._handle_unknown_strategy(error, context)
                
        except Exception as e:
            logger.exception(f"Error executing enhanced strategy: {strategy_type}")
            return EnhancedErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="strategy_execution_failed",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="execution_error",
                processing_time=0.0
            )
    
    async def _handle_circuit_breaker_open(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle circuit breaker open scenario"""
        try:
            logger.info(f"Circuit breaker open for {error.task_id}, waiting for reset")
            
            # Wait for circuit breaker to reset
            await asyncio.sleep(5)  # Simulate wait
            
            # Check if circuit breaker has reset
            circuit_status = await self._check_circuit_breakers(error)
            if not circuit_status.get('is_open', False):
                # Circuit breaker reset, try again
                return await self._handle_cost_aware_retry(error, context)
            else:
                # Still open, escalate to human
                return await self._handle_human_escalation(error, context)
                
        except Exception as e:
            logger.exception("Error handling circuit breaker open")
            return await self._handle_human_escalation(error, context)
    
    async def _handle_cost_threshold_exceeded(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle cost threshold exceeded scenario"""
        try:
            logger.info(f"Cost threshold exceeded for {error.task_id}, escalating to human")
            
            # Get cost alerts
            cost_alerts = self.cost_monitoring_agent.get_active_alerts()
            
            # Send cost overrun notification
            notification_id = await self.notification_agent.notify_cost_overrun(
                threshold_name="cost_threshold",
                current_cost=context.get('current_cost', 0.0),
                threshold_cost=context.get('threshold_cost', 0.0),
                task_id=error.task_id,
                recommendations=context.get('cost_recommendations', [])
            )
            
            return EnhancedErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="cost_threshold_escalation",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="cost_escalated",
                processing_time=0.0,
                notifications_sent=[notification_id],
                cost_alerts_triggered=[alert.id for alert in cost_alerts]
            )
            
        except Exception as e:
            logger.exception("Error handling cost threshold exceeded")
            return await self._handle_human_escalation(error, context)
    
    async def _handle_cost_aware_retry(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle cost-aware retry"""
        try:
            logger.info(f"Executing cost-aware retry for {error.task_id}")
            
            # Monitor cost during retry
            start_cost = context.get('current_cost', 0.0)
            
            # Execute retry with cost monitoring
            retry_success = await self._execute_cost_monitored_retry(error, context)
            
            # Calculate cost impact
            end_cost = context.get('current_cost', 0.0)
            cost_increase = end_cost - start_cost
            
            if retry_success:
                logger.info(f"Cost-aware retry successful for {error.task_id}, cost increase: ${cost_increase:.2f}")
                return EnhancedErrorHandlingResult(
                    success=True,
                    error_id=error.task_id,
                    action_taken="cost_aware_retry",
                    recovery_attempted=True,
                    recovery_successful=True,
                    escalated_to_human=False,
                    final_status="retry_successful",
                    processing_time=0.0,
                    cost=cost_increase
                )
            else:
                logger.warning(f"Cost-aware retry failed for {error.task_id}, cost increase: ${cost_increase:.2f}")
                return EnhancedErrorHandlingResult(
                    success=False,
                    error_id=error.task_id,
                    action_taken="cost_aware_retry",
                    recovery_attempted=True,
                    recovery_successful=False,
                    escalated_to_human=True,
                    final_status="retry_failed",
                    processing_time=0.0,
                    cost=cost_increase
                )
                
        except Exception as e:
            logger.exception("Error in cost-aware retry")
            return await self._handle_human_escalation(error, context)
    
    async def _execute_cost_monitored_retry(self, error: Error, context: Dict[str, Any]) -> bool:
        """Execute retry with cost monitoring"""
        try:
            # Get retry configuration
            max_retries = context.get('max_retries', 3)
            current_attempt = context.get('attempt_count', 0) + 1
            
            if current_attempt > max_retries:
                return False
            
            # Calculate retry delay with cost consideration
            retry_delay = get_retry_delay(error, current_attempt)
            
            # Check if retry would exceed cost limits
            current_cost = context.get('current_cost', 0.0)
            estimated_retry_cost = context.get('estimated_retry_cost', 1.0)
            
            if current_cost + estimated_retry_cost > 10.0:  # $10 limit
                logger.warning(f"Retry would exceed cost limit for {error.task_id}")
                return False
            
            # Execute retry
            await asyncio.sleep(retry_delay)
            
            # Simulate retry success/failure
            return current_attempt == max_retries  # Simulate success on last attempt
            
        except Exception as e:
            logger.exception("Error in cost monitored retry")
            return False
    
    async def _handle_cost_prohibitive_retry(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle cost-prohibitive retry scenario"""
        try:
            logger.info(f"Retry cost-prohibitive for {error.task_id}, escalating to human")
            
            # Send notification about cost-prohibitive retry
            notification_id = await self.notification_agent.send_notification(
                event_type="cost_prohibitive_retry",
                title=f"Cost-Prohibitive Retry: {error.task_id}",
                message=f"Retry would exceed cost limits for task {error.task_id}",
                severity="high",
                context={
                    "current_cost": context.get('current_cost', 0.0),
                    "estimated_retry_cost": context.get('estimated_retry_cost', 0.0),
                    "cost_limit": 10.0
                },
                task_id=error.task_id
            )
            
            return EnhancedErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="cost_prohibitive_escalation",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="cost_prohibitive",
                processing_time=0.0,
                notifications_sent=[notification_id]
            )
            
        except Exception as e:
            logger.exception("Error handling cost-prohibitive retry")
            return await self._handle_human_escalation(error, context)
    
    async def _handle_human_escalation(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle human escalation with enhanced notification"""
        try:
            logger.info(f"Escalating error {error.task_id} to human intervention")
            
            # Send error notification
            notification_id = await self.notification_agent.notify_error(error)
            
            # Create HITL request if manager is available
            hitl_request_id = None
            if self.hitl_manager:
                try:
                    hitl_request_id = await self.hitl_manager.create_hitl_request(
                        request_type="emergency",
                        title=f"Error Escalation: {error.error_code}",
                        description=f"Error {error.error_code} requires human intervention: {error.message}",
                        source_agent_id=self.name,
                        severity="high",
                        urgency="high",
                        timeout=timedelta(minutes=10),
                        default_action="acknowledge",
                        context={
                            "error_details": error.details,
                            "task_id": error.task_id,
                            "cost_analysis": context.get('cost_analysis', {})
                        },
                        source_task_id=error.task_id,
                        tags=["error", "escalation", error.severity]
                    )
                except Exception as hitl_error:
                    logger.warning(f"Failed to create HITL request: {hitl_error}")
            
            return EnhancedErrorHandlingResult(
                success=True,
                error_id=error.task_id,
                action_taken="human_escalation",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=True,
                final_status="escalated",
                processing_time=0.0,
                notifications_sent=[notification_id] if notification_id else []
            )
            
        except Exception as e:
            logger.exception("Error in human escalation")
            return EnhancedErrorHandlingResult(
                success=False,
                error_id=error.task_id,
                action_taken="escalation_failed",
                recovery_attempted=False,
                recovery_successful=False,
                escalated_to_human=False,
                final_status="escalation_error",
                processing_time=0.0
            )
    
    async def _handle_automated_recovery(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle automated recovery with cost monitoring"""
        try:
            logger.info(f"Executing automated recovery for {error.task_id}")
            
            # Perform automated recovery
            recovery_success = await self.error_analysis_agent._attempt_recovery(error, context)
            
            if recovery_success:
                logger.info(f"Automated recovery successful for {error.task_id}")
                return EnhancedErrorHandlingResult(
                    success=True,
                    error_id=error.task_id,
                    action_taken="automated_recovery",
                    recovery_attempted=True,
                    recovery_successful=True,
                    escalated_to_human=False,
                    final_status="recovered",
                    processing_time=0.0
                )
            else:
                logger.warning(f"Automated recovery failed for {error.task_id}")
                return await self._handle_human_escalation(error, context)
                
        except Exception as e:
            logger.exception("Error in automated recovery")
            return await self._handle_human_escalation(error, context)
    
    async def _handle_unknown_strategy(self, error: Error, context: Dict[str, Any]) -> EnhancedErrorHandlingResult:
        """Handle unknown strategy"""
        logger.warning(f"Unknown strategy for {error.task_id}, escalating to human")
        return await self._handle_human_escalation(error, context)
    
    async def _perform_resource_scaling(self, error: Error, context: Dict[str, Any]) -> bool:
        """Perform resource scaling based on error patterns"""
        try:
            logger.info(f"Performing resource scaling for {error.task_id}")
            
            # Check if scaling is needed based on error type
            if error.error_code == ErrorCode.RESOURCE_ERROR:
                # Perform resource scaling
                scaling_success = await self.recovery_workflow._scale_resources()
                
                if scaling_success:
                    logger.info(f"Resource scaling successful for {error.task_id}")
                    return True
                else:
                    logger.warning(f"Resource scaling failed for {error.task_id}")
                    return False
            
            return False
            
        except Exception as e:
            logger.exception("Error in resource scaling")
            return False
    
    async def _send_error_notifications(self, error: Error, result: EnhancedErrorHandlingResult) -> None:
        """Send error notifications based on result"""
        try:
            notifications_sent = []
            
            # Send notification for critical errors
            if error.severity == ErrorSeverity.CRITICAL:
                notification_id = await self.notification_agent.notify_error(error)
                notifications_sent.append(notification_id)
            
            # Send notification for human escalations
            if result.escalated_to_human:
                notification_id = await self.notification_agent.send_notification(
                    event_type="human_escalation",
                    title=f"Human Escalation: {error.task_id}",
                    message=f"Error {error.error_code} escalated to human intervention",
                    severity="high",
                    context={
                        "action_taken": result.action_taken,
                        "final_status": result.final_status
                    },
                    task_id=error.task_id
                )
                notifications_sent.append(notification_id)
            
            # Update result with notifications
            result.notifications_sent = notifications_sent
            
        except Exception as e:
            logger.exception("Error sending error notifications")
    
    def _update_enhanced_metrics(self, result: EnhancedErrorHandlingResult):
        """Update enhanced error handling metrics"""
        self.metrics.total_errors_processed += 1
        
        if result.recovery_successful:
            self.metrics.successful_recoveries += 1
        
        if result.escalated_to_human:
            self.metrics.human_escalations += 1
        
        if result.notifications_sent:
            self.metrics.notifications_sent += len(result.notifications_sent)
        
        if result.cost_alerts_triggered:
            self.metrics.cost_alerts_triggered += len(result.cost_alerts_triggered)
        
        if result.resource_scaling_performed:
            self.metrics.resource_scaling_events += 1
        
        # Update average processing time
        total_time = self.metrics.average_processing_time * (self.metrics.total_errors_processed - 1)
        self.metrics.average_processing_time = (total_time + result.processing_time) / self.metrics.total_errors_processed
        
        self.metrics.total_cost += result.cost
    
    async def cancel_task(self, task_id: str, reason: str = "Enhanced error handling cancellation") -> bool:
        """Cancel a task with enhanced error handling"""
        try:
            logger.info(f"Cancelling task {task_id}: {reason}")
            
            # Cancel any active handling for this task
            if task_id in self.active_handling:
                task = self.active_handling[task_id]
                task.cancel()
                del self.active_handling[task_id]
            
            # Send cancellation notification
            notification_id = await self.notification_agent.send_notification(
                event_type="task_cancellation",
                title=f"Task Cancelled: {task_id}",
                message=f"Task {task_id} cancelled: {reason}",
                severity="medium",
                context={"cancellation_reason": reason},
                task_id=task_id
            )
            
            # Update metrics
            self.metrics.task_cancellations += 1
            
            logger.info(f"Task {task_id} cancelled successfully")
            return True
            
        except Exception as e:
            logger.exception(f"Error cancelling task {task_id}")
            return False
    
    def get_enhanced_metrics(self) -> EnhancedErrorHandlingMetrics:
        """Get enhanced error handling metrics"""
        return self.metrics
    
    def get_enhanced_system_health(self) -> Dict[str, Any]:
        """Get enhanced system health including all components"""
        return {
            "enhanced_error_handling": {
                "metrics": self.metrics.__dict__,
                "active_handling": len(self.active_handling),
                "cost_monitoring": self.cost_monitoring_agent.get_cost_summary(),
                "notification_summary": self.notification_agent.get_notification_summary(),
                "recovery_workflow": self.recovery_workflow.get_system_health(),
                "error_analysis": self.error_analysis_agent.get_error_summary()
            }
        }
    
    async def shutdown(self):
        """Shutdown the enhanced error handling workflow"""
        try:
            logger.info("Shutting down enhanced error handling workflow")
            
            # Cancel active handling tasks
            for task in self.active_handling.values():
                task.cancel()
            
            # Wait for tasks to complete
            if self.active_handling:
                await asyncio.gather(*self.active_handling.values(), return_exceptions=True)
            
            # Stop all agents
            await self.error_analysis_agent.stop()
            await self.cost_monitoring_agent.stop()
            await self.notification_agent.stop()
            
            # Stop recovery workflow
            await self.recovery_workflow.stop_monitoring()
            
            logger.info("Enhanced error handling workflow shutdown complete")
            
        except Exception as e:
            logger.exception("Error during enhanced error handling workflow shutdown") 