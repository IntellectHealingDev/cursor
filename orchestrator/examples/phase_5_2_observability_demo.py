"""
Phase 5.2 Observability Demo for OrchestratorAI

This demo showcases the observability system including:
- OpenTelemetry instrumentation
- Metrics collection
- Distributed tracing
- Performance monitoring
"""

import asyncio
import time
import random
from typing import Dict, Any
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.observability_init import setup_observability_for_orchestrator
from src.utils.observability import (
    traced_operation,
    monitored_operation,
    get_performance_monitor,
    get_tracer,
    get_meter
)
from loguru import logger


class MockAgent:
    """Mock agent for demonstrating observability."""
    
    def __init__(self, agent_type: str, agent_id: str):
        self.agent_type = agent_type
        self.agent_id = agent_id
        self.tracer = get_tracer()
        self.meter = get_meter()
        self.performance_monitor = get_performance_monitor()
        
    async def execute_task(self, task_name: str, duration: float = 1.0) -> Dict[str, Any]:
        """Execute a mock task with observability."""
        
        with self.tracer.start_as_current_span(
            f"{self.agent_type}.execute_task",
            attributes={
                "agent.type": self.agent_type,
                "agent.id": self.agent_id,
                "task.name": task_name,
                "task.duration": duration
            }
        ) as span:
            try:
                # Simulate work
                await asyncio.sleep(duration)
                
                # Record metrics
                if self.performance_monitor:
                    self.performance_monitor.record_agent_execution(
                        self.agent_type, duration, task=task_name
                    )
                    self.performance_monitor.record_task_success(
                        "agent_task", agent_type=self.agent_type, task=task_name
                    )
                
                # Simulate LLM token usage
                tokens_used = random.randint(100, 1000)
                if self.performance_monitor:
                    self.performance_monitor.record_llm_tokens(
                        "gpt-4o", tokens_used, task=task_name
                    )
                
                span.set_attribute("tokens.used", tokens_used)
                span.set_attribute("execution.success", True)
                
                return {
                    "status": "success",
                    "task": task_name,
                    "duration": duration,
                    "tokens_used": tokens_used
                }
                
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("execution.success", False)
                
                if self.performance_monitor:
                    self.performance_monitor.record_task_failure(
                        "agent_task", type(e).__name__, 
                        agent_type=self.agent_type, task=task_name
                    )
                    self.performance_monitor.record_error(
                        type(e).__name__, f"{self.agent_type}.{task_name}"
                    )
                raise


class MockWorkflow:
    """Mock workflow for demonstrating observability."""
    
    def __init__(self, workflow_type: str, workflow_id: str):
        self.workflow_type = workflow_type
        self.workflow_id = workflow_id
        self.tracer = get_tracer()
        self.meter = get_meter()
        self.performance_monitor = get_performance_monitor()
        
    async def run(self, tasks: list) -> Dict[str, Any]:
        """Run a mock workflow with observability."""
        
        with self.tracer.start_as_current_span(
            f"{self.workflow_type}.run",
            attributes={
                "workflow.type": self.workflow_type,
                "workflow.id": self.workflow_id,
                "task.count": len(tasks)
            }
        ) as span:
            try:
                start_time = time.time()
                
                # Create mock agents
                agents = [
                    MockAgent("requirements", "req-001"),
                    MockAgent("planner", "plan-001"),
                    MockAgent("developer", "dev-001"),
                    MockAgent("tester", "test-001")
                ]
                
                results = []
                for i, task in enumerate(tasks):
                    agent = agents[i % len(agents)]
                    result = await agent.execute_task(task, duration=random.uniform(0.5, 2.0))
                    results.append(result)
                
                duration = time.time() - start_time
                
                # Record metrics
                if self.performance_monitor:
                    self.performance_monitor.record_workflow_duration(
                        self.workflow_type, duration, task_count=len(tasks)
                    )
                    self.performance_monitor.record_task_success(
                        "workflow", workflow_type=self.workflow_type
                    )
                
                span.set_attribute("execution.duration", duration)
                span.set_attribute("execution.success", True)
                
                return {
                    "status": "success",
                    "workflow_type": self.workflow_type,
                    "duration": duration,
                    "tasks_completed": len(results),
                    "results": results
                }
                
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("execution.success", False)
                
                if self.performance_monitor:
                    self.performance_monitor.record_task_failure(
                        "workflow", type(e).__name__, workflow_type=self.workflow_type
                    )
                    self.performance_monitor.record_error(
                        type(e).__name__, f"{self.workflow_type}.run"
                    )
                raise


async def demo_basic_observability():
    """Demonstrate basic observability features."""
    logger.info("🔍 Starting Basic Observability Demo")
    
    # Create a mock agent
    agent = MockAgent("demo_agent", "demo-001")
    
    # Execute some tasks
    tasks = [
        "analyze_requirements",
        "generate_code",
        "run_tests",
        "deploy_application"
    ]
    
    for task in tasks:
        try:
            result = await agent.execute_task(task, duration=random.uniform(0.5, 1.5))
            logger.info(f"✅ Task completed: {task} - {result}")
        except Exception as e:
            logger.error(f"❌ Task failed: {task} - {e}")


async def demo_workflow_observability():
    """Demonstrate workflow-level observability."""
    logger.info("🔄 Starting Workflow Observability Demo")
    
    # Create a mock workflow
    workflow = MockWorkflow("development_workflow", "dev-wf-001")
    
    # Define workflow tasks
    workflow_tasks = [
        "requirements_analysis",
        "system_design",
        "frontend_development",
        "backend_development",
        "integration_testing",
        "deployment"
    ]
    
    try:
        result = await workflow.run(workflow_tasks)
        logger.info(f"✅ Workflow completed: {result}")
    except Exception as e:
        logger.error(f"❌ Workflow failed: {e}")


async def demo_error_scenarios():
    """Demonstrate error tracking and monitoring."""
    logger.info("⚠️ Starting Error Scenario Demo")
    
    agent = MockAgent("error_demo_agent", "error-001")
    
    # Simulate some errors
    error_tasks = [
        ("successful_task", None),
        ("task_with_error", ValueError("Simulated error")),
        ("another_successful_task", None),
        ("task_with_timeout", TimeoutError("Simulated timeout"))
    ]
    
    for task_name, error in error_tasks:
        try:
            if error:
                raise error
            result = await agent.execute_task(task_name, duration=0.5)
            logger.info(f"✅ Task completed: {task_name}")
        except Exception as e:
            logger.error(f"❌ Task failed: {task_name} - {e}")


async def demo_metrics_generation():
    """Generate various metrics for demonstration."""
    logger.info("📊 Starting Metrics Generation Demo")
    
    performance_monitor = get_performance_monitor()
    
    if not performance_monitor:
        logger.warning("Performance monitor not available")
        return
    
    # Generate various metrics
    for i in range(10):
        # Simulate different task types
        task_types = ["requirements", "planning", "development", "testing", "deployment"]
        task_type = random.choice(task_types)
        
        duration = random.uniform(0.1, 3.0)
        tokens = random.randint(50, 500)
        
        performance_monitor.record_task_duration(task_type, duration, iteration=i)
        performance_monitor.record_task_success(task_type, iteration=i)
        performance_monitor.record_llm_tokens("gpt-4o", tokens, task_type=task_type)
        
        # Simulate some failures
        if random.random() < 0.2:  # 20% failure rate
            performance_monitor.record_task_failure(
                task_type, "simulated_error", iteration=i
            )
            performance_monitor.record_error("simulated_error", f"{task_type}_{i}")
        
        await asyncio.sleep(0.1)  # Small delay between metrics
    
    logger.info("✅ Metrics generation completed")


async def demo_tracing_context():
    """Demonstrate tracing context propagation."""
    logger.info("🔗 Starting Tracing Context Demo")
    
    tracer = get_tracer()
    
    with traced_operation("main_operation", {"operation.type": "demo"}) as main_span:
        main_span.set_attribute("demo.phase", "context_propagation")
        
        # Nested operations
        with traced_operation("sub_operation_1", {"sub.operation": "data_processing"}) as sub_span1:
            await asyncio.sleep(0.2)
            sub_span1.set_attribute("data.processed", True)
            
            # Another nested operation
            with traced_operation("sub_operation_2", {"sub.operation": "validation"}) as sub_span2:
                await asyncio.sleep(0.1)
                sub_span2.set_attribute("validation.passed", True)
        
        # Parallel operations
        async def parallel_operation(name: str, duration: float):
            with traced_operation(f"parallel_{name}", {"parallel.operation": name}) as span:
                await asyncio.sleep(duration)
                span.set_attribute("parallel.completed", True)
        
        # Run parallel operations
        await asyncio.gather(
            parallel_operation("task_a", 0.3),
            parallel_operation("task_b", 0.2),
            parallel_operation("task_c", 0.4)
        )
        
        main_span.set_attribute("demo.completed", True)
    
    logger.info("✅ Tracing context demo completed")


async def main():
    """Main demo function."""
    logger.info("🚀 Starting OrchestratorAI Observability Demo")
    
    # Initialize observability
    try:
        setup_observability_for_orchestrator()
        logger.info("✅ Observability system initialized")
    except Exception as e:
        logger.error(f"❌ Failed to initialize observability: {e}")
        return
    
    # Run demos
    demos = [
        ("Basic Observability", demo_basic_observability),
        ("Workflow Observability", demo_workflow_observability),
        ("Error Scenarios", demo_error_scenarios),
        ("Metrics Generation", demo_metrics_generation),
        ("Tracing Context", demo_tracing_context)
    ]
    
    for demo_name, demo_func in demos:
        logger.info(f"\n{'='*50}")
        logger.info(f"Running: {demo_name}")
        logger.info(f"{'='*50}")
        
        try:
            await demo_func()
        except Exception as e:
            logger.error(f"Demo failed: {e}")
        
        # Small delay between demos
        await asyncio.sleep(1)
    
    logger.info("\n🎉 Observability Demo Completed!")
    logger.info("\n📊 Check the following URLs to see the data:")
    logger.info("   Grafana: http://localhost:3000 (admin/admin)")
    logger.info("   Jaeger:  http://localhost:16686")
    logger.info("   Prometheus: http://localhost:9090")


if __name__ == "__main__":
    asyncio.run(main()) 