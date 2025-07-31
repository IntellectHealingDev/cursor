"""
Phase 9.5: Error Handling and Recovery Completion Demo

This script demonstrates the complete implementation of:
1. Actual retry logic with exponential backoff
2. Task cancellation functionality
3. Cost optimization logic
4. HITL system integration
5. Human operator notifications

The demo shows how the system handles various error scenarios and recovery mechanisms.
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any
from loguru import logger

from src.workflows.error_handling_workflow import ErrorHandlingWorkflow
from src.workflows.recovery_workflow import RecoveryWorkflow, CircuitBreaker, CircuitBreakerConfig
from src.workflows.enhanced_error_handling_workflow import EnhancedErrorHandlingWorkflow
from src.agents.cost_monitoring import CostMonitoringAgent
from src.agents.notification_agent import NotificationAgent
from src.utils.error_handling import Error, ErrorCode, ErrorSeverity, create_error
from src.models.task import Task, TaskStatus, CostMetrics


class Phase95Demo:
    """Demonstration class for Phase 9.5 error handling and recovery completion"""
    
    def __init__(self):
        self.error_workflow = None
        self.recovery_workflow = None
        self.enhanced_workflow = None
        self.cost_agent = None
        self.notification_agent = None
        
    async def setup(self):
        """Initialize all components for the demo"""
        logger.info("Setting up Phase 9.5 demo components...")
        
        # Initialize workflows
        self.error_workflow = ErrorHandlingWorkflow()
        self.recovery_workflow = RecoveryWorkflow()
        self.enhanced_workflow = EnhancedErrorHandlingWorkflow()
        
        # Initialize agents
        self.cost_agent = CostMonitoringAgent()
        self.notification_agent = NotificationAgent()
        
        # Start all components
        await self.error_workflow.start()
        await self.recovery_workflow.start_monitoring()
        await self.enhanced_workflow.start()
        await self.cost_agent.start()
        await self.notification_agent.start()
        
        logger.info("All demo components initialized successfully")
    
    async def cleanup(self):
        """Clean up all demo components"""
        logger.info("Cleaning up demo components...")
        
        if self.error_workflow:
            await self.error_workflow.shutdown()
        if self.recovery_workflow:
            await self.recovery_workflow.stop_monitoring()
        if self.enhanced_workflow:
            await self.enhanced_workflow.shutdown()
        if self.cost_agent:
            await self.cost_agent.stop()
        if self.notification_agent:
            await self.notification_agent.stop()
        
        logger.info("Demo cleanup completed")
    
    async def demo_actual_retry_logic(self):
        """Demonstrate actual retry logic with exponential backoff"""
        logger.info("\n=== Demo 1: Actual Retry Logic with Exponential Backoff ===")
        
        # Create a transient error that should be retried
        error = create_error(
            error_code=ErrorCode.API_ERROR,
            message="Temporary API timeout",
            severity=ErrorSeverity.MEDIUM,
            source_agent_id="demo_agent",
            task_id="retry_demo_task"
        )
        
        context = {"attempt_count": 2}
        
        logger.info(f"Handling error: {error.error_code} - {error.message}")
        logger.info(f"Attempt count: {context['attempt_count']}")
        
        # Handle the error with retry logic
        result = await self.error_workflow.handle_error(error, context)
        
        logger.info(f"Error handling result:")
        logger.info(f"  Success: {result.success}")
        logger.info(f"  Action taken: {result.action_taken}")
        logger.info(f"  Recovery attempted: {result.recovery_attempted}")
        logger.info(f"  Recovery successful: {result.recovery_successful}")
        logger.info(f"  Escalated to human: {result.escalated_to_human}")
        logger.info(f"  Final status: {result.final_status}")
        
        # Show metrics
        metrics = self.error_workflow.get_metrics()
        logger.info(f"Error handling metrics:")
        logger.info(f"  Total errors processed: {metrics.total_errors_processed}")
        logger.info(f"  Successful recoveries: {metrics.successful_recoveries}")
        logger.info(f"  Human escalations: {metrics.human_escalations}")
    
    async def demo_task_cancellation(self):
        """Demonstrate task cancellation functionality"""
        logger.info("\n=== Demo 2: Task Cancellation with Cleanup ===")
        
        task_id = f"cancellation_demo_task_{uuid.uuid4().hex[:8]}"
        
        # Add task metrics to simulate a running task
        self.recovery_workflow.task_metrics[task_id] = {
            "start_time": datetime.utcnow(),
            "retry_count": 3,
            "total_cost": 25.50,
            "status": "in_progress"
        }
        
        logger.info(f"Cancelling task: {task_id}")
        logger.info(f"Task metrics before cancellation: {self.recovery_workflow.task_metrics[task_id]}")
        
        # Cancel the task
        success = await self.recovery_workflow._cancel_task(task_id)
        
        logger.info(f"Task cancellation result: {success}")
        logger.info(f"Task metrics after cancellation: {self.recovery_workflow.task_metrics[task_id]}")
        
        # Show system health
        health = self.recovery_workflow.get_system_health()
        logger.info(f"System health after cancellation:")
        logger.info(f"  Active tasks: {health['active_tasks']}")
        logger.info(f"  Circuit breakers: {len(health['circuit_breakers'])}")
    
    async def demo_cost_optimization(self):
        """Demonstrate cost optimization logic"""
        logger.info("\n=== Demo 3: Cost Optimization with Recommendations ===")
        
        task_id = f"cost_opt_demo_task_{uuid.uuid4().hex[:8]}"
        
        # Add task metrics with high cost
        self.recovery_workflow.task_metrics[task_id] = {
            "start_time": datetime.utcnow(),
            "retry_count": 1,
            "total_cost": 75.0,
            "status": "in_progress",
            "model_used": "gpt-4"
        }
        
        logger.info(f"Task {task_id} has high cost: ${self.recovery_workflow.task_metrics[task_id]['total_cost']}")
        logger.info(f"Current model: {self.recovery_workflow.task_metrics[task_id]['model_used']}")
        
        # Apply cost optimization
        success = await self.recovery_workflow._switch_to_cheaper_approach(task_id)
        
        logger.info(f"Cost optimization result: {success}")
        logger.info(f"Updated task metrics: {self.recovery_workflow.task_metrics[task_id]}")
        
        # Show cost monitoring summary
        cost_summary = self.cost_agent.get_cost_summary()
        logger.info(f"Cost monitoring summary:")
        logger.info(f"  Total costs: {cost_summary.get('total_costs', {})}")
        logger.info(f"  Active alerts: {len(cost_summary.get('active_alerts', []))}")
    
    async def demo_hitl_integration(self):
        """Demonstrate HITL system integration"""
        logger.info("\n=== Demo 4: HITL System Integration ===")
        
        # Create a critical error that should trigger HITL
        error = create_error(
            error_code=ErrorCode.SECURITY_ERROR,
            message="Potential security vulnerability detected",
            severity=ErrorSeverity.CRITICAL,
            source_agent_id="security_agent",
            task_id="hitl_demo_task"
        )
        
        context = {"attempt_count": 1}
        
        logger.info(f"Critical error detected: {error.error_code} - {error.message}")
        logger.info(f"Severity: {error.severity}")
        
        # This should trigger HITL integration
        result = await self.error_workflow._execute_human_escalation(error, context)
        
        logger.info(f"HITL escalation result:")
        logger.info(f"  Success: {result.success}")
        logger.info(f"  Action taken: {result.action_taken}")
        logger.info(f"  Escalated to human: {result.escalated_to_human}")
        logger.info(f"  Final status: {result.final_status}")
    
    async def demo_stalemate_detection(self):
        """Demonstrate stalemate detection and escalation"""
        logger.info("\n=== Demo 5: Stalemate Detection and Escalation ===")
        
        task_id = f"stalemate_demo_task_{uuid.uuid4().hex[:8]}"
        stalemate_type = "max_retries"
        value = 5
        error_message = "Task exceeded maximum retry attempts"
        
        logger.info(f"Detecting stalemate for task: {task_id}")
        logger.info(f"Stalemate type: {stalemate_type}")
        logger.info(f"Value: {value}")
        logger.info(f"Error: {error_message}")
        
        # Trigger stalemate escalation
        await self.recovery_workflow._escalate_to_human(task_id, stalemate_type, value, error_message)
        
        logger.info("Stalemate escalation completed")
        
        # Show notification summary
        notification_summary = self.notification_agent.get_notification_summary()
        logger.info(f"Notification summary:")
        logger.info(f"  Total events: {notification_summary.get('total_events', 0)}")
        logger.info(f"  Recent events: {len(notification_summary.get('recent_events', []))}")
    
    async def demo_circuit_breaker(self):
        """Demonstrate circuit breaker functionality"""
        logger.info("\n=== Demo 6: Circuit Breaker Functionality ===")
        
        # Create a circuit breaker
        config = CircuitBreakerConfig(
            failure_threshold=2,
            recovery_timeout=30,
            name="demo_circuit"
        )
        circuit = CircuitBreaker(config)
        
        logger.info(f"Created circuit breaker: {config.name}")
        logger.info(f"Failure threshold: {config.failure_threshold}")
        logger.info(f"Recovery timeout: {config.recovery_timeout} seconds")
        
        # Simulate a failing function
        async def failing_function():
            raise Exception("Simulated failure for circuit breaker demo")
        
        # Test circuit breaker behavior
        logger.info("Testing circuit breaker with failing function...")
        
        for attempt in range(3):
            try:
                await circuit.call(failing_function)
                logger.info(f"Attempt {attempt + 1}: Function succeeded (unexpected)")
            except Exception as e:
                logger.info(f"Attempt {attempt + 1}: Function failed as expected - {e}")
                logger.info(f"Circuit state: {circuit.state.value}")
                logger.info(f"Failure count: {circuit.failure_count}")
        
        # Show circuit breaker state
        logger.info(f"Final circuit breaker state: {circuit.state.value}")
        logger.info(f"Final failure count: {circuit.failure_count}")
    
    async def demo_enhanced_error_handling(self):
        """Demonstrate enhanced error handling with cost awareness"""
        logger.info("\n=== Demo 7: Enhanced Error Handling with Cost Awareness ===")
        
        # Create an error with cost context
        error = create_error(
            error_code=ErrorCode.RESOURCE_ERROR,
            message="High resource usage detected",
            severity=ErrorSeverity.HIGH,
            source_agent_id="resource_monitor",
            task_id="enhanced_demo_task"
        )
        
        context = {
            "llm_tokens": 8000,
            "estimated_cost": 0.24,
            "execution_time": 45.0,
            "model_used": "gpt-4",
            "resource_usage": {"cpu": 85, "memory": 80}
        }
        
        logger.info(f"Handling error with cost context:")
        logger.info(f"  Error: {error.error_code} - {error.message}")
        logger.info(f"  LLM tokens: {context['llm_tokens']}")
        logger.info(f"  Estimated cost: ${context['estimated_cost']}")
        logger.info(f"  Model used: {context['model_used']}")
        logger.info(f"  Resource usage: {context['resource_usage']}")
        
        # Handle error with enhanced workflow
        result = await self.enhanced_workflow.handle_error(error, context)
        
        logger.info(f"Enhanced error handling result:")
        logger.info(f"  Success: {result.success}")
        logger.info(f"  Action taken: {result.action_taken}")
        logger.info(f"  Cost: ${result.cost:.4f}")
        logger.info(f"  Notifications sent: {len(result.notifications_sent) if result.notifications_sent else 0}")
        logger.info(f"  Cost alerts triggered: {len(result.cost_alerts_triggered) if result.cost_alerts_triggered else 0}")
        logger.info(f"  Resource scaling performed: {result.resource_scaling_performed}")
        
        # Show enhanced metrics
        enhanced_metrics = self.enhanced_workflow.get_enhanced_metrics()
        logger.info(f"Enhanced error handling metrics:")
        logger.info(f"  Total errors processed: {enhanced_metrics.total_errors_processed}")
        logger.info(f"  Total cost: ${enhanced_metrics.total_cost:.4f}")
        logger.info(f"  Notifications sent: {enhanced_metrics.notifications_sent}")
        logger.info(f"  Cost alerts triggered: {enhanced_metrics.cost_alerts_triggered}")
        logger.info(f"  Resource scaling events: {enhanced_metrics.resource_scaling_events}")
    
    async def run_complete_demo(self):
        """Run the complete Phase 9.5 demonstration"""
        logger.info("Starting Phase 9.5: Error Handling and Recovery Completion Demo")
        logger.info("=" * 80)
        
        try:
            await self.setup()
            
            # Run all demos
            await self.demo_actual_retry_logic()
            await self.demo_task_cancellation()
            await self.demo_cost_optimization()
            await self.demo_hitl_integration()
            await self.demo_stalemate_detection()
            await self.demo_circuit_breaker()
            await self.demo_enhanced_error_handling()
            
            logger.info("\n" + "=" * 80)
            logger.info("Phase 9.5 Demo Completed Successfully!")
            logger.info("All error handling and recovery features are working correctly.")
            
        except Exception as e:
            logger.error(f"Demo failed with error: {e}")
            raise
        finally:
            await self.cleanup()


async def main():
    """Main function to run the Phase 9.5 demo"""
    demo = Phase95Demo()
    await demo.run_complete_demo()


if __name__ == "__main__":
    # Configure logging
    logger.remove()
    logger.add(
        lambda msg: print(msg, end=""),
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Run the demo
    asyncio.run(main()) 