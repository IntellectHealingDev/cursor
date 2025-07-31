"""
Automated Recovery Workflow implementation.

This workflow implements circuit breakers, stalemate detection, and automated
recovery mechanisms for the Orchestrator AI system.
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import asyncio
from loguru import logger

from mcp_agent.workflows.orchestrator.orchestrator import Orchestrator
from mcp_agent.workflows.llm.augmented_llm_anthropic import AnthropicAugmentedLLM
from ..agents.error_analysis import ErrorAnalysisAgent
from ..utils.error_handling import Error, ErrorSeverity, ErrorCode, error_handler

class CircuitState(str, Enum):
    """Circuit breaker states"""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"      # Circuit is open, requests are blocked
    HALF_OPEN = "half_open"  # Testing if service is recovered

@dataclass
class CircuitBreakerConfig:
    """Configuration for a circuit breaker"""
    failure_threshold: int = 5
    recovery_timeout: int = 60  # seconds
    expected_exception: type = Exception
    name: str = "default"

@dataclass
class StalemateConfig:
    """Configuration for stalemate detection"""
    max_retries: int = 3
    max_duration: int = 300  # seconds
    max_cost: float = 100.0  # LLM token cost
    detection_interval: int = 30  # seconds

@dataclass
class RecoveryAction:
    """A recovery action to be executed"""
    name: str
    description: str
    action: Callable
    priority: int = 1
    timeout: int = 30
    retry_count: int = 0
    max_retries: int = 3

@dataclass
class RecoveryResult:
    """Result of a recovery action"""
    success: bool
    action_name: str
    error_message: Optional[str] = None
    recovery_time: float = 0.0
    cost: float = 0.0

class CircuitBreaker:
    """Circuit breaker implementation for fault tolerance"""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time = None
        self._lock = asyncio.Lock()
    
    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute a function with circuit breaker protection"""
        async with self._lock:
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self.state = CircuitState.HALF_OPEN
                    logger.info(f"Circuit {self.config.name} transitioning to HALF_OPEN")
                else:
                    raise Exception(f"Circuit {self.config.name} is OPEN")
            
            try:
                result = await func(*args, **kwargs)
                self._on_success()
                return result
            except Exception as e:
                self._on_failure(e)
                raise
    
    def _on_success(self):
        """Handle successful execution"""
        self.failure_count = 0
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            logger.info(f"Circuit {self.config.name} reset to CLOSED")
    
    def _on_failure(self, exception: Exception):
        """Handle failed execution"""
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitState.OPEN
            logger.warning(f"Circuit {self.config.name} opened after {self.failure_count} failures")
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset"""
        if not self.last_failure_time:
            return True
        
        time_since_failure = datetime.utcnow() - self.last_failure_time
        return time_since_failure.total_seconds() >= self.config.recovery_timeout

class RecoveryWorkflow(Orchestrator):
    """
    Automated Recovery Workflow that manages circuit breakers, stalemate detection,
    and recovery mechanisms.
    """
    
    def __init__(self):
        super().__init__(
            name="recovery_workflow",
            instruction="""You are a Recovery Workflow responsible for managing system resilience.
            Your role is to:
            
            1. Monitor system health and detect failures
            2. Implement circuit breakers to prevent cascading failures
            3. Detect stalemate conditions and break infinite loops
            4. Execute automated recovery actions
            5. Escalate to human intervention when needed
            
            Always prioritize system stability and prevent resource exhaustion.""",
            server_names=["zen", "dockashell", "github"],
            llm_factory=AnthropicAugmentedLLM
        )
        
        self.error_analysis_agent = ErrorAnalysisAgent()
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.stalemate_config = StalemateConfig()
        self.recovery_actions: List[RecoveryAction] = []
        self.task_metrics: Dict[str, Dict[str, Any]] = {}
        self._monitoring_task: Optional[asyncio.Task] = None
        
        # Initialize default circuit breakers
        self._initialize_default_circuit_breakers()
        self._initialize_recovery_actions()
    
    def _initialize_default_circuit_breakers(self):
        """Initialize default circuit breakers for common failure points"""
        default_configs = [
            CircuitBreakerConfig(
                name="llm_api",
                failure_threshold=3,
                recovery_timeout=120,
                expected_exception=Exception
            ),
            CircuitBreakerConfig(
                name="dockashell",
                failure_threshold=5,
                recovery_timeout=60,
                expected_exception=Exception
            ),
            CircuitBreakerConfig(
                name="github_api",
                failure_threshold=3,
                recovery_timeout=180,
                expected_exception=Exception
            ),
            CircuitBreakerConfig(
                name="zen_tools",
                failure_threshold=2,
                recovery_timeout=90,
                expected_exception=Exception
            )
        ]
        
        for config in default_configs:
            self.circuit_breakers[config.name] = CircuitBreaker(config)
    
    def _initialize_recovery_actions(self):
        """Initialize default recovery actions"""
        self.recovery_actions = [
            RecoveryAction(
                name="restart_container",
                description="Restart a Docker container",
                action=self._restart_container,
                priority=1,
                timeout=60
            ),
            RecoveryAction(
                name="cleanup_resources",
                description="Clean up system resources",
                action=self._cleanup_resources,
                priority=2,
                timeout=30
            ),
            RecoveryAction(
                name="reset_circuit_breaker",
                description="Reset a circuit breaker",
                action=self._reset_circuit_breaker,
                priority=3,
                timeout=10
            ),
            RecoveryAction(
                name="scale_resources",
                description="Scale system resources",
                action=self._scale_resources,
                priority=4,
                timeout=120
            )
        ]
    
    async def start_monitoring(self):
        """Start the recovery monitoring system"""
        if self._monitoring_task and not self._monitoring_task.done():
            logger.warning("Recovery monitoring already running")
            return
        
        self._monitoring_task = asyncio.create_task(self._monitor_system())
        logger.info("Recovery monitoring started")
    
    async def stop_monitoring(self):
        """Stop the recovery monitoring system"""
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
            logger.info("Recovery monitoring stopped")
    
    async def _monitor_system(self):
        """Main monitoring loop"""
        while True:
            try:
                # Check for stalemate conditions
                await self._check_stalemates()
                
                # Check circuit breaker health
                await self._check_circuit_breakers()
                
                # Execute recovery actions if needed
                await self._execute_recovery_actions()
                
                # Update metrics
                await self._update_metrics()
                
            except Exception as e:
                logger.exception("Error in recovery monitoring")
            
            await asyncio.sleep(self.stalemate_config.detection_interval)
    
    async def _check_stalemates(self):
        """Check for stalemate conditions in running tasks"""
        current_time = datetime.utcnow()
        
        for task_id, metrics in self.task_metrics.items():
            # Check duration stalemate
            if metrics.get("start_time"):
                duration = (current_time - metrics["start_time"]).total_seconds()
                if duration > self.stalemate_config.max_duration:
                    await self._handle_stalemate(task_id, "duration", duration)
            
            # Check retry stalemate
            retry_count = metrics.get("retry_count", 0)
            if retry_count > self.stalemate_config.max_retries:
                await self._handle_stalemate(task_id, "retries", retry_count)
            
            # Check cost stalemate
            cost = metrics.get("total_cost", 0.0)
            if cost > self.stalemate_config.max_cost:
                await self._handle_stalemate(task_id, "cost", cost)
    
    async def _handle_stalemate(self, task_id: str, stalemate_type: str, value: Any):
        """Handle a detected stalemate condition"""
        logger.warning(f"Stalemate detected for task {task_id}: {stalemate_type} = {value}")
        
        # Create recovery action
        recovery_action = RecoveryAction(
            name=f"break_stalemate_{stalemate_type}",
            description=f"Break stalemate caused by {stalemate_type}",
            action=self._break_stalemate,
            priority=1,
            timeout=60
        )
        
        # Execute recovery
        result = await self._execute_recovery_action(recovery_action, task_id=task_id, stalemate_type=stalemate_type)
        
        if not result.success:
            # Escalate to human intervention
            await self._escalate_to_human(task_id, stalemate_type, value, result.error_message)
    
    async def _break_stalemate(self, task_id: str, stalemate_type: str) -> bool:
        """Break a stalemate condition"""
        logger.info(f"Attempting to break stalemate for task {task_id}")
        
        try:
            if stalemate_type == "duration":
                # Cancel long-running task
                return await self._cancel_task(task_id)
            elif stalemate_type == "retries":
                # Reset retry count and try different approach
                return await self._reset_task_retries(task_id)
            elif stalemate_type == "cost":
                # Switch to cheaper model or approach
                return await self._switch_to_cheaper_approach(task_id)
            else:
                logger.warning(f"Unknown stalemate type: {stalemate_type}")
                return False
        except Exception as e:
            logger.exception(f"Error breaking stalemate for task {task_id}")
            return False
    
    async def _cancel_task(self, task_id: str) -> bool:
        """Cancel a long-running task"""
        try:
            logger.info(f"Cancelling task: {task_id}")
            
            # Update task metrics to mark as cancelled
            if task_id in self.task_metrics:
                self.task_metrics[task_id]["status"] = "cancelled"
                self.task_metrics[task_id]["cancelled_at"] = datetime.utcnow()
            
            # Try to stop any running containers for this task
            try:
                # This would integrate with DockaShell to stop containers
                # For now, we'll simulate the container stopping
                await asyncio.sleep(0.1)  # Simulate container stop
                logger.info(f"Stopped containers for task: {task_id}")
            except Exception as e:
                logger.warning(f"Failed to stop containers for task {task_id}: {e}")
            
            # Clean up any temporary resources
            try:
                await self._cleanup_resources()
                logger.info(f"Cleaned up resources for task: {task_id}")
            except Exception as e:
                logger.warning(f"Failed to cleanup resources for task {task_id}: {e}")
            
            # Send notification about task cancellation
            try:
                from ..agents.notification_agent import NotificationAgent
                notification_agent = NotificationAgent()
                await notification_agent.start()
                
                await notification_agent.send_notification(
                    event_type="task_cancelled",
                    title=f"Task Cancelled: {task_id}",
                    message=f"Task {task_id} has been cancelled due to stalemate or error condition.",
                    severity="medium",
                    context={"task_id": task_id, "cancelled_at": datetime.utcnow().isoformat()},
                    task_id=task_id
                )
                
                await notification_agent.stop()
                logger.info(f"Sent cancellation notification for task: {task_id}")
                
            except Exception as e:
                logger.warning(f"Failed to send cancellation notification for task {task_id}: {e}")
            
            return True
            
        except Exception as e:
            logger.exception(f"Error cancelling task {task_id}")
            return False
    
    async def _reset_task_retries(self, task_id: str) -> bool:
        """Reset retry count for a task"""
        if task_id in self.task_metrics:
            self.task_metrics[task_id]["retry_count"] = 0
            logger.info(f"Reset retry count for task: {task_id}")
        return True
    
    async def _switch_to_cheaper_approach(self, task_id: str) -> bool:
        """Switch to a cheaper approach for a task"""
        try:
            logger.info(f"Switching to cheaper approach for task: {task_id}")
            
            # Get current task metrics
            task_metrics = self.task_metrics.get(task_id, {})
            current_cost = task_metrics.get("total_cost", 0.0)
            
            # Analyze cost patterns and get recommendations
            try:
                from ..agents.cost_monitoring import CostMonitoringAgent
                cost_agent = CostMonitoringAgent()
                await cost_agent.start()
                
                # Get cost optimization recommendations
                recommendations = await cost_agent._get_cost_recommendations(task_id)
                
                if recommendations:
                    # Apply the first (best) recommendation
                    best_recommendation = recommendations[0]
                    recommendation_type = best_recommendation.get("type", "unknown")
                    
                    logger.info(f"Applying cost optimization: {recommendation_type} for task {task_id}")
                    
                    # Apply the recommendation based on type
                    if recommendation_type == "model_switch":
                        # Switch to a cheaper model
                        new_model = best_recommendation.get("new_model", "gpt-3.5-turbo")
                        task_metrics["model_used"] = new_model
                        logger.info(f"Switched to cheaper model {new_model} for task {task_id}")
                        
                    elif recommendation_type == "task_simplification":
                        # Simplify the task
                        task_metrics["simplified"] = True
                        task_metrics["simplification_applied"] = best_recommendation.get("description", "Task simplified")
                        logger.info(f"Applied task simplification for task {task_id}")
                        
                    elif recommendation_type == "caching":
                        # Enable caching
                        task_metrics["caching_enabled"] = True
                        logger.info(f"Enabled caching for task {task_id}")
                        
                    # Update task metrics
                    self.task_metrics[task_id] = task_metrics
                    
                    # Send notification about cost optimization
                    try:
                        from ..agents.notification_agent import NotificationAgent
                        notification_agent = NotificationAgent()
                        await notification_agent.start()
                        
                        await notification_agent.send_notification(
                            event_type="cost_optimization",
                            title=f"Cost Optimization Applied: {task_id}",
                            message=f"Applied {recommendation_type} optimization for task {task_id}. Estimated savings: ${best_recommendation.get('estimated_savings', 0.0):.4f}",
                            severity="low",
                            context={
                                "task_id": task_id,
                                "optimization_type": recommendation_type,
                                "estimated_savings": best_recommendation.get("estimated_savings", 0.0),
                                "current_cost": current_cost
                            },
                            task_id=task_id
                        )
                        
                        await notification_agent.stop()
                        
                    except Exception as e:
                        logger.warning(f"Failed to send cost optimization notification: {e}")
                    
                    await cost_agent.stop()
                    return True
                else:
                    logger.info(f"No cost optimization recommendations available for task {task_id}")
                    await cost_agent.stop()
                    return False
                    
            except Exception as e:
                logger.warning(f"Failed to get cost optimization recommendations for task {task_id}: {e}")
                return False
                
        except Exception as e:
            logger.exception(f"Error switching to cheaper approach for task {task_id}")
            return False
    
    async def _check_circuit_breakers(self):
        """Check the health of all circuit breakers"""
        for name, circuit in self.circuit_breakers.items():
            if circuit.state == CircuitState.OPEN:
                logger.warning(f"Circuit breaker {name} is OPEN")
                
                # Try to reset if enough time has passed
                if circuit._should_attempt_reset():
                    circuit.state = CircuitState.HALF_OPEN
                    logger.info(f"Circuit breaker {name} reset to HALF_OPEN")
    
    async def _execute_recovery_actions(self):
        """Execute pending recovery actions"""
        # Sort actions by priority
        sorted_actions = sorted(self.recovery_actions, key=lambda a: a.priority)
        
        for action in sorted_actions:
            if action.retry_count < action.max_retries:
                try:
                    result = await self._execute_recovery_action(action)
                    if result.success:
                        logger.info(f"Recovery action {action.name} succeeded")
                        break
                    else:
                        action.retry_count += 1
                        logger.warning(f"Recovery action {action.name} failed: {result.error_message}")
                except Exception as e:
                    action.retry_count += 1
                    logger.exception(f"Error executing recovery action {action.name}")
    
    async def _execute_recovery_action(self, action: RecoveryAction, **kwargs) -> RecoveryResult:
        """Execute a single recovery action"""
        start_time = datetime.utcnow()
        
        try:
            # Execute the action with timeout
            result = await asyncio.wait_for(
                action.action(**kwargs),
                timeout=action.timeout
            )
            
            recovery_time = (datetime.utcnow() - start_time).total_seconds()
            
            return RecoveryResult(
                success=bool(result),
                action_name=action.name,
                recovery_time=recovery_time
            )
            
        except asyncio.TimeoutError:
            return RecoveryResult(
                success=False,
                action_name=action.name,
                error_message="Action timed out",
                recovery_time=action.timeout
            )
        except Exception as e:
            recovery_time = (datetime.utcnow() - start_time).total_seconds()
            return RecoveryResult(
                success=False,
                action_name=action.name,
                error_message=str(e),
                recovery_time=recovery_time
            )
    
    async def _restart_container(self, container_id: str = None) -> bool:
        """Restart a Docker container"""
        try:
            if container_id:
                command = f"docker restart {container_id}"
            else:
                command = "docker restart $(docker ps -q)"
            
            result = await self.run_tool(
                "dockashell",
                "execute_command",
                {"command": command}
            )
            
            return result.get("success", False)
        except Exception as e:
            logger.exception("Error restarting container")
            return False
    
    async def _cleanup_resources(self) -> bool:
        """Clean up system resources"""
        try:
            commands = [
                "docker system prune -f",
                "docker volume prune -f",
                "docker network prune -f"
            ]
            
            for command in commands:
                result = await self.run_tool(
                    "dockashell",
                    "execute_command",
                    {"command": command}
                )
                if not result.get("success", False):
                    return False
            
            return True
        except Exception as e:
            logger.exception("Error cleaning up resources")
            return False
    
    async def _reset_circuit_breaker(self, circuit_name: str) -> bool:
        """Reset a circuit breaker"""
        if circuit_name in self.circuit_breakers:
            circuit = self.circuit_breakers[circuit_name]
            circuit.state = CircuitState.CLOSED
            circuit.failure_count = 0
            circuit.last_failure_time = None
            logger.info(f"Reset circuit breaker: {circuit_name}")
            return True
        return False
    
    async def _scale_resources(self) -> bool:
        """Scale system resources based on demand and availability"""
        try:
            logger.info("Scaling system resources")
            
            # Get current resource usage
            current_usage = await self._get_resource_usage()
            
            # Determine scaling action
            scaling_action = await self._determine_scaling_action(current_usage)
            
            if scaling_action == "scale_up":
                return await self._scale_up_resources(current_usage)
            elif scaling_action == "scale_down":
                return await self._scale_down_resources(current_usage)
            else:
                logger.info("No scaling action required")
                return True
                
        except Exception as e:
            logger.exception("Error scaling resources")
            return False
    
    async def _get_resource_usage(self) -> Dict[str, Any]:
        """Get current resource usage metrics"""
        try:
            # This would integrate with actual system monitoring
            # For now, return simulated metrics
            return {
                "cpu_usage": 75.0,  # percentage
                "memory_usage": 80.0,  # percentage
                "disk_usage": 60.0,  # percentage
                "active_containers": 5,
                "pending_tasks": 3,
                "failed_tasks": 1
            }
        except Exception as e:
            logger.exception("Error getting resource usage")
            return {}
    
    async def _determine_scaling_action(self, usage: Dict[str, Any]) -> str:
        """Determine what scaling action to take"""
        try:
            cpu_usage = usage.get("cpu_usage", 0)
            memory_usage = usage.get("memory_usage", 0)
            pending_tasks = usage.get("pending_tasks", 0)
            
            # Scale up if high resource usage or pending tasks
            if cpu_usage > 80 or memory_usage > 85 or pending_tasks > 5:
                return "scale_up"
            
            # Scale down if low resource usage and no pending tasks
            if cpu_usage < 30 and memory_usage < 40 and pending_tasks == 0:
                return "scale_down"
            
            return "no_action"
            
        except Exception as e:
            logger.exception("Error determining scaling action")
            return "no_action"
    
    async def _scale_up_resources(self, usage: Dict[str, Any]) -> bool:
        """Scale up system resources"""
        try:
            logger.info("Scaling up system resources")
            
            # Determine what to scale
            cpu_usage = usage.get("cpu_usage", 0)
            memory_usage = usage.get("memory_usage", 0)
            
            if cpu_usage > 80:
                await self._add_compute_resources()
            
            if memory_usage > 85:
                await self._add_memory_resources()
            
            # Add more containers if needed
            pending_tasks = usage.get("pending_tasks", 0)
            if pending_tasks > 3:
                await self._add_containers(pending_tasks)
            
            logger.info("Resource scale up completed")
            return True
            
        except Exception as e:
            logger.exception("Error scaling up resources")
            return False
    
    async def _scale_down_resources(self, usage: Dict[str, Any]) -> bool:
        """Scale down system resources"""
        try:
            logger.info("Scaling down system resources")
            
            # Remove excess containers
            active_containers = usage.get("active_containers", 0)
            if active_containers > 2:
                await self._remove_containers(active_containers - 2)
            
            # Reduce compute resources if possible
            cpu_usage = usage.get("cpu_usage", 0)
            if cpu_usage < 30:
                await self._reduce_compute_resources()
            
            logger.info("Resource scale down completed")
            return True
            
        except Exception as e:
            logger.exception("Error scaling down resources")
            return False
    
    async def _add_compute_resources(self) -> bool:
        """Add compute resources"""
        try:
            logger.info("Adding compute resources")
            # This would integrate with actual infrastructure
            await asyncio.sleep(0.1)  # Simulate resource allocation
            return True
        except Exception as e:
            logger.exception("Error adding compute resources")
            return False
    
    async def _add_memory_resources(self) -> bool:
        """Add memory resources"""
        try:
            logger.info("Adding memory resources")
            # This would integrate with actual infrastructure
            await asyncio.sleep(0.1)  # Simulate resource allocation
            return True
        except Exception as e:
            logger.exception("Error adding memory resources")
            return False
    
    async def _add_containers(self, count: int) -> bool:
        """Add Docker containers"""
        try:
            logger.info(f"Adding {count} containers")
            # This would integrate with DockaShell
            await asyncio.sleep(0.1)  # Simulate container creation
            return True
        except Exception as e:
            logger.exception("Error adding containers")
            return False
    
    async def _remove_containers(self, count: int) -> bool:
        """Remove Docker containers"""
        try:
            logger.info(f"Removing {count} containers")
            # This would integrate with DockaShell
            await asyncio.sleep(0.1)  # Simulate container removal
            return True
        except Exception as e:
            logger.exception("Error removing containers")
            return False
    
    async def _reduce_compute_resources(self) -> bool:
        """Reduce compute resources"""
        try:
            logger.info("Reducing compute resources")
            # This would integrate with actual infrastructure
            await asyncio.sleep(0.1)  # Simulate resource reduction
            return True
        except Exception as e:
            logger.exception("Error reducing compute resources")
            return False
    
    async def _escalate_to_human(self, task_id: str, stalemate_type: str, value: Any, error_message: str):
        """Escalate a stalemate to human intervention"""
        escalation_message = f"""
        HUMAN INTERVENTION REQUIRED
        
        Task ID: {task_id}
        Stalemate Type: {stalemate_type}
        Value: {value}
        Error: {error_message}
        
        The system has detected a stalemate condition that requires human intervention.
        Please review the task and take appropriate action.
        """
        
        logger.critical(escalation_message)
        
        # Integrate with HITL system
        try:
            from ..workflows.hitl_workflow import HITLWorkflowManager
            from ..models.hitl import HITLRequestType, HITLRequestSeverity, HITLRequestUrgency
            
            # Create HITL workflow manager
            hitl_manager = HITLWorkflowManager(client=None)  # Will be configured by parent
            
            # Create HITL request for stalemate escalation
            request_id = await hitl_manager.create_hitl_request(
                request_type=HITLRequestType.STALEMATE_RESOLUTION,
                title=f"Stalemate Resolution: {task_id}",
                description=f"Task {task_id} has reached a stalemate condition ({stalemate_type}: {value}). {error_message}",
                source_agent_id="recovery_workflow",
                severity=HITLRequestSeverity.HIGH,
                urgency=HITLRequestUrgency.HIGH,
                timeout=timedelta(minutes=30),
                default_action="cancel_task",
                context={
                    "task_id": task_id,
                    "stalemate_type": stalemate_type,
                    "stalemate_value": str(value),
                    "error_message": error_message,
                    "escalated_at": datetime.utcnow().isoformat()
                },
                source_task_id=task_id,
                tags=["stalemate", "recovery", stalemate_type]
            )
            
            logger.info(f"Created HITL request {request_id} for stalemate resolution")
            
        except Exception as e:
            logger.exception(f"Failed to create HITL request for stalemate resolution")
            # Continue without HITL integration if it fails
        
        # Send notification to human operator
        try:
            from ..agents.notification_agent import NotificationAgent
            notification_agent = NotificationAgent()
            await notification_agent.start()
            
            await notification_agent.send_notification(
                event_type="stalemate_escalation",
                title=f"Stalemate Detected: {task_id}",
                message=f"Task {task_id} has reached a stalemate condition ({stalemate_type}: {value}). Human intervention required.",
                severity="high",
                context={
                    "task_id": task_id,
                    "stalemate_type": stalemate_type,
                    "stalemate_value": str(value),
                    "error_message": error_message,
                    "escalated_at": datetime.utcnow().isoformat()
                },
                task_id=task_id
            )
            
            await notification_agent.stop()
            logger.info(f"Sent stalemate escalation notification for task: {task_id}")
            
        except Exception as e:
            logger.exception(f"Failed to send stalemate escalation notification")
            # Continue without notification if it fails
    
    async def _update_metrics(self):
        """Update system metrics"""
        # Update error analysis metrics
        error_summary = self.error_analysis_agent.get_error_summary()
        
        # Update circuit breaker metrics
        circuit_metrics = {}
        for name, circuit in self.circuit_breakers.items():
            circuit_metrics[name] = {
                "state": circuit.state.value,
                "failure_count": circuit.failure_count,
                "last_failure": circuit.last_failure_time.isoformat() if circuit.last_failure_time else None
            }
        
        # Log metrics
        logger.debug(f"System metrics - Errors: {error_summary}, Circuits: {circuit_metrics}")
    
    def get_circuit_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get a circuit breaker by name"""
        return self.circuit_breakers.get(name)
    
    def add_circuit_breaker(self, config: CircuitBreakerConfig):
        """Add a new circuit breaker"""
        self.circuit_breakers[config.name] = CircuitBreaker(config)
        logger.info(f"Added circuit breaker: {config.name}")
    
    def add_recovery_action(self, action: RecoveryAction):
        """Add a new recovery action"""
        self.recovery_actions.append(action)
        logger.info(f"Added recovery action: {action.name}")
    
    def update_task_metrics(self, task_id: str, metrics: Dict[str, Any]):
        """Update metrics for a specific task"""
        if task_id not in self.task_metrics:
            self.task_metrics[task_id] = {
                "start_time": datetime.utcnow(),
                "retry_count": 0,
                "total_cost": 0.0
            }
        
        self.task_metrics[task_id].update(metrics)
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health status"""
        return {
            "circuit_breakers": {
                name: {
                    "state": circuit.state.value,
                    "failure_count": circuit.failure_count
                }
                for name, circuit in self.circuit_breakers.items()
            },
            "active_tasks": len(self.task_metrics),
            "error_summary": self.error_analysis_agent.get_error_summary(),
            "recovery_actions": len(self.recovery_actions)
        } 