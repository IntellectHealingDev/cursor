#!/usr/bin/env python3
"""
Phase 10.1.3: System-Wide Monitoring Integration Demo

This demo demonstrates the comprehensive monitoring integration system that coordinates
observability, performance monitoring, and security monitoring across all OrchestratorAI components.

Features demonstrated:
1. Observability Integration - Distributed tracing and metrics collection
2. Performance Monitoring Integration - Execution time and resource usage tracking
3. Security Monitoring Integration - Access patterns and security event monitoring
4. Component Discovery and Auto-Integration
5. Unified Monitoring Coordination
"""

import asyncio
import time
import random
from datetime import datetime
from typing import Dict, Any
from loguru import logger

# Add the project root to the Python path
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.workflows.monitoring_integration_workflow import (
    MonitoringIntegrationWorkflow, MonitoringIntegrationConfig
)
from src.utils.monitoring_integration_manager import (
    ComponentIntegrationConfig, integrate_monitoring,
    get_monitoring_integration_manager, integrate_observability,
    integrate_performance_monitoring, integrate_security_monitoring
)
from src.utils.monitoring_coordinator import (
    MonitoringCoordinator, ComponentDiscoveryConfig,
    initialize_monitoring_coordination, get_monitoring_coordinator,
    integrate_agent_monitoring, integrate_workflow_monitoring,
    integrate_mcp_server_monitoring, integrate_database_monitoring
)
from src.utils.observability_init import setup_observability_for_orchestrator
from src.agents.system_monitor import SystemMonitorAgent
from src.agents.alert_manager import AlertManagerAgent
from src.agents.cost_monitor import CostMonitoringAgent
from src.agents.error_analysis import ErrorAnalysisAgent


# Sample components for demonstration
@integrate_monitoring("sample_agent")
class SampleAgent:
    """Sample agent for demonstration."""
    
    def __init__(self, name: str):
        self.name = name
        self.execution_count = 0
    
    async def execute_task(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a sample task with monitoring."""
        self.execution_count += 1
        
        # Simulate some work
        await asyncio.sleep(random.uniform(0.1, 0.5))
        
        # Simulate occasional errors
        if random.random() < 0.1:  # 10% error rate
            raise ValueError(f"Simulated error in {self.name}")
        
        return {
            "agent": self.name,
            "task_id": task_data.get("task_id"),
            "result": f"Task completed by {self.name}",
            "execution_count": self.execution_count
        }
    
    async def process_data(self, data: str) -> str:
        """Process data with monitoring."""
        await asyncio.sleep(random.uniform(0.05, 0.2))
        return f"Processed: {data}"


@integrate_monitoring("sample_workflow")
class SampleWorkflow:
    """Sample workflow for demonstration."""
    
    def __init__(self, workflow_id: str):
        self.workflow_id = workflow_id
        self.step_count = 0
    
    async def run_workflow(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run a sample workflow with monitoring."""
        self.step_count += 1
        
        # Simulate workflow steps
        await asyncio.sleep(random.uniform(0.2, 1.0))
        
        return {
            "workflow_id": self.workflow_id,
            "step_count": self.step_count,
            "input_data": input_data,
            "status": "completed"
        }


@integrate_observability("sample_mcp_server")
class SampleMCPServer:
    """Sample MCP server for demonstration."""
    
    def __init__(self, server_name: str):
        self.server_name = server_name
        self.request_count = 0
    
    async def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Handle MCP server request with observability."""
        self.request_count += 1
        
        # Simulate request processing
        await asyncio.sleep(random.uniform(0.05, 0.3))
        
        return {
            "server": self.server_name,
            "request_id": request.get("id"),
            "response": f"Request handled by {self.server_name}",
            "request_count": self.request_count
        }


@integrate_performance_monitoring("sample_database")
class SampleDatabase:
    """Sample database for demonstration."""
    
    def __init__(self, db_name: str):
        self.db_name = db_name
        self.query_count = 0
    
    async def execute_query(self, query: str) -> Dict[str, Any]:
        """Execute database query with performance monitoring."""
        self.query_count += 1
        
        # Simulate query execution
        await asyncio.sleep(random.uniform(0.1, 0.8))
        
        return {
            "database": self.db_name,
            "query": query,
            "result": f"Query result from {self.db_name}",
            "query_count": self.query_count
        }


class MonitoringIntegrationDemo:
    """Demo class for Phase 10.1.3 monitoring integration."""
    
    def __init__(self):
        self.components = {}
        self.monitoring_workflow = None
        self.coordinator = None
        self.demo_tasks = []
        
    async def setup_demo(self):
        """Set up the monitoring integration demo."""
        logger.info("Setting up Phase 10.1.3 Monitoring Integration Demo")
        
        try:
            # Initialize observability
            setup_observability_for_orchestrator()
            logger.info("✓ Observability system initialized")
            
            # Initialize monitoring integration workflow
            config = MonitoringIntegrationConfig(
                enable_observability_integration=True,
                enable_performance_integration=True,
                enable_security_integration=True,
                health_check_interval=10,
                performance_check_interval=20,
                security_check_interval=30,
                integration_check_interval=60
            )
            
            self.monitoring_workflow = MonitoringIntegrationWorkflow(config)
            logger.info("✓ Monitoring integration workflow initialized")
            
            # Initialize monitoring coordinator
            discovery_config = ComponentDiscoveryConfig(
                auto_discover_agents=True,
                auto_discover_workflows=True,
                auto_discover_mcp_servers=True,
                auto_discover_databases=True,
                discovery_interval=30
            )
            
            self.coordinator = initialize_monitoring_coordination(discovery_config)
            logger.info("✓ Monitoring coordinator initialized")
            
            # Create sample components
            await self._create_sample_components()
            logger.info("✓ Sample components created")
            
            logger.info("Demo setup completed successfully")
            
        except Exception as e:
            logger.error(f"Failed to setup demo: {e}")
            raise
    
    async def _create_sample_components(self):
        """Create sample components for demonstration."""
        # Create agents
        self.components["agent_1"] = SampleAgent("DemoAgent1")
        self.components["agent_2"] = SampleAgent("DemoAgent2")
        
        # Create workflows
        self.components["workflow_1"] = SampleWorkflow("DemoWorkflow1")
        self.components["workflow_2"] = SampleWorkflow("DemoWorkflow2")
        
        # Create MCP servers
        self.components["mcp_server_1"] = SampleMCPServer("DemoMCPServer1")
        self.components["mcp_server_2"] = SampleMCPServer("DemoMCPServer2")
        
        # Create databases
        self.components["database_1"] = SampleDatabase("DemoDatabase1")
        self.components["database_2"] = SampleDatabase("DemoDatabase2")
        
        # Manually integrate components with monitoring
        for name, component in self.components.items():
            await self.coordinator.manually_integrate_component(name)
    
    async def start_monitoring_system(self):
        """Start the monitoring integration system."""
        logger.info("Starting monitoring integration system")
        
        try:
            # Start monitoring integration workflow
            await self.monitoring_workflow.start_monitoring_integration()
            logger.info("✓ Monitoring integration workflow started")
            
            # Start monitoring coordinator
            await self.coordinator.start_coordination()
            logger.info("✓ Monitoring coordinator started")
            
            logger.info("Monitoring integration system started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start monitoring system: {e}")
            raise
    
    async def run_demo_scenarios(self):
        """Run various demo scenarios to demonstrate monitoring integration."""
        logger.info("Running monitoring integration demo scenarios")
        
        try:
            # Scenario 1: Normal operations
            await self._scenario_normal_operations()
            
            # Scenario 2: Error conditions
            await self._scenario_error_conditions()
            
            # Scenario 3: Performance variations
            await self._scenario_performance_variations()
            
            # Scenario 4: Security events
            await self._scenario_security_events()
            
            logger.info("Demo scenarios completed successfully")
            
        except Exception as e:
            logger.error(f"Error running demo scenarios: {e}")
            raise
    
    async def _scenario_normal_operations(self):
        """Demonstrate normal operations with monitoring."""
        logger.info("Running Scenario 1: Normal Operations")
        
        tasks = []
        
        # Agent operations
        for i in range(5):
            task = asyncio.create_task(
                self.components["agent_1"].execute_task({"task_id": f"task_{i}"})
            )
            tasks.append(task)
        
        # Workflow operations
        for i in range(3):
            task = asyncio.create_task(
                self.components["workflow_1"].run_workflow({"input": f"data_{i}"})
            )
            tasks.append(task)
        
        # MCP server operations
        for i in range(4):
            task = asyncio.create_task(
                self.components["mcp_server_1"].handle_request({"id": f"req_{i}"})
            )
            tasks.append(task)
        
        # Database operations
        for i in range(3):
            task = asyncio.create_task(
                self.components["database_1"].execute_query(f"SELECT * FROM table_{i}")
            )
            tasks.append(task)
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Log results
        successful = sum(1 for r in results if not isinstance(r, Exception))
        failed = len(results) - successful
        
        logger.info(f"Normal operations completed: {successful} successful, {failed} failed")
    
    async def _scenario_error_conditions(self):
        """Demonstrate error handling with monitoring."""
        logger.info("Running Scenario 2: Error Conditions")
        
        # Create tasks that will likely fail
        tasks = []
        
        for i in range(10):
            task = asyncio.create_task(
                self.components["agent_2"].execute_task({"task_id": f"error_task_{i}"})
            )
            tasks.append(task)
        
        # Wait for tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Log results
        successful = sum(1 for r in results if not isinstance(r, Exception))
        failed = len(results) - successful
        
        logger.info(f"Error scenario completed: {successful} successful, {failed} failed")
    
    async def _scenario_performance_variations(self):
        """Demonstrate performance monitoring with varying load."""
        logger.info("Running Scenario 3: Performance Variations")
        
        # Simulate varying load
        for load_level in ["low", "medium", "high"]:
            logger.info(f"Simulating {load_level} load")
            
            if load_level == "low":
                task_count = 3
                delay = 0.1
            elif load_level == "medium":
                task_count = 8
                delay = 0.05
            else:  # high
                task_count = 15
                delay = 0.02
            
            tasks = []
            for i in range(task_count):
                task = asyncio.create_task(
                    self.components["workflow_2"].run_workflow({"load": load_level, "task": i})
                )
                tasks.append(task)
            
            # Wait for tasks to complete
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # Brief pause between load levels
            await asyncio.sleep(delay)
        
        logger.info("Performance variations scenario completed")
    
    async def _scenario_security_events(self):
        """Demonstrate security monitoring."""
        logger.info("Running Scenario 4: Security Events")
        
        # Simulate various security-related operations
        tasks = []
        
        # Database access patterns
        for i in range(5):
            task = asyncio.create_task(
                self.components["database_2"].execute_query(f"SELECT sensitive_data FROM users WHERE id = {i}")
            )
            tasks.append(task)
        
        # MCP server access patterns
        for i in range(3):
            task = asyncio.create_task(
                self.components["mcp_server_2"].handle_request({"type": "security_check", "id": f"sec_{i}"})
            )
            tasks.append(task)
        
        # Wait for tasks to complete
        await asyncio.gather(*tasks, return_exceptions=True)
        
        logger.info("Security events scenario completed")
    
    async def demonstrate_monitoring_features(self):
        """Demonstrate various monitoring features."""
        logger.info("Demonstrating monitoring features")
        
        try:
            # 1. Show integration status
            await self._show_integration_status()
            
            # 2. Show monitoring metrics
            await self._show_monitoring_metrics()
            
            # 3. Show component discovery
            await self._show_component_discovery()
            
            # 4. Show alert generation
            await self._show_alert_generation()
            
            logger.info("Monitoring features demonstration completed")
            
        except Exception as e:
            logger.error(f"Error demonstrating monitoring features: {e}")
            raise
    
    async def _show_integration_status(self):
        """Show the current integration status."""
        logger.info("=== Integration Status ===")
        
        # Get workflow status
        workflow_status = await self.monitoring_workflow.get_integration_status()
        logger.info(f"Workflow Status: {workflow_status['is_running']}")
        logger.info(f"Integrated Components: {len(workflow_status['integrated_components'])}")
        
        # Get coordinator status
        coordinator_status = self.coordinator.get_coordination_status()
        logger.info(f"Coordinator Status: {coordinator_status['is_running']}")
        logger.info(f"Discovered Components: {len(coordinator_status['discovered_components'])}")
        logger.info(f"Failed Integrations: {len(coordinator_status['failed_integrations'])}")
    
    async def _show_monitoring_metrics(self):
        """Show current monitoring metrics."""
        logger.info("=== Monitoring Metrics ===")
        
        # Get performance monitor
        from src.utils.observability import get_performance_monitor
        performance_monitor = get_performance_monitor()
        
        if performance_monitor:
            logger.info("Performance monitoring is active")
            # In a real system, you would query actual metrics here
        else:
            logger.warning("Performance monitoring not available")
    
    async def _show_component_discovery(self):
        """Show component discovery capabilities."""
        logger.info("=== Component Discovery ===")
        
        # Show discovered components
        discovered = self.coordinator.discovered_components
        integrated = self.coordinator.integrated_components
        
        logger.info(f"Discovered Components: {list(discovered)}")
        logger.info(f"Integrated Components: {list(integrated)}")
        
        # Show discovery patterns
        patterns = self.coordinator.discovery_config.agent_patterns
        logger.info(f"Agent Discovery Patterns: {patterns}")
    
    async def _show_alert_generation(self):
        """Show alert generation capabilities."""
        logger.info("=== Alert Generation ===")
        
        # Simulate alert generation
        from src.utils.monitoring_integration_manager import get_monitoring_integration_manager
        manager = get_monitoring_integration_manager()
        
        # Create a test alert
        try:
            await manager.create_alert(
                title="Demo Alert: System Integration Test",
                message="This is a test alert from the monitoring integration demo",
                severity="INFO",
                component="MONITORING",
                source_id="demo_alert",
                tags=["demo", "test", "integration"]
            )
            logger.info("✓ Test alert created successfully")
        except Exception as e:
            logger.warning(f"Could not create test alert: {e}")
    
    async def stop_monitoring_system(self):
        """Stop the monitoring integration system."""
        logger.info("Stopping monitoring integration system")
        
        try:
            # Stop monitoring coordinator
            if self.coordinator:
                await self.coordinator.stop_coordination()
                logger.info("✓ Monitoring coordinator stopped")
            
            # Stop monitoring integration workflow
            if self.monitoring_workflow:
                await self.monitoring_workflow.stop_monitoring_integration()
                logger.info("✓ Monitoring integration workflow stopped")
            
            logger.info("Monitoring integration system stopped successfully")
            
        except Exception as e:
            logger.error(f"Error stopping monitoring system: {e}")
            raise
    
    async def run_complete_demo(self):
        """Run the complete monitoring integration demo."""
        logger.info("Starting Phase 10.1.3 Monitoring Integration Demo")
        
        try:
            # Setup
            await self.setup_demo()
            
            # Start monitoring system
            await self.start_monitoring_system()
            
            # Run demo scenarios
            await self.run_demo_scenarios()
            
            # Demonstrate features
            await self.demonstrate_monitoring_features()
            
            # Let the system run for a bit to collect data
            logger.info("Letting monitoring system collect data for 30 seconds...")
            await asyncio.sleep(30)
            
            # Stop monitoring system
            await self.stop_monitoring_system()
            
            logger.info("Phase 10.1.3 Monitoring Integration Demo completed successfully")
            
        except Exception as e:
            logger.error(f"Demo failed: {e}")
            raise


async def main():
    """Main function to run the demo."""
    logger.info("Phase 10.1.3: System-Wide Monitoring Integration Demo")
    logger.info("=" * 60)
    
    # Create and run demo
    demo = MonitoringIntegrationDemo()
    await demo.run_complete_demo()
    
    logger.info("=" * 60)
    logger.info("Demo completed. Check the logs for detailed information.")
    logger.info("Monitoring integration features demonstrated:")
    logger.info("✓ Observability Integration (distributed tracing, metrics)")
    logger.info("✓ Performance Monitoring Integration (execution time, resource usage)")
    logger.info("✓ Security Monitoring Integration (access patterns, security events)")
    logger.info("✓ Component Discovery and Auto-Integration")
    logger.info("✓ Unified Monitoring Coordination")
    logger.info("✓ Alert Generation and Management")


if __name__ == "__main__":
    # Configure logging
    logger.remove()
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level="INFO"
    )
    
    # Run the demo
    asyncio.run(main()) 